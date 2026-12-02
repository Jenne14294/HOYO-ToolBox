import os
import json
import requests
import time
import concurrent.futures

import functions # 引入我們的大腦！

from PyQt5.QtCore import QThread, pyqtSignal
from managers.FunctionManager import get_avatar_bytes_dynamically, data_path, IMAGE_PATH_MAP, IMAGE_BYTES_CACHE

class FetchDataThread(QThread):
    update_signal = pyqtSignal(str) 
    finished_signal = pyqtSignal()

    def __init__(self, selected_game):
        super().__init__()
        self.selected_game = selected_game

    def run(self):
        try:
            if self.selected_game == "原神":
                self.update_signal.emit("🚀 開始連接原神伺服器，請稍等...")
                # 💡 關鍵：把 self.update_signal 當作 log_signal 傳進去
                functions.get_GSdata_by_api(log_signal=self.update_signal)
                
            elif self.selected_game == "崩鐵":
                self.update_signal.emit("🚀 開始連接崩壞：星穹鐵道伺服器，請稍等...")
                functions.get_HSRdata_by_api(log_signal=self.update_signal)
                
            elif self.selected_game == "絕區零":
                self.update_signal.emit("🚀 開始連接絕區零伺服器，請稍等...")
                functions.get_ZZZdata_by_api(log_signal=self.update_signal)
            
            # 因為 data_to_json 跑完會自己發送 "🎉 所有操作完成"，這行也可以作為保險
            self.update_signal.emit(f"✅ {self.selected_game} 抽卡紀錄已讀取完成！")
            
            # 任務成功結束，發送完成訊號去啟動圖片預載小精靈
            self.finished_signal.emit()
            
        except Exception as e:
            # 發生錯誤時，傳送失敗提示，並印出錯誤原因方便你除錯
            print(f"抓取資料發生例外錯誤: {e}")
            self.update_signal.emit("❌ 讀取失敗，請確認是否已在遊戲內打開抽卡紀錄頁面")
            
            # 💡 記得就算失敗也要發送 finished_signal，不然 UI 按鈕會永遠卡在轉圈圈或鎖死狀態
            self.finished_signal.emit()

class AvatarFetchThread(QThread):
    # 定義一個訊號：當圖片抓好時，把「卡片編號」和「圖片資料」送回給主畫面
    avatar_fetched = pyqtSignal(int, bytes)

    def __init__(self, fetch_tasks):
        super().__init__()
        self.fetch_tasks = fetch_tasks 
        self.is_running = True

    def run(self):
        for task in self.fetch_tasks:
            if not self.is_running:
                break 
                
            card_id = task['id']
            game = task['game']
            item_id = task['item_id']
            name = task['name']

            # 💡 把 banner_name 拿掉，直接傳這三個就好
            image_bytes = get_avatar_bytes_dynamically(game, item_id, name)
            
            if image_bytes and self.is_running:
                self.avatar_fetched.emit(card_id, image_bytes)

    def stop(self):
        self.is_running = False

class PreloadDictionaryThread(QThread):
    preload_finished = pyqtSignal() 

    def run(self):
        print("🚀 [背景作業] 1. 正在初始化連線與掃描本地紀錄...")
        
        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0"})
        
        # --- A. 掃描紀錄：提取所有遊戲已擁有的高星級名單 ---
        pulled_items = set() 
        user_data_dir = f"{data_path}/user_data"
        
        if os.path.exists(user_data_dir):
            for filename in os.listdir(user_data_dir):
                if not filename.endswith(".json"): continue
                game = "原神" if "GenshinImpact" in filename else "崩鐵" if "Honkai_StarRail" in filename else "絕區零" if "ZenlessZoneZero" in filename else ""
                if not game: continue

                try:
                    with open(os.path.join(user_data_dir, filename), "r", encoding="utf-8") as f:
                        data = json.load(f)
                    for banner_key, pulls in data.items():
                        if banner_key == "info": continue 
                        for pull in pulls:
                            rank = str(pull.get("rank_type", "3"))
                            # 原神/崩鐵為5星，絕區零為4星(S級)
                            is_high_rank = (game != "絕區零" and rank == '5') or (game == "絕區零" and rank == "4")
                            if is_high_rank:
                                pulled_items.add((game, str(pull.get('item_id', '')), pull.get('name', '')))
                except: pass

        print(f"🎯 分析完畢！共有 {len(pulled_items)} 個高星項目需要處理。")

        # --- B. 平行下載各遊戲的「對照表」JSON (這只是文字，很快) ---
        print("🚀 [背景作業] 2. 正在取得各遊戲對照表...")
        
        # 準備暫存字典
        raw_gs_chars, raw_gs_wpns, raw_gs_loc = {}, {}, {}
        raw_hsr_chars, raw_hsr_wpns = {}, {}
        raw_zzz_chars, raw_zzz_wpns = {}, {}

        def fetch_meta():
            nonlocal raw_gs_chars, raw_gs_wpns, raw_gs_loc, raw_hsr_chars, raw_hsr_wpns, raw_zzz_chars, raw_zzz_wpns
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                    # 原神
                    f1 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/gi/avatars.json", timeout=10).json())
                    f2 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/gi/weapons.json", timeout=10).json())
                    f3 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/gi/locs.json", timeout=10).json())
                    # 崩鐵
                    f4 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/hsr/avatars.json", timeout=10).json())
                    f5 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/hsr/weapons.json", timeout=10).json())
                    # 絕區零
                    f6 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/zzz/avatars.json", timeout=10).json())
                    f7 = executor.submit(lambda: session.get("https://raw.githubusercontent.com/EnkaNetwork/API-docs/refs/heads/master/store/zzz/weapons.json", timeout=10).json())
                    
                    raw_gs_chars, raw_gs_wpns, raw_gs_loc = f1.result(), f2.result(), f3.result()
                    raw_hsr_chars, raw_hsr_wpns = f4.result(), f5.result()
                    raw_zzz_chars, raw_zzz_wpns = f6.result(), f7.result()
            except Exception as e:
                print(f"❌ [背景作業] 無法取得線上對照表，將跳過圖片載入: {e}")

        fetch_meta()
        zh_tw = raw_gs_loc.get("zh-tw", raw_gs_loc.get("zh-TW", {}))

        # --- C. 建立精確的 IMAGE_PATH_MAP (只存有抽到的) ---
        for game, item_id, name in pulled_items:
            if game == "原神":
                # 原神邏輯：用名字找 Hash，再找路徑
                # 先搜角色
                found = False
                for info in raw_gs_chars.values():
                    if zh_tw.get(str(info.get("NameTextMapHash"))) == name:
                        IMAGE_PATH_MAP["原神"][name] = info.get("SideIconName", "").replace("_Side", "")
                        found = True; break
                if not found: # 再搜武器
                    for info in raw_gs_wpns.values():
                        if zh_tw.get(str(info.get("NameTextMapHash"))) == name:
                            IMAGE_PATH_MAP["原神"][name] = info.get("AwakenIcon", "")
                            break
            
            elif game == "崩鐵":
                path = raw_hsr_chars.get(item_id, {}).get('AvatarSideIconPath') or raw_hsr_wpns.get(item_id, {}).get('ImagePath')
                if path: IMAGE_PATH_MAP["崩鐵"][item_id] = path

            elif game == "絕區零":
                path = raw_zzz_chars.get(item_id, {}).get('CircleIcon') or raw_zzz_wpns.get(item_id, {}).get('ImagePath')
                if path: IMAGE_PATH_MAP["絕區零"][item_id] = path

        # --- D. 最終步驟：平行下載圖片 Bytes 到記憶體 ---
        print("🚀 [背景作業] 3. 開始平行下載專屬五星圖片...")

        def fetch_single_image(item):
            game, item_id, name = item
            key = name if game == "原神" else item_id
            suffix = IMAGE_PATH_MAP.get(game, {}).get(key)
            if not suffix: return

            # 統一網址格式
            if not suffix.startswith("/ui/"):
                if suffix.startswith("/"): suffix = f"/ui{suffix}"
                else: suffix = f"/ui/{suffix}"
            
            img_url = f"https://enka.network{suffix}"
            if not img_url.endswith(".png"): img_url += ".png"

            if img_url not in IMAGE_BYTES_CACHE:
                try:
                    res = session.get(img_url, timeout=5)
                    if res.status_code == 200:
                        IMAGE_BYTES_CACHE[img_url] = res.content
                except: pass
                time.sleep(0.01)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            executor.map(fetch_single_image, pulled_items)

        print("🎉 [背景作業] 所有專屬高星級圖片已平行預載完成！")
        self.preload_finished.emit()