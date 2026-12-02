import os

from PyQt5.QtWidgets import (QVBoxLayout, QHBoxLayout, 
                             QLabel, QFrame, QPushButton, QSizePolicy, QRadioButton, QLayout, QStyle,
                             QDialog, QTextEdit, QCheckBox, QDialogButtonBox)
from PyQt5.QtCore import Qt, QSize, QPoint, QRect
from PyQt5.QtGui import QFont, QPixmap, QFontDatabase

class FlowLayout(QLayout):
    """自動換行的流式佈局"""
    def __init__(self, parent=None, margin=-1, hSpacing=-1, vSpacing=-1):
        super().__init__(parent)
        self._item_list = []
        if margin >= 0: self.setContentsMargins(margin, margin, margin, margin)
        self._h_space = hSpacing
        self._v_space = vSpacing

    def __del__(self):
        item = self.takeAt(0)
        while item: item = self.takeAt(0)

    def addItem(self, item): self._item_list.append(item)
    def horizontalSpacing(self): return self._h_space if self._h_space >= 0 else self.smartSpacing(QStyle.PM_LayoutHorizontalSpacing)
    def verticalSpacing(self): return self._v_space if self._v_space >= 0 else self.smartSpacing(QStyle.PM_LayoutVerticalSpacing)
    def count(self): return len(self._item_list)
    def itemAt(self, index): return self._item_list[index] if 0 <= index < len(self._item_list) else None
    def takeAt(self, index): return self._item_list.pop(index) if 0 <= index < len(self._item_list) else None
    def expandingDirections(self): return Qt.Orientations(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.doLayout(QRect(0, 0, width, 0), True)
    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.doLayout(rect, False)
    def sizeHint(self): return self.minimumSize()
    def minimumSize(self):
        size = QSize()
        for item in self._item_list: size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size
    def smartSpacing(self, pm):
        parent = self.parent()
        if not parent: return -1
        elif parent.isWidgetType(): return parent.style().pixelMetric(pm, None, parent)
        else: return parent.spacing()
    def doLayout(self, rect, testOnly):
        x, y, line_height = rect.x(), rect.y(), 0
        for item in self._item_list:
            wid = item.widget()
            spaceX = self.horizontalSpacing()
            if spaceX == -1: spaceX = wid.style().layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Horizontal)
            spaceY = self.verticalSpacing()
            if spaceY == -1: spaceY = wid.style().layoutSpacing(QSizePolicy.PushButton, QSizePolicy.PushButton, Qt.Vertical)
            nextX = x + item.sizeHint().width() + spaceX
            if nextX - spaceX > rect.right() and line_height > 0:
                x = rect.x()
                y = y + line_height + spaceY
                nextX = x + item.sizeHint().width() + spaceX
                line_height = 0
            if not testOnly: item.setGeometry(QRect(QPoint(x, y), item.sizeHint()))
            x = nextX
            line_height = max(line_height, item.sizeHint().height())
        return y + line_height - rect.y()

class PityItem(QFrame):
    """專門用來顯示『已墊抽數』的卡片"""
    def __init__(self, pity):
        super().__init__()
        self.pity = pity
        self.init_ui()

    def init_ui(self):
        self.setFrameShape(QFrame.StyledPanel)
        self.setFixedSize(480, 100) # 維持跟角色卡片一樣的大小
        self.setToolTip("距離下一次出高星級的墊池抽數")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(30, 5, 30, 5) # 因為沒有頭像，邊距稍微拉大一點讓視覺置中

        # --- 左側標題 ---
        title_label = QLabel("✨ 目前已墊")
        title_label.setObjectName("pityTitle")
        layout.addWidget(title_label)

        layout.addStretch() 

        # --- 右側抽數 ---
        count_label = QLabel(f"{self.pity} 抽")
        count_label.setObjectName("pityCount")
        layout.addWidget(count_label)

        # 顏色邏輯 (墊越多越接近保底，顏色越紅)
        if self.pity < 40: color = "#8BC34A" 
        elif self.pity <= 69: color = "#FF9800" 
        else: color = "#F44336" 

        # 💡 特殊樣式：加上半透明虛線邊框，讓它看起來像「狀態卡」而不是「角色卡」
        self.setStyleSheet(f"""
            PityItem {{ 
                background-color: {color}; 
                border-radius: 12px; 
                border: 3px dashed rgba(255, 255, 255, 0.4); 
            }}
            
            QLabel#pityTitle {{ 
                font-size: 35px;  
                font-weight: bold;
                color: white;
                background: transparent;
            }}
            
            QLabel#pityCount {{
                font-size: 35px;
                font-weight: bold;
                color: white;
                background: transparent;
            }}
        """)

class RecordItem(QFrame):
    """單筆抽卡紀錄卡片 (支援懸停時間與歪標記)"""
    def __init__(self, name, pity, time_str, is_wry=False, image_bytes=None):
        super().__init__()
        self.name = name
        self.pity = pity
        self.time_str = time_str
        self.is_wry = is_wry
        self.image_bytes = image_bytes
        self.init_ui()

    def init_ui(self):
        self.setFrameShape(QFrame.StyledPanel)
        # 💡 高度維持 100，寬度 480 足夠放下大字
        self.setFixedSize(480, 100) 
        self.setToolTip(f"抽取時間：\n{self.time_str}")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 5, 20, 5) # 稍微增加邊距
        layout.setSpacing(15) 

        # --- 頭像部分 (稍微放大到 70x70) ---
        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(70, 70) 
        
        if self.image_bytes:
            self.update_pixmap(self.image_bytes)
            
        self.avatar_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.avatar_label)

        # --- 名字部分 (字級加大到 35) ---
        self.name_label = QLabel(self.name)
        # 這裡設定字級為 35，並確保粗體
        font_size = 16
        
        font_id = QFontDatabase.addApplicationFont("./assets/font.ttf")
        if font_id != -1:
            custom_font_family = QFontDatabase.applicationFontFamilies(font_id)[0]
            self.name_label.setFont(QFont(custom_font_family, font_size, QFont.Bold))
        else:
            self.name_label.setFont(QFont("Microsoft JhengHei", font_size, QFont.Bold))
        
        layout.addWidget(self.name_label)

        # --- 歪 標籤 ---
        if self.is_wry:
            self.wry_label = QLabel("歪")
            self.wry_label.setAlignment(Qt.AlignCenter)
            self.wry_label.setFixedSize(45, 45) # 稍微放大標記
            self.wry_label.setStyleSheet("""
                background-color: #D32F2F; 
                color: white; 
                border-radius: 22px; 
                font-weight: bold; 
                font-size: 20px;
                border: 2px solid white;
            """)
            layout.addWidget(self.wry_label)

        layout.addStretch() 

        # --- 抽數部分 ---
        self.pity_label = QLabel(f"{self.pity} 抽")
        self.pity_label.setFont(QFont("Consolas", 20, QFont.Bold)) # 抽數也稍微放大一點點
        layout.addWidget(self.pity_label)

        # 設定背景色邏輯
        if self.pity < 40: color = "#8BC34A" # 綠
        elif self.pity <= 69: color = "#FF9800" # 橘
        else: color = "#F44336" # 紅

        self.setStyleSheet(f"""
                RecordItem {{ 
                    background-color: {color}; 
                    border-radius: 12px; 
                }}
                
                /* 使用 #ID 選擇器，權限會高於全域的 QLabel */
                QLabel#nameLabel {{ 
                    font-size: 35px;  /* 這裡設定你要的大尺寸 */
                    font-weight: bold;
                    color: white;
                    background: transparent;
                }}
                
                QLabel#pityLabel {{
                    font-size: 28px;
                    font-weight: bold;
                    color: white;
                    background: transparent;
                }}
            """)

    def set_avatar(self, image_bytes):
        """外部補傳圖片時呼叫"""
        self.update_pixmap(image_bytes)
        self.avatar_label.setStyleSheet("background: transparent;")

    def update_pixmap(self, image_bytes):
        """統一更新圖片的邏輯"""
        if image_bytes:
            pixmap = QPixmap()
            pixmap.loadFromData(image_bytes) 
            # 這裡縮放比例改為 70, 70
            scaled_pixmap = pixmap.scaled(70, 70, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.avatar_label.setPixmap(scaled_pixmap)

class InputDialog(QDialog):
    """手動輸入對話框"""
    def __init__(self):
        super().__init__()
        self.setWindowTitle("輸入框")
        main_layout = QVBoxLayout()
        self.label = QLabel("請輸入五星角色/武器和抽數\n每行只能填一個角色或武器\n格式：<角色/武器><抽數>")
        main_layout.addWidget(self.label)
        self.text_input = QTextEdit(self)
        main_layout.addWidget(self.text_input)
        radio_layout = QHBoxLayout()
        self.role_radio = QRadioButton("角色", self)
        self.weapon_radio = QRadioButton("武器", self)
        self.role_radio.setChecked(True)
        radio_layout.addWidget(self.role_radio)
        radio_layout.addWidget(self.weapon_radio)
        main_layout.addLayout(radio_layout)
        self.ok_button = QPushButton("開始計算", self)
        self.ok_button.clicked.connect(self.accept)
        main_layout.addWidget(self.ok_button)
        self.setLayout(main_layout)
        self.setStyleSheet("QWidget { background-color: #2b2b2b; color: white; } QPushButton { background-color: #4CAF50; padding: 10px; border-radius: 5px; }")

    def get_input_text(self): return self.text_input.toPlainText()

class UIGFExportDialog(QDialog):
    """專門用來選擇 UIGF 導出帳號的彈出視窗"""
    def __init__(self, data_path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("選擇要導出至 UIGF 的帳號")
        self.setMinimumWidth(300)
        self.layout = QVBoxLayout(self)

        self.checkboxes = {}
        
        # 掃描 user_data 資料夾內所有的 json 檔案
        folder = f"{data_path}/user_data/"
        if os.path.exists(folder):
            for file in os.listdir(folder):
                if file.endswith(".json"):
                    # 把檔名轉換成好看的顯示名稱 (例如: 原神 - 800000000)
                    display_name = file.replace(".json", "")
                    display_name = display_name.replace("GenshinImpact", "原神").replace("Honkai_StarRail", "崩鐵").replace("ZenlessZoneZero", "絕區零")
                    display_name = display_name.replace("_", " - ")

                    cb = QCheckBox(display_name)
                    cb.setChecked(True) # 預設全選
                    self.layout.addWidget(cb)
                    # 用字典把 CheckBox 和真實檔名綁定起來
                    self.checkboxes[file] = cb

        if not self.checkboxes:
            self.layout.addWidget(QLabel("找不到任何本地帳號紀錄。"))

        # 加入 確認/取消 按鈕
        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self.accept)
        btn_box.rejected.connect(self.reject)
        self.layout.addWidget(btn_box)

    def get_selected_files(self):
        """回傳使用者有打勾的檔案名稱清單"""
        return [file for file, cb in self.checkboxes.items() if cb.isChecked()]