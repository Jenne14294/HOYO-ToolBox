import os
import json
import configparser
import sys
import subprocess

import functions # 引入我們的大腦！

from PyQt5.QtWidgets import (QWidget, QMessageBox)


# ==============================
# 全局變數與設定初始化
# ==============================
local_folder_path = os.environ.get("LOCALAPPDATA")
data_path = os.path.join(local_folder_path, "HoYo ToolBox")  # pyright: ignore[reportArgumentType, reportCallIssue]
config = configparser.ConfigParser()

IMAGE_PATH_MAP = { "原神": {}, "崩鐵": {}, "絕區零": {} }
IMAGE_BYTES_CACHE = {}

CACHE_DIR = "./assets/data"
GENSHIN_LOC_PATH = os.path.join(CACHE_DIR, "gs_loc.json")
GENSHIN_LOC_ETAG = os.path.join(CACHE_DIR, "gs_loc.etag")

os.makedirs(f"{data_path}/user_data",exist_ok=True)
os.makedirs(f"{data_path}/diary",exist_ok=True)

if not os.path.exists("./config.ini"):
    config.add_section('General')
    config.set('General', 'Author', 'Jenne14294')
    config.set('General', 'AppName', 'HOYO ToolBox')
    config.set('General', 'version', '1.17')
    config.add_section('Settings')
    config.set('Settings', 'Language', 'zh-TW')
    with open('config.ini', 'w') as configfile:
        config.write(configfile)

config.read('config.ini')
version = config['General']['version']

def check_version():
    status = functions.check_version()
    if status:
        if ask_update():
            program_path = ".\\updater\\updater.exe"
            subprocess.Popen([program_path], shell=True)
            sys.exit()
    else:
        info_dialog = QMessageBox()
        info_dialog.setIcon(QMessageBox.Information)
        info_dialog.setWindowTitle("HOYO ToolBox")
        info_dialog.setText("沒有發現新版本！")
        info_dialog.setStandardButtons(QMessageBox.Ok)
        info_dialog.exec_()

def ask_update():
    reply = QMessageBox.question(QWidget(), "HOYO ToolBox", "發現新版本，是否要更新到最新版本？",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    return reply == QMessageBox.Yes


def get_avatar_bytes_dynamically(game, item_id, name):
    """瞬間查表並下載圖片 (不存硬碟)"""
    search_key = name if game == "原神" else str(item_id)
    icon_suffix = IMAGE_PATH_MAP.get(game, {}).get(search_key)
    
    if not icon_suffix: return None

    img_url = f"https://enka.network{icon_suffix}"
    if img_url in IMAGE_BYTES_CACHE: return IMAGE_BYTES_CACHE[img_url]
    return None

def get_with_cache_check(url, local_path, etag_path, session):
    """檢查遠端是否有更新，若無更新則回傳本地內容路徑"""
    headers = {}
    
    # 如果本地有 ETag 紀錄，就發送給伺服器比對
    if os.path.exists(local_path) and os.path.exists(etag_path):
        with open(etag_path, "r") as f:
            headers["If-None-Match"] = f.read().strip()

    try:
        response = session.get(url, headers=headers, timeout=15)
        
        if response.status_code == 304:
            print(f"📦 {os.path.basename(local_path)} 無變動，使用本地快取。")
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)
        
        elif response.status_code == 200:
            print(f"📥 {os.path.basename(local_path)} 有更新，正在下載...")
            data = response.json()
            # 存入本地
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            with open(local_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            # 存入新 ETag
            if "ETag" in response.headers:
                with open(etag_path, "w") as f:
                    f.write(response.headers["ETag"])
            return data
            
    except Exception as e:
        print(f"⚠️ 快取檢查失敗: {e}")
        if os.path.exists(local_path):
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)
    return None
