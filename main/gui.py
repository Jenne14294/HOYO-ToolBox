import os
import json
import sys
import subprocess

import functions # 引入我們的大腦！

from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QComboBox, QFrame, QPushButton, QScrollArea, 
                             QRadioButton, QButtonGroup, QFileDialog, QMessageBox, QDialog)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QIcon, QPixmap

from managers.ThreadManager import FetchDataThread, PreloadDictionaryThread
from managers.DialogManager import FlowLayout, RecordItem, PityItem, UIGFExportDialog, InputDialog
from managers.FunctionManager import check_version, ask_update, get_avatar_bytes_dynamically, data_path, version


# ==============================
# 主視窗 (UI 結合 邏輯)
# ==============================
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HOYO ToolBox")
        self.resize(900, 600)
        self.init_ui()
        self.apply_global_style()
        self.change_game()

        self.summary_label.setText("正在背景載入圖片資料庫，請稍候...") # 溫馨提示
        self.preload_thread = PreloadDictionaryThread()
        self.preload_thread.preload_finished.connect(self.on_dictionary_ready)
        self.preload_thread.start()

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        # ----------------- 左側面板 -----------------
        self.left_panel = QFrame()
        self.left_panel.setObjectName("Panel")
        self.left_panel.setFixedWidth(280)
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(15, 15, 15, 15)
        left_layout.setSpacing(15)

        left_layout.addWidget(QLabel("選擇遊戲："))
        self.GameIconGroup = QButtonGroup(self)
        games = [("原神", "./assets/icons/GI.jpeg"), ("崩鐵", "./assets/icons/hsr.png"), ("絕區零", "./assets/icons/zzz.png")]
        
        for name, icon_path in games:
            btn = QRadioButton(name)
            btn.setIcon(QIcon(QPixmap(icon_path)))
            btn.setIconSize(QSize(64, 64))
            self.GameIconGroup.addButton(btn)
            left_layout.addWidget(btn)
        self.GameIconGroup.buttons()[0].setChecked(True)
        for btn in self.GameIconGroup.buttons():
            btn.toggled.connect(self.change_game)

        left_layout.addWidget(QLabel("選擇紀錄帳號："))
        self.account_combo = QComboBox()
        self.account_combo.setStyleSheet("font-size: 24px; padding: 5px;")
        self.account_combo.currentTextChanged.connect(self.update_account_display)
        left_layout.addWidget(self.account_combo)

        self.btn_read = QPushButton("讀取歷史紀錄")
        self.btn_read.setObjectName("OutlineBtn")
        self.btn_read.clicked.connect(self.fetch_data)
        left_layout.addWidget(self.btn_read)

        left_layout.addWidget(QLabel("外部輸入："))
        self.external_combo = QComboBox()
        self.external_combo.addItems(["==選擇方式==", "導入 JSON/UIGF", "手動輸入"])
        self.external_combo.setStyleSheet("font-size: 14px; padding: 5px;")
        self.external_combo.currentTextChanged.connect(self.external_data)
        left_layout.addWidget(self.external_combo)

        left_layout.addWidget(QLabel("導出歷史紀錄："))
        self.export_combo = QComboBox()
        # 加入不同的導出選項
        self.export_combo.addItems(["==選擇格式==", "導出 JSON (標準)", "導出 UIGF 格式"])
        self.export_combo.setStyleSheet("font-size: 14px; padding: 5px;")
        # 連接到新的導出邏輯
        self.export_combo.currentTextChanged.connect(self.handle_export_option)
        left_layout.addWidget(self.export_combo)

        self.btn_update = QPushButton("檢查更新")
        self.btn_update.setObjectName("OutlineBtn")
        self.btn_update.clicked.connect(check_version)
        left_layout.addWidget(self.btn_update)

        left_layout.addStretch()
        self.version_label = QLabel(f"v {version}")
        self.version_label.setStyleSheet("color: #AAAAAA; font-size: 12px;")
        left_layout.addWidget(self.version_label)

        # ----------------- 右側面板 -----------------
        self.right_panel = QFrame()
        self.right_panel.setObjectName("Panel")
        right_layout = QVBoxLayout(self.right_panel)
        right_layout.setContentsMargins(15, 15, 15, 15)
        right_layout.setSpacing(15)

        self.banner_layout = QHBoxLayout()
        self.GachaTypeButtonList = []
        for i in range(6): 
            btn = QPushButton(f"按鈕 {i + 1}")
            btn.setObjectName("OutlineBtn")
            btn.clicked.connect(lambda checked, idx=i: self.show_game_options(idx))
            self.banner_layout.addWidget(btn)
            self.GachaTypeButtonList.append(btn)
        right_layout.addLayout(self.banner_layout)

        self.history_title = QLabel("新手")
        self.history_title.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; font-size: 18px; padding: 10px; border-radius: 5px;")
        right_layout.addWidget(self.history_title)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("border: none; background-color: transparent;")
        
        self.flow_container = QWidget()
        self.flow_layout = FlowLayout(self.flow_container, margin=5, hSpacing=15, vSpacing=15)
        self.flow_container.setLayout(self.flow_layout)
        self.scroll_area.setWidget(self.flow_container)
        right_layout.addWidget(self.scroll_area, stretch=1)

        self.summary_label = QLabel("正在讀取資料...")
        self.summary_label.setObjectName("SummaryBox")
        self.summary_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        right_layout.addWidget(self.summary_label)

        main_layout.addWidget(self.left_panel)
        main_layout.addWidget(self.right_panel, stretch=1)

    # ----------------------------------------
    # 核心邏輯區
    # ----------------------------------------

    def on_dictionary_ready(self):
        self.summary_label.setText("圖庫載入完成！可以開始查詢紀錄囉！")
        self.unlock_ui()
        self.change_game()

    def change_game(self):
        sender = self.sender()
        if sender and hasattr(sender, 'isChecked') and not sender.isChecked():
            return

        accounts = self.get_accounts()
        self.account_combo.blockSignals(True) 
        self.account_combo.clear()
        self.account_combo.addItems(accounts)
        self.account_combo.blockSignals(False)
        self.external_combo.setCurrentIndex(0)
        self.show_game_options(0) 

    def update_account_display(self, account_name):
        if account_name:
            self.show_game_options(0)

    def get_accounts(self):
        account_options = []
        folder_path = f"{data_path}/user_data"
        selected_game = self.GameIconGroup.checkedButton().text()
        if not os.path.exists(folder_path): return account_options
        for file in os.listdir(folder_path):
            start_index = file.find("_", 10)
            end_index = file.find(".json")
            if selected_game == "原神" and file.startswith("GenshinImpact"):
                account_options.append(file[start_index + 1:end_index])
            elif selected_game == "崩鐵" and file.startswith("Honkai_StarRail"):
                account_options.append(file[start_index + 1:end_index])
            elif selected_game == "絕區零" and file.startswith("ZenlessZoneZero"):
                account_options.append(file[start_index + 1:end_index])
        return account_options

    def show_game_options(self, idx=None):
        idx = 0 if not idx else idx
        selected_game = self.GameIconGroup.checkedButton().text()
        
        if selected_game == "原神":
            options = ["資訊", "新手", "常駐", "角色", "武器", "集錄"]
            gameText = "GenshinImpact"
        elif selected_game == "崩鐵":
            options = ["資訊", "新手", "常駐", "角色", "光錐", "聯動角色", "聯動武器"]
            gameText = "Honkai_StarRail"
        else:
            options = ["資訊", "常駐", "代理人", "音擎", "邦布"]
            gameText = "ZenlessZoneZero"

        for i in range(6):
            if i < len(options) - 1:
                self.GachaTypeButtonList[i].setText(options[i + 1])
                self.GachaTypeButtonList[i].show()
            else:
                self.GachaTypeButtonList[i].hide()

        accountID = self.account_combo.currentText()
        if not accountID:
            self.summary_label.setText("找不到帳號資料，請先讀取歷史紀錄")
            self.history_title.setText(options[idx + 1] if idx + 1 < len(options) else "")
            self.clear_flow_layout()
            return

        path = f"{data_path}/user_data/{gameText}_{accountID}.json"
        self.clear_flow_layout()
        banner_name = options[idx + 1]
        self.history_title.setText(banner_name)

        if os.path.exists(path):
            with open(path, "r", encoding="utf8") as file:
                data = json.load(file)

            keys = list(data.keys())
            if "info" in keys: keys.remove("info")
            if idx < len(keys):
                
                cards_to_show = []
                counter = 0
                last_was_standard = False 

                old_to_new_data = data[keys[idx]][::-1]

                for items in old_to_new_data:
                    counter += 1
                    
                    item_id = str(items.get('item_id', ''))
                    rank_type = str(items.get('rank_type', '3'))
                    name = items.get('name', '未知')
                    time_str = items.get('time', '未知時間')
                    
                    is_high_rank = (selected_game != "絕區零" and rank_type == '5') or (selected_game == "絕區零" and rank_type == "4")
                    
                    if is_high_rank:
                        # --- 歪的判斷邏輯開始 ---
                        is_standard = functions.check_is_standard(selected_game, banner_name, name)
                        
                        # 【新規則】：2025/04/26 以後，特定角色強制視為「歪」
                        # 只在限定池（排除新手、常駐）生效
                        if banner_name not in ["新手", "常駐"]:
                            # 2025/04/26 字串比較在標準 ISO 時間格式下是有效的
                            if selected_game == "崩鐵":
                                # 04/09 版本更新開服 (台灣時間 11:00)
                                if time_str >= "2026-04-09 11:00:00" and name in ["符玄", "刃", "希兒"]:
                                    is_standard = True
                                    
                                # 04/22 階段更新 (通常為台灣時間 12:00，若為開服則自行改為 11:00)
                                if time_str >= "2026-04-22 11:00:00" and name in ["雲璃", "銀枝", "銀狼"]:
                                    is_standard = True
                        
                        # 決定這張卡片要不要顯示「歪」標籤
                        is_wry = last_was_standard if banner_name not in ["新手", "常駐"] else False
                        # --- 歪的判斷邏輯結束 ---

                        image_bytes = get_avatar_bytes_dynamically(selected_game, item_id, name)
                        item_widget = RecordItem(name, counter, time_str, is_wry, image_bytes)
                        cards_to_show.append(item_widget)

                        # 更新「上一抽是否為常駐」的狀態給下一張卡片用
                        last_was_standard = is_standard if banner_name not in ["新手", "常駐"] else False
                        counter = 0
                
                # 💡 新增判斷邏輯：原神/崩鐵的新手池，如果總抽數 >= 50，就不顯示「已墊卡片」
                show_pity_card = True
                if selected_game in ["原神", "崩鐵"] and banner_name == "新手":
                    show_pity_card = False

                # 如果條件允許，才把已墊卡片畫出來
                if show_pity_card and counter >= 0:
                    pity_widget = PityItem(counter)
                    self.flow_layout.addWidget(pity_widget)

                for widget in reversed(cards_to_show):
                    self.flow_layout.addWidget(widget)

            try:
                input_data = functions.get_average(idx, path, selected_game, "")
                self.summary_label.setText(input_data)
            except:
                self.summary_label.setText("無法計算平均數據")

    def clear_flow_layout(self):
        while self.flow_layout.count():
            item = self.flow_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def lock_ui(self):
        """鎖定所有控制項，防止執行中誤觸"""
        self.btn_read.setEnabled(False)
        self.btn_read.setText("讀取中請稍候...")  
        self.btn_update.setEnabled(False)
        self.account_combo.setEnabled(False)
        self.external_combo.setEnabled(False)
        self.export_combo.setEnabled(False)
        
        # 鎖定左側遊戲切換
        for btn in self.GameIconGroup.buttons():
            btn.setEnabled(False)
            
        # 🚀 新增：鎖定右側上方的卡池切換按鈕
        for btn in self.GachaTypeButtonList:
            btn.setEnabled(False)

    def unlock_ui(self):
        """解鎖所有控制項"""
        self.btn_read.setEnabled(True)
        self.btn_read.setText("讀取歷史紀錄")
        self.btn_update.setEnabled(True)
        self.account_combo.setEnabled(True)
        self.external_combo.setEnabled(True)
        self.export_combo.setEnabled(True)
        
        # 解鎖左側遊戲切換
        for btn in self.GameIconGroup.buttons():
            btn.setEnabled(True)
            
        # 🚀 新增：解鎖右側上方的卡池切換按鈕
        for btn in self.GachaTypeButtonList:
            btn.setEnabled(True)

    def fetch_data(self):
        self.lock_ui()

        selected_game = self.GameIconGroup.checkedButton().text()
        self.thread = FetchDataThread(selected_game)
        self.thread.update_signal.connect(lambda text: self.summary_label.setText(text))
        self.thread.finished_signal.connect(self.on_thread_finished)
        self.thread.start()

    def on_thread_finished(self):
        self.summary_label.setText("正在解析新獲得的角色與圖片，請稍候...")
        self.unlock_ui()
        
        self.preload_thread = PreloadDictionaryThread()
        # 小精靈抓完圖片後，再真正去重繪畫面 (例如呼叫 change_game 或是你原本畫卡片的函式)
        self.preload_thread.preload_finished.connect(self.on_dictionary_ready) 
        self.preload_thread.start()
        
        self.change_game() 

    def handle_export_option(self, text):
        if text == "==選擇方式==": return

        # ==========================================
        # 選項 1：導出原本的單一 JSON
        # ==========================================
        if text == "導出 JSON (標準)":
            folder_path = QFileDialog.getExistingDirectory(self, "選擇資料夾", "")
            if folder_path:
                try:
                    accountID = self.account_combo.currentText()
                    selected_game = self.GameIconGroup.checkedButton().text()
                    gameText = "GenshinImpact" if selected_game == "原神" else "Honkai_StarRail" if selected_game == "崩鐵" else "ZenlessZoneZero"
                    file_path = f"{data_path}/user_data/{gameText}_{accountID}.json"
                    
                    if not os.path.exists(file_path):
                        QMessageBox.critical(self, "錯誤", "檔案不存在!")
                        self.export_combo.setCurrentIndex(0)
                        return

                    export_path = os.path.join(folder_path, f"{gameText}_{accountID}_export.json")
                    functions.export_json(file_path, export_path, selected_game)
                    QMessageBox.information(self, "提示", "歷史紀錄已導出！")
                except Exception as e:
                    QMessageBox.critical(self, "錯誤", f"導出失敗\n{e}")

        # ==========================================
        # 選項 2：導出 UIGF 格式 (可多選)
        # ==========================================
        elif text == "導出 UIGF 格式":
            # 呼叫我們剛剛寫的彈窗
            dialog = UIGFExportDialog(data_path, self)
            
            if dialog.exec_() == QDialog.Accepted:
                selected_files = dialog.get_selected_files()
                if not selected_files:
                    QMessageBox.warning(self, "警告", "未選擇任何帳號！")
                    self.export_combo.setCurrentIndex(0)
                    return

                # 讓使用者選擇儲存的檔案名稱 (預設叫 UIGF_Export.json)
                save_path, _ = QFileDialog.getSaveFileName(self, "導出 UIGF 紀錄", "UIGF_Export.json", "JSON 檔案 (*.json)")
                if save_path:
                    try:
                        # 呼叫轉換邏輯
                        uigf_data = functions.generate_uigf_data(selected_files)
                        with open(save_path, "w", encoding="utf8") as f:
                            json.dump(uigf_data, f, indent=4, ensure_ascii=False)
                        QMessageBox.information(self, "提示", "UIGF 歷史紀錄已成功打包導出！")
                    except Exception as e:
                        QMessageBox.critical(self, "錯誤", f"UIGF 導出失敗\n{e}")

        # 執行完畢後把選單切回預設值
        self.export_combo.setCurrentIndex(0)

    def external_data(self, input_name):
        if input_name == "手動輸入":
            dialog = InputDialog()
            if dialog.exec_() == QDialog.Accepted:
                text = dialog.get_input_text()
                selected_game = self.GameIconGroup.checkedButton().text()
                result = functions.get_average("", selected_game, text)
                self.summary_label.setText(result)
            self.external_combo.setCurrentIndex(0)
        
        elif input_name == "導入 JSON/UIGF":
            file_path, _ = QFileDialog.getOpenFileName(self, "打開檔案", "", "JSON 檔案 (*.json)")
            if file_path:
                selected_game = self.GameIconGroup.checkedButton().text()
                
                # 取得解析後的資料 (現在會是字典格式：{"原神": {...}, "崩鐵": {...}})
                # 取得解析後的資料 (現在會是 List：[("原神", data1), ("原神", data2), ("崩鐵", data3)])
                extracted_data = functions.extract_data(selected_game, file_path)
                
                if extracted_data == "錯誤的遊戲資料":
                    QMessageBox.critical(self, "錯誤", "錯誤或無法解析的歷史紀錄")
                    return

                last_account = ""

                # ========================================================
                # 🚀 關鍵修改：因為已經是陣列了，直接讀取 tuple 就好，拿掉 .items()
                # ========================================================
                for game_name, game_data in extracted_data:
                    gameText = "GenshinImpact" if game_name == "原神" else "Honkai_StarRail" if game_name == "崩鐵" else "ZenlessZoneZero"
                    
                    account = game_data['info']['uid']
                    last_account = account  # 記下最後一個處理的帳號
                    
                    system_path = f"{data_path}/user_data/{gameText}_{account}.json"

                    if os.path.exists(system_path):
                        game_data = functions.compare_input_data(system_path, game_data, game_name)

                    # 儲存紀錄
                    with open(system_path, "w", encoding="utf8") as file:
                        json.dump(game_data, file, indent=4, ensure_ascii=False)

                # 2. 更新 Combo 選單狀態
                if last_account:
                    self.account_combo.setCurrentText(last_account)
                self.external_combo.setCurrentIndex(0)

                # ==========================================
                # 🚀 3. 呼叫小精靈去掃描並下載新圖片！
                # ==========================================
                self.lock_ui()
                self.summary_label.setText("正在載入最新圖片，請稍候...") # 加個提示讓體驗更好
                
                self.preload_thread = PreloadDictionaryThread()
                # 將信號連接到更新畫面的函式 (等圖片抓完再刷新畫面，才不會破圖)
                self.preload_thread.preload_finished.connect(self.on_dictionary_ready) 
                self.preload_thread.start()

    # ----------------------------------------
    # QSS 全局設計樣式
    # ----------------------------------------
    def apply_global_style(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #2b2b2b;
                color: white;
                font-family: "Microsoft JhengHei";
            }
            QFrame#Panel {
                background-color: #383838; 
                border-radius: 10px;
            }
            
            QRadioButton {
                color: white; 
                background-color: transparent;
                spacing: 10px; 
            }
            
            QPushButton#OutlineBtn {
                background-color: transparent;
                border: 2px solid #4CAF50;
                border-radius: 5px;
                padding: 8px 15px;
                font-size: 16px;
            }
            QPushButton#OutlineBtn:hover {
                background-color: rgba(76, 175, 80, 0.2);
            }
            QPushButton#OutlineBtn:pressed {
                background-color: #4CAF50;
            }
            QComboBox {
                background-color: transparent;
                border: 2px solid #4CAF50;
                border-radius: 5px;
                color: white;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView {
                background-color: #383838;
                border: 1px solid #4CAF50;
            }
            QLabel#SummaryBox {
                background-color: #444444;
                border-radius: 5px;
                padding: 10px;
                font-size: 18px;
                min-height: 80px;
            }
            QScrollBar:vertical {
                background: #2B2C3C; 
                border-radius: 5px; width: 10px;
            }
            QScrollBar::handle:vertical {
                background: #4CAF50; border-radius: 5px; min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { background: none; }
            
            QToolTip {
                background-color: #383838;
                color: white;
                border: 1px solid #4CAF50;
                border-radius: 4px;
                padding: 4px;
                font-size: 18px;
            }
        """)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon("./assets/icons/icon.png"))
    
    status = functions.check_version()
    if status:
        if ask_update():
            program_path = ".\\updater\\updater.exe"
            subprocess.Popen([program_path], shell=True)
            sys.exit()

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())