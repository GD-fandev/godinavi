from godinavi.ui_fonts import current_font_family
import time
import tkinter as tk

from PIL import Image, ImageTk
from map_engine import BUNDLE_DIR
from modal_window import activate_modal, bind_modal_drag, bind_modal_escape, place_modal
from .window_attachment import client_screen_rect, find_godius_window


BG = "#17130f"
PANEL = "#2a2118"
HEADER = "#5a4932"
GOLD = "#d8b15a"
TEXT = "#f1e5c7"
MUTED = "#bda982"


TEXTS = {'ZH': {'window_title': 'GodiNavi 教學', 'close': '關閉', 'mark_all_read': '全部標為已讀', 'read': '已讀', 'unread': '未讀'},
    "KR": {
        "window_title": "가디내비 튜토리얼",
        "close": "닫기",
        "mark_all_read": "모두 읽음처리",
        "read": "읽음",
        "unread": "읽지 않음",
    },
    "JP": {
        "window_title": "ガディナビ チュートリアル",
        "close": "閉じる",
        "mark_all_read": "すべて既読にする",
        "read": "既読",
        "unread": "未読",
    },
    "EN": {
        "window_title": "GodiNavi Tutorial",
        "close": "Close",
        "mark_all_read": "Mark all as read",
        "read": "Read",
        "unread": "Unread",
    },
}

NOTICE_TEXTS = {'ZH': {'title': '教學通知', 'message': '冒險手冊已新增教學。\n請查看新功能的說明。', 'never_show': '不再顯示', 'close': '關閉'},
    "KR": {
        "title": "튜토리얼 안내",
        "message": "모험수첩에 튜토리얼이 추가되었습니다.\n새로운 기능에 대한 설명을 확인해주세요.",
        "never_show": "다시 보지 않음",
        "close": "닫기",
    },
    "JP": {
        "title": "チュートリアルのご案内",
        "message": "冒険手帳にチュートリアルが追加されました。\n新機能の説明をご確認ください。",
        "never_show": "今後表示しない",
        "close": "閉じる",
    },
    "EN": {
        "title": "Tutorial Notice",
        "message": "Tutorials have been added to the Adventure Journal.\nPlease review the explanations of the new features.",
        "never_show": "Don't show again",
        "close": "Close",
    },
}


TUTORIALS = (
    {
        "id": "Tutorial_001_intro",
        "titles": {'ZH': '教學',
            "KR": "튜토리얼",
            "JP": "チュートリアル",
            "EN": "Tutorial",
        },
        "contents": {'ZH': '現在提供以 GodiNavi 新功能為主的使用教學。\n未來會陸續新增教學內容。\n不會僅為新增教學而發布更新。\n\n「全部標為已讀」會將所有未讀教學標為已讀。\n此操作無法復原。',
            "KR": (
                "가디내비의 사용법을 신규기능 위주로 설명하는 튜토리얼이 생겼습니다.\n"
                "여기에 조금씩 튜토리얼을 추가해갈 예정입니다.\n"
                "튜토리얼 추가만을 위한 업데이트는 하지 않을 예정입니다.\n\n"
                "모두 읽음처리를 하실 경우, 읽지 않은 모든 튜토리얼이 읽음처리 됩니다.\n"
                "이 동작은 되돌릴 수 없습니다."
            ),
            "JP": (
                "ガディナビの使い方を、新機能を中心に説明する\n"
                "チュートリアルを追加しました。\n\n"
                "今後、ここに少しずつチュートリアルを追加していく予定です。\n"
                "チュートリアル追加の実を目的としたアップデートは\n"
                "行わない予定です。\n\n"
                "「すべて既読にする」ボタンをクリックすると\n"
                "未読のチュートリアルがすべて既読になります。\n"
                "この動作は元に戻せません。"
            ),
            "EN": (
                "A tutorial focused on GodiNavi's newer features is now available.\n"
                "More tutorials will gradually be added here.\n"
                "Updates will not be released solely to add tutorial entries.\n\n"
                "Marking all as read will mark every unread tutorial as read.\n"
                "This action cannot be undone."
            ),
        },
    },
    {
        "id": "Tutorial_002_monsteroverlay",
        "titles": {'ZH': '怪物浮動清單',
            "KR": "몬스터 오버레이",
            "JP": "モンスターオーバーレイ",
            "EN": "Monster Overlay",
        },
        "blocks": (
            {"image": "icons/godinavi/encyclopedia.jpg", "max_width": 75, "max_height": 70},
            {"text": {'ZH': '怪物圖鑑已新增浮動清單功能。',
                "KR": "몬스터 사전에 몬스터 오버레이 기능을 추가했습니다.",
                "JP": "モンスター図鑑にモンスターオーバーレイ機能を追加しました。",
                "EN": "A monster overlay feature has been added to the Monster Compendium.",
            }},
            {"image": "tutorials/tutorial_002_overlay_enable.png"},
            {"text": {'ZH': '在狩獵區域開啟浮動清單後，\n會在 Godius 視窗上顯示\n該區域怪物的摘要資訊。',
                "KR": (
                    "사냥터에서 오버레이를 활성화 할 경우\n"
                    "해당 사냥터의 몬스터 정보를 요약한 오버레이가\n"
                    "가디우스 화면 위에 생성됩니다."
                ),
                "JP": (
                    "狩場でオーバーレイを有効にすると、\n"
                    "その狩場に出現するモンスター情報をまとめたオーバーレイが\n"
                    "ガディウスの画面上に表示されます。"
                ),
                "EN": (
                    "When the overlay is enabled in a hunting area,\n"
                    "a summary of the monsters found there is displayed\n"
                    "over the Godius window."
                ),
            }},
            {"image": "tutorials/tutorial_002_overlay_edit.png"},
            {"text": {'ZH': '在浮動清單上按滑鼠右鍵進入編輯模式。\n可移動、調整大小及透明度。\n再次按右鍵或點選鎖頭即可結束編輯。',
                "KR": (
                    "오버레이는 오른클릭으로 수정모드로 진입하며\n"
                    "수정모드에서 이동 및 크기조절, 투명도 조절이 가능합니다.\n"
                    "수정모드를 종료하시려면 다시 한 번 오른클릭 하시거나\n"
                    "자물쇠 버튼을 눌러주세요."
                ),
                "JP": (
                    "オーバーレイを右クリックすると編集モードに切り替わり、\n"
                    "位置・サイズ・透明度を調整できます。\n"
                    "編集モードを終了するには、もう一度右クリックするか、\n"
                    "鍵ボタンを押してください。"
                ),
                "EN": (
                    "Right-click the overlay to enter edit mode.\n"
                    "In edit mode, you can move and resize it and adjust its opacity.\n"
                    "To leave edit mode, right-click again or press the lock button."
                ),
            }},
            {"image": "tutorials/tutorial_002_overlay_tooltip.png"},
            {"text": {'ZH': '將游標移到怪物上，\n即可查看摘要提示。',
                "KR": "몬스터에 마우스를 올리면 요약정보를\n툴팁으로 확인 가능합니다.",
                "JP": "モンスターにマウスを合わせると、\n概要をツールチップで確認できます。",
                "EN": "Hover over a monster to view\nits summary in a tooltip.",
            }},
            {"image": "tutorials/tutorial_002_overlay_pk_border.png"},
            {"text": {'ZH': '位於 PK 區域時，邊框會顯示為紅色。',
                "KR": "PK존일 경우 테두리가 빨갛게 표시됩니다.",
                "JP": "PKゾーンでは枠が赤く表示されます。",
                "EN": "In a PK zone, the border is displayed in red.",
            }},
            {"image": "tutorials/tutorial_002_overlay_vertical.png"},
            {"text": {'ZH': '在編輯模式中按「直向」可將清單改為直向排列。\n從 v2.1.2 起，也可將此視窗放在 Godius 視窗外。',
                "KR": (
                    "수정모드에서 세로 버튼을 누르면 리스트를 세로로 정렬할 수 있습니다.\n"
                    "또한 v2.1.2부터 해당 오버레이를 가디우스 창 밖에도 배치할 수 있습니다."
                ),
                "JP": (
                    "編集モードで「縦」ボタンを押すと、リストを縦方向に並べることができます。\n"
                    "また、v2.1.2以降、このオーバーレイをガディウスのウィンドウ外にも配置できます。"
                ),
                "EN": (
                    "In edit mode, press the Vertical button to arrange the list vertically.\n"
                    "Starting with v2.1.2, this overlay can also be positioned outside the Godius window."
                ),
            }},
        ),
    },
    {
        "id": "Tutorial_003_pk_minimap",
        "titles": {'ZH': 'PK 區域小地圖',
            "KR": "PK존의 미니맵",
            "JP": "PKゾーンのミニマップ",
            "EN": "PK Zone Minimap",
        },
        "blocks": (
            {"image": "icons/godinavi/map.jpg", "max_width": 75, "max_height": 70},
            {"text": {'ZH': '進入 PK 區域時，小地圖邊框會變紅，\n右上角也會出現 PK 區域警告。',
                "KR": (
                    "PK존에 진입시 미니맵의 테두리가 붉게 변하며\n"
                    "우측 상단에 PK존 알림을 표시해줍니다."
                ),
                "JP": (
                    "PKゾーンに入るとミニマップの枠が赤くなり、\n"
                    "右上にPKゾーンの警告が表示されます。"
                ),
                "EN": (
                    "When you enter a PK zone, the minimap border turns red\n"
                    "and a PK zone warning appears in the upper-right corner."
                ),
            }},
            {"image": "tutorials/tutorial_003_pk_minimap.png"},
            {"text": {'ZH': '這項設定主要為新手提供提醒。\n若不需要，可從地圖圖示將其關閉。',
                "KR": (
                    "초보자용 설정이므로, 필요없으실 경우\n"
                    "지도아이콘에서 비활성화 할 수 있습니다."
                ),
                "JP": (
                    "初心者向けの設定です。不要な場合は、\n"
                    "地図アイコンから無効にできます。"
                ),
                "EN": (
                    "This setting is intended for beginners. If you do not need it,\n"
                    "you can disable it from the map icon."
                ),
            }},
        ),
    },
    {
        "id": "Tutorial_004_clock_alarm",
        "titles": {'ZH': '時鐘與鬧鐘設定',
            "KR": "시계와 알람설정",
            "JP": "時計とアラーム設定",
            "EN": "Clock and Alarm Settings",
        },
        "blocks": (
            {"image": "icons/godinavi/encyclopedia.jpg", "max_width": 75, "max_height": 70},
            {"text": {'ZH': '從冒險手冊開啟時鐘，\n即可顯示與電腦目前時間同步的時鐘。',
                "KR": (
                    "모험수첩에서 시계 표시를 활성화할 경우\n"
                    "사용자 PC의 현재 시각에 맞춘 시계를 표시합니다."
                ),
                "JP": (
                    "冒険手帳から時計表示を有効にすると、\n"
                    "ユーザーのPCの現在時刻に合わせた時計が表示されます。"
                ),
                "EN": (
                    "Enable the clock display from the Adventure Journal to show\n"
                    "a clock synchronized with your PC's current time."
                ),
            }},
            {"image": "tutorials/tutorial_003_clock_edit.png"},
            {"text": {'ZH': '在時鐘上按右鍵可調整大小、透明度及位置。\n左鍵點選鎖頭或再次按右鍵即可鎖定。',
                "KR": (
                    "시계를 우클릭하면 크기, 투명도, 위치 등을 조절할 수 있습니다.\n"
                    "잠그려면 자물쇠를 좌클릭하거나 시계를 다시 우클릭하세요."
                ),
                "JP": (
                    "時計を右クリックすると、サイズ・透明度・位置などを調整できます。\n"
                    "ロックするには、鍵を左クリックするか、時計をもう一度右クリックしてください。"
                ),
                "EN": (
                    "Right-click the clock to adjust its size, opacity, and position.\n"
                    "To lock it, left-click the lock or right-click the clock again."
                ),
            }},
            {"image": "tutorials/tutorial_003_alarm_settings.png"},
            {"text": {'ZH': '最多可設定五個鬧鐘，時間使用 24 小時制\n（例如下午 4 點為 16:00）。勾選「開啟」後按「關閉」即可啟用。\n也可加入簡短備註。',
                "KR": (
                    "알람은 최대 5개까지 설정할 수 있습니다.\n"
                    "24시간 체계로 설정합니다. (예: 오후 4시 = 16시)\n"
                    "사용에 체크한 뒤 닫기 버튼을 누르면 알람이 활성화됩니다.\n"
                    "간단한 메모도 입력할 수 있습니다."
                ),
                "JP": (
                    "アラームは最大5件まで設定できます。\n"
                    "時刻は24時間制で設定します。（例：午後4時＝16時）\n"
                    "「使用」にチェックして閉じるボタンを押すと、アラームが有効になります。\n"
                    "簡単なメモも入力できます。"
                ),
                "EN": (
                    "You can configure up to five alarms using 24-hour time\n"
                    "(for example, 4 PM is 16:00). Check On and press Close to activate an alarm.\n"
                    "You can also add a short memo."
                ),
            }},
            {"image": "tutorials/tutorial_003_alarm_ringing.png"},
            {"text": {'ZH': '到達設定時間時，鬧鐘會響起，\n並顯示你輸入的備註。',
                "KR": (
                    "설정한 시각이 되면 알람이 울리며,\n"
                    "메모에 입력한 내용도 함께 표시됩니다."
                ),
                "JP": (
                    "設定した時刻になるとアラームが鳴り、\n"
                    "メモに入力した内容も一緒に表示されます。"
                ),
                "EN": (
                    "At the configured time, the alarm sounds and displays\n"
                    "the memo you entered."
                ),
            }},
            {"image": "tutorials/tutorial_003_alarm_snooze.png"},
            {"text": {'ZH': '按「+5 分鐘」可暫停鈴聲並開始五分鐘倒數。\n倒數結束後，鬧鐘會再次響起。\n按「停止」會結束鬧鐘並取消「開啟」勾選。\n下次使用時，請重新啟用。',
                "KR": (
                    "+5min 버튼을 누르면 알람이 잠시 멈추고 5분간 카운트다운합니다.\n"
                    "5분이 지나면 알람이 다시 울립니다.\n"
                    "STOP을 누르면 알람이 종료되고 사용 체크가 해제됩니다.\n"
                    "다시 사용하려면 알람 설정에서 해당 알람을 다시 활성화해야 합니다."
                ),
                "JP": (
                    "「+5min」を押すとアラームが一時停止し、5分間のカウントダウンが始まります。\n"
                    "5分後にアラームが再び鳴ります。\n"
                    "STOPを押すとアラームが終了し、「使用」のチェックが外れます。\n"
                    "再度使用するには、アラーム設定からもう一度有効にしてください。"
                ),
                "EN": (
                    "Press +5min to silence the alarm and start a five-minute countdown.\n"
                    "The alarm sounds again when the countdown ends.\n"
                    "Pressing STOP ends the alarm and clears its On checkbox.\n"
                    "To use it again, enable it again in the alarm settings."
                ),
            }},
        ),
    },
    {
        "id": "Tutorial_005_stopwatch_exp",
        "titles": {'ZH': '計時器與經驗值計算',
            "KR": "스톱워치와 경험치 계산기",
            "JP": "ストップウォッチと経験値計算機",
            "EN": "Stopwatch and EXP Calculator",
        },
        "blocks": (
            {"image": "icons/godinavi/encyclopedia.jpg", "max_width": 75, "max_height": 70},
            {"text": {'ZH': '開啟時鐘後，以左鍵點選時鐘，\n即可在「計時器」分頁使用倒數功能。',
                "KR": (
                    "시계를 활성화한 후 좌클릭하면 스톱워치 탭에서\n"
                    "스톱워치 기능을 사용할 수 있습니다."
                ),
                "JP": (
                    "時計を有効にして左クリックすると、ストップウォッチタブから\n"
                    "ストップウォッチ機能を使用できます。"
                ),
                "EN": (
                    "After enabling the clock, left-click it to use the stopwatch\n"
                    "from the Stopwatch tab."
                ),
            }},
            {"image": "tutorials/tutorial_004_stopwatch_settings.png"},
            {"text": {'ZH': '在此視窗設定倒數時間。開啟浮動視窗後，\n會顯示小型計時器。按右鍵後即可移動、\n調整大小及透明度。',
                "KR": (
                    "이 창에서 카운트할 시간을 설정합니다.\n"
                    "오버레이를 활성화하면 오른클릭으로 이동, 크기와 투명도를 조절할 수 있는\n"
                    "간편한 별도 스톱워치 창이 활성화됩니다."
                ),
                "JP": (
                    "この画面でカウントする時間を設定します。\n"
                    "オーバーレイを有効にすると、右クリックで移動・サイズ・透明度を調整できる\n"
                    "コンパクトなストップウォッチウィンドウが表示されます。"
                ),
                "EN": (
                    "Set the countdown duration in this window. Enabling the overlay displays\n"
                    "a compact stopwatch window that can be moved and resized and have its opacity\n"
                    "adjusted after you right-click it."
                ),
            }},
            {"image": "tutorials/tutorial_004_stopwatch_overlay.png"},
            {"text": {'ZH': '使用「開始」、「暫停」、「停止」控制主視窗設定的倒數。\n開啟最後 5 秒提醒時，會在最後五秒播放語音倒數。',
                "KR": (
                    "시작, 일시정지, 중단 버튼으로 메인 창에서 설정한 시간의\n"
                    "카운트다운을 조작할 수 있습니다.\n"
                    "5초 전 알림을 설정하면 종료 5초 전부터 숫자를 세는 음성이 재생됩니다."
                ),
                "JP": (
                    "開始・一時停止・中止ボタンで、メイン画面に設定した時間の\n"
                    "カウントダウンを操作できます。\n"
                    "5秒前通知を有効にすると、終了5秒前から音声でカウントダウンします。"
                ),
                "EN": (
                    "Use Start, Pause, and Stop to control the countdown configured in the main window.\n"
                    "When the 5-second warning is enabled, a voice counts down the final five seconds."
                ),
            }},
            {"image": "tutorials/tutorial_004_exp_tracking.png"},
            {"text": {'ZH': '經驗值追蹤會記錄計時器開始時辨識到的經驗值，\n並在倒數結束時再次讀取，以計算期間獲得的經驗值百分比。',
                "KR": (
                    "경험치 측정을 활성화하면 스톱워치 시작 시점의 경험치를 기억한 뒤\n"
                    "종료 시점의 경험치를 다시 읽어옵니다.\n"
                    "설정한 시간 동안 획득한 경험치를 퍼센트로 알려줍니다."
                ),
                "JP": (
                    "経験値測定を有効にすると、開始時の経験値を記録し、\n"
                    "終了時に経験値をもう一度読み取ります。\n"
                    "設定時間内に獲得した経験値をパーセントで表示します。"
                ),
                "EN": (
                    "EXP tracking remembers the recognized EXP when the stopwatch starts and reads it\n"
                    "again when the countdown ends, then reports the percentage gained during that time."
                ),
            }},
            {"image": "tutorials/tutorial_004_exp_region.png"},
            {"text": {'ZH': '使用「設定範圍」指定 OCR 區域。如上圖所示，\n將完整的經驗值百分比放入範圍後，按右側的完成按鈕。',
                "KR": (
                    "영역 설정에서 OCR 인식 범위를 지정해야 합니다.\n"
                    "위 스크린샷처럼 경험치 퍼센트 숫자 전체가 들어오도록 설정하세요.\n"
                    "설정이 끝나면 OCR 인식 영역 오른쪽의 설정 완료 버튼을 누르세요."
                ),
                "JP": (
                    "範囲設定からOCRの認識範囲を指定する必要があります。\n"
                    "上の画像のように経験値のパーセント全体が入るように設定してください。\n"
                    "設定後、OCR認識範囲の右側にある設定完了ボタンを押します。"
                ),
                "EN": (
                    "Use Set region to define the OCR area. Position it so the complete EXP percentage\n"
                    "is inside the region, as shown above, then press the completion button on its right."
                ),
            }},
            {"image": "tutorials/tutorial_004_exp_recognized.png"},
            {"text": {'ZH': '辨識正常時，讀取值會與角色目前的經驗值相同。',
                "KR": "정상적으로 인식되면 현재 캐릭터 경험치와 인식된 경험치가 동일하게 표시됩니다.",
                "JP": "正常に認識されると、現在のキャラクター経験値と認識値が同じ値で表示されます。",
                "EN": "When recognition works correctly, the recognized value matches your character's current EXP.",
            }},
            {"image": "tutorials/tutorial_004_character_info.png"},
            {"text": {'ZH': '請注意：至少在開始計時及結束前，必須開啟角色資訊視窗。\n最後 5 秒提醒可協助掌握時機。',
                "KR": (
                    "주의: 적어도 시작 시점과 종료 직전에는 위 스크린샷처럼\n"
                    "내 캐릭터 정보창이 열려 있어야 합니다.\n"
                    "5초 전 알림을 활성화하면 정보창을 열 타이밍을 쉽게 파악할 수 있습니다."
                ),
                "JP": (
                    "注意：少なくとも開始時と終了直前には、上の画像のように\n"
                    "自分のキャラクター情報画面を開いておく必要があります。\n"
                    "5秒前通知を有効にすると、情報画面を開くタイミングが分かりやすくなります。"
                ),
                "EN": (
                    "Important: your character information window must be open at least when the timer starts\n"
                    "and just before it ends. The 5-second warning makes the timing easier to recognize."
                ),
            }},
            {"image": "tutorials/tutorial_004_live_gain.png"},
            {"text": {'ZH': '若測量期間持續開啟角色資訊視窗，\n也能如上圖即時查看獲得的經驗值。',
                "KR": (
                    "측정하는 동안 캐릭터 정보창을 계속 열어두면\n"
                    "위와 같이 획득한 경험치를 실시간으로 확인할 수도 있습니다."
                ),
                "JP": (
                    "測定中にキャラクター情報画面を開いたままにすると、\n"
                    "上のように獲得経験値をリアルタイムで確認できます。"
                ),
                "EN": (
                    "If you keep the character information window open during measurement,\n"
                    "you can also monitor the EXP gained in real time, as shown above."
                ),
            }},
            {"image": "tutorials/tutorial_004_exp_meter.png"},
            {"text": {'ZH': '經驗值計量表於 v2.1.2 加入。\n開啟後，會在計時器運作時顯示即時每小時經驗值獲取率。',
                "KR": (
                    "v2.1.2부터 경험치 미터기가 추가되었습니다.\n"
                    "활성화하면 스톱워치 사용 중 실시간으로 시간당 경험치 획득 효율을 표시합니다."
                ),
                "JP": (
                    "v2.1.2から経験値メーターが追加されました。\n"
                    "有効にすると、ストップウォッチ使用中に1時間あたりの経験値獲得効率をリアルタイムで表示します。"
                ),
                "EN": (
                    "The EXP meter was added in v2.1.2.\n"
                    "When enabled, it displays your real-time EXP gain rate per hour while the stopwatch is running."
                ),
            }},
            {"image": "tutorials/tutorial_004_exp_meter_overlay.png"},
            {"text": {'ZH': '一起追求最高效率吧！',
                "KR": "극한의 효율을 향해 달려봅시다!!",
                "JP": "限界まで効率を追求してみましょう！！",
                "EN": "Let's push for maximum efficiency!!",
            }},
        ),
    },
    {
        "id": "Tutorial_006_buff_manual_mode",
        "titles": {'ZH': '增益計時器手動模式',
            "KR": "버프 타이머의 수동모드",
            "JP": "バフタイマーの手動モード",
            "EN": "Buff Timer Manual Mode",
        },
        "blocks": (
            {"image": "icons/godinavi/buff_timer.jpg", "max_width": 75, "max_height": 70},
            {"text": {'ZH': '你也可以手動啟動增益計時器。',
                "KR": "버프 타이머를 수동으로 시작할 수 있습니다.",
                "JP": "バフタイマーを手動で開始できます。",
                "EN": "You can start the buff timer manually.",
            }},
            {"image": "tutorials/tutorial_006_buff_manual_mode.png"},
            {"text": {'ZH': '在工具列的「增益效果計時器」選單中開啟「手動啟動模式」。\n開啟後的操作如下。\n\n1. 左鍵連按兩下增益計時器：開始 600 秒冰增益倒數，或停止目前的倒數。\n2. 右鍵連按兩下增益計時器：開始 600 秒火增益倒數，或停止目前的倒數。\n3. Shift + S：開始 600 秒冰增益倒數，或停止目前的倒數。\n4. Shift + D：開始 600 秒火增益倒數，或停止目前的倒數。',
                "KR": (
                    "툴바의 버프타이머 메뉴에서 수동시작모드를 활성화 해주십시오.\n"
                    "활성화 하면 이하의 내용대로 동작합니다.\n\n"
                    "1. 버프 타이머를 왼쪽 더블클릭 : 얼음버프 600초 카운트 또는 현재 카운트 비활성화\n"
                    "2. 버프 타이머를 오른쪽 더블클릭 : 불버프 600초 카운트 또는 현재 카운트 비활성화\n"
                    "3. Shift + S : 얼음버프 600초 카운트 또는 현재 카운트 비활성화\n"
                    "4. Shift + D : 불버프 600초 카운트 또는 현재 카운트 비활성화"
                ),
                "JP": (
                    "ツールバーのバフタイマーメニューで手動開始モードを有効にしてください。\n"
                    "有効にすると、以下のように動作します。\n\n"
                    "1. バフタイマーを左ダブルクリック：氷バフの600秒カウント開始、または現在のカウント停止\n"
                    "2. バフタイマーを右ダブルクリック：炎バフの600秒カウント開始、または現在のカウント停止\n"
                    "3. Shift + S：氷バフの600秒カウント開始、または現在のカウント停止\n"
                    "4. Shift + D：炎バフの600秒カウント開始、または現在のカウント停止"
                ),
                "EN": (
                    "Enable Manual start mode in the toolbar's Buff Timer menu.\n"
                    "When enabled, it works as follows.\n\n"
                    "1. Double-click the buff timer with the left mouse button: start a 600-second ice buff countdown or stop the current countdown.\n"
                    "2. Double-click the buff timer with the right mouse button: start a 600-second fire buff countdown or stop the current countdown.\n"
                    "3. Shift + S: start a 600-second ice buff countdown or stop the current countdown.\n"
                    "4. Shift + D: start a 600-second fire buff countdown or stop the current countdown."
                ),
            }},
            {"text": {'ZH': 'Shift + S 或 D 與移動按鍵重疊，可能同時移動角色。\n這些快捷鍵以操作方便為優先；若不方便，請改用滑鼠連按兩下。',
                "KR": (
                    "Shift + S 또는 D의 경우 이동키와 겹쳐서 캐릭터가 움직일 수 있으나\n"
                    "사용성을 보다 우선한 관계로, 불편하신 분들은 더블클릭으로 작동 부탁드립니다."
                ),
                "JP": (
                    "Shift + SまたはDは移動キーと重なるため、キャラクターが動くことがあります。\n"
                    "使いやすさを優先した操作のため、気になる場合はダブルクリックをご利用ください。"
                ),
                "EN": (
                    "Shift + S or D may also move your character because these shortcuts overlap with movement keys.\n"
                    "These shortcuts prioritize ease of use. If this is inconvenient, please use double-clicks instead."
                ),
            }},
            {"text": {'ZH': 'GodiNavi 並未與 Godius 深度整合。\n在手動模式下於聊天中輸入大寫 S 或 D，\n可能意外啟動或停止倒數。',
                "KR": (
                    "가디내비는 가디우스와 깊게 연동된 프로그램이 아닌 관계로\n"
                    "이용중 채팅에 대문자 S 또는 대문자 D를 입력하시면 의도치 않게\n"
                    "카운트가 개시되거나 중단될 수 있습니다."
                ),
                "JP": (
                    "ガディナビはガディウスと深く連携するプログラムではないため、\n"
                    "使用中にチャットで大文字のSやDを入力すると、\n"
                    "意図せずカウントが開始または停止することがあります。"
                ),
                "EN": (
                    "GodiNavi is not deeply integrated with Godius.\n"
                    "Typing a capital S or D in chat while using manual mode\n"
                    "may unintentionally start or stop the countdown."
                ),
            }},
            {"image": "tutorials/tutorial_006_buff_manual_settings.png"},
            {"text": {'ZH': '若想使用其他組合鍵，\n可在增益計時器的\n「手動啟動模式按鍵設定」中自訂。',
                "KR": (
                    "기본 키 조합이 마음에 들지 않으시다면\n"
                    "버프타이머 수동시작모드 키 설정메뉴를 통해\n"
                    "직접 변경도 가능합니다."
                ),
                "JP": (
                    "初期設定のキーの組み合わせが使いにくい場合は、\n"
                    "バフタイマーの「手動開始モードのキー設定」メニューから\n"
                    "お好みの組み合わせに変更できます。"
                ),
                "EN": (
                    "If you prefer a different key combination,\n"
                    "you can customize it through the Buff Timer's\n"
                    "Manual start mode key settings menu."
                ),
            }},
        ),
    },
    {'id': 'Tutorial_007_auto_ocr',
     'titles': {'ZH': '自動 OCR 範圍', 'KR': 'OCR 영역 자동지정', 'JP': 'OCR領域の自動設定', 'EN': 'Automatic OCR Regions'},
     'blocks': ({'image': 'icons/godinavi/settings.jpg', 'max_width': 75, 'max_height': 70},
                {'text': {'ZH': 'OCR 範圍現在會自動設定。調整遊戲視窗大小時，辨識範圍也會隨之調整。', 'KR': 'OCR 영역이 자동으로 설정됩니다. 게임 창 크기가 바뀌면 그에 맞춰 인식 영역도 자동으로 조정됩니다.',
                          'JP': 'OCR領域は自動で設定されます。ゲームウィンドウのサイズを変更すると、それに合わせて認識領域も自動で調整されます。',
                          'EN': 'OCR regions are now set automatically. When you resize the game window, the '
                                'recognition regions adjust to match.'}},
                {'image': 'tutorials/tutorial_007_auto_ocr.png'},
                {'text': {'ZH': '若設定中如圖顯示「手動 OCR 範圍：關閉」，代表自動辨識已啟用。若文字辨識不正常，可開啟此選項，像舊版 GodiNavi 一樣手動調整 OCR 範圍。', 'KR': '설정에서 이미지와 같이 수동 OCR 영역 지정이 꺼져 있으면 자동 인식 모드입니다. 내용이 제대로 인식되지 않는다면 이 옵션을 켜고, 기존 '
                                '가디내비처럼 OCR 영역을 직접 조정해 주세요.',
                          'JP': '設定で画像のように「手動OCR領域指定」がオフになっている場合は、自動認識モードです。内容が正しく認識されない場合は、この設定をオンにして、従来のガディナビと同じようにOCR領域を手動で調整してください。',
                          'EN': 'If Settings shows Manual OCR regions : off, as in the image, automatic '
                                'recognition is enabled. If text is not being recognized correctly, turn this '
                                'option on and adjust the OCR regions manually, just as in previous versions of '
                                'GodiNavi.'}},
                {'text': {'ZH': '在自動模式下開啟 OCR 範圍調整時，只會顯示目前範圍供確認，無法移動或調整大小。', 'KR': '자동 지정 상태에서 OCR 영역 조정 모드에 들어가면 현재 인식 중인 영역을 확인할 수 있습니다. 이때는 영역을 이동하거나 크기를 변경할 수 '
                                '없습니다.',
                          'JP': '自動設定中にOCR領域の調整モードを開くと、現在の認識領域を確認できます。この状態では、領域の移動やサイズ変更はできません。',
                          'EN': 'Opening OCR region adjustment mode while automatic mode is enabled shows the '
                                'current recognition regions for reference only. You cannot move or resize '
                                'them.'}})},
    {'id': 'Tutorial_008_map_features',
     'titles': {'ZH': '地圖功能更新', 'KR': '지도기능 강화', 'JP': '地図機能の強化', 'EN': 'Enhanced Map Features'},
     'blocks': ({'image': 'icons/godinavi/map.jpg', 'max_width': 75, 'max_height': 70},
                {'text': {'ZH': '地圖功能已全面更新。', 'KR': '지도 기능을 새롭게 개선했습니다.',
                          'JP': '地図機能を一新しました。',
                          'EN': 'The map features have been revamped.'}},
                {'image': 'tutorials/tutorial_008_map_menu.png'},
                {'text': {'ZH': '從地圖圖示選單開啟「地圖設定」，即可自訂地圖顯示內容。\n可調整出入口標籤、設施標籤及其他顯示選項。', 'KR': '지도 아이콘의 메뉴에서 지도 설정을 누르면 지도 위의 표시를 원하는 대로 설정할 수 있습니다.\n'
                                '입구 라벨이나 시설 라벨 등 다양한 표시를 조절할 수 있습니다.',
                          'JP': '地図アイコンのメニューから「地図設定」を開くと、地図上の表示を自由に設定できます。\n出入口や施設のラベルなど、さまざまな表示を調整できます。',
                          'EN': 'Open Map settings from the map icon menu to customize what appears on the map.\n'
                                'You can adjust entrance labels, facility labels, and other display options.'}},
                {'image': 'tutorials/tutorial_008_map_settings.png'},
                {'text': {'ZH': '在地圖圖示選單開啟「設施標記」後，進入城鎮時，小地圖上方會出現設施按鈕。點選按鈕即可顯示城鎮設施的位置。', 'KR': '지도 아이콘의 메뉴에서 시설 표시 기능을 켜면, 마을에서 각 시설의 위치를 표시하는 버튼이 미니맵 위에 나타납니다.',
                          'JP': '地図アイコンのメニューで施設の位置表示をオンにすると、町では各施設の位置を表示するボタンがミニマップの上に表示されます。',
                          'EN': 'Turn on Facility markers from the map icon menu to show buttons above the '
                                'minimap while in town. Use these buttons to display the locations of town '
                                'facilities.'}},
                {'image': 'tutorials/tutorial_008_facilities.png'},
                {'text': {'ZH': '一次只能顯示一種設施。', 'KR': '시설은 한 번에 한 종류만 표시할 수 있습니다.',
                          'JP': '施設は一度に1種類だけ表示できます。',
                          'EN': 'Only one type of facility can be displayed at a time.'}})},

)


TUTORIALS += ({'id': 'Tutorial_009_playtime',
  'titles': {'KR': '플레이타임 측정과 알림 설정',
             'JP': 'プレイ時間の計測と通知設定',
             'EN': 'Playtime tracking and alert settings',
             'ZH': '遊玩時間計算與提醒設定'},
  'blocks': [{'image': 'icons/godinavi/settings.jpg', 'max_width': 75, 'max_height': 70},
             {'image': 'tutorials/tutorial_009_playtime_menu.png'},
             {'text': {'KR': '이제 내 캐릭터별 오늘의 플레이타임을 알아볼 수 있습니다.\n'
                             '우측 상단 UI의 최대 HP/MP/SP를 읽어 고유 캐릭터를 판단합니다.\n'
                             '때문에 엄밀하게는 가디우스의 플레이타임이 아니라 가디내비의 가동시간이라고 하는 것이 정확한 표현입니다.\n'
                             '\n'
                             '우측 상단의 UI가 가려지면 플레이타임 측정이 중단되므로 정확한 결과를 얻고 싶으시다면 우측 상단 UI가 가려지지 않도록 해주세요.\n'
                             '레벨업을 통해 최대치가 변경되면 해당 캐릭터의 정보를 갱신합니다.\n'
                             '플레이하는 캐릭터를 변경하면 별도로 플레이타임을 측정합니다.\n'
                             '캐릭터의 HP/MP/SP로 구분하기 때문에 공교롭게도 다른 캐릭터임에도 해당 수치가 완전히 동일하면 가디내비는 캐릭터를 구분할 수 없음에 '
                             '주의해주세요.',
                       'JP': 'キャラクターごとに今日のプレイ時間を確認できるようになりました。画面右上のUIに表示される最大HP/MP/SPを読み取り、キャラクターを識別します。厳密にはガディウス全体のプレイ時間ではなく、ガディナビの稼働中に計測した時間です。\n'
                             '\n'
                             '右上のUIが隠れると計測が中断されます。正確に計測するにはUIを隠さないようにしてください。レベルアップで最大値が変わるとキャラクター情報を更新します。キャラクターを切り替えると別々に計測します。別のキャラクターでも最大HP/MP/SPがすべて同じ場合、ガディナビは区別できません。',
                       'EN': "You can now check today's playtime for each character. GodiNavi identifies "
                             'characters by reading maximum HP/MP/SP from the upper-right UI. Strictly '
                             'speaking, this measures time tracked while GodiNavi is running, rather than '
                             'all time spent in Godius.\n'
                             '\n'
                             'Tracking pauses when the upper-right UI is covered. Keep it visible for '
                             "accurate results. When leveling up changes the maximum values, the character's "
                             'information is updated. Switching characters tracks their playtime separately. '
                             'If different characters happen to have exactly the same maximum HP/MP/SP, '
                             'GodiNavi cannot distinguish them.',
                       'ZH': '現在可以查看每個角色今天的遊玩時間。GodiNavi會讀取右上角UI的最大HP/MP/SP來識別角色。嚴格來說，這是GodiNavi運行期間所計算的時間，而非所有Godius遊玩時間。\n'
                             '\n'
                             '右上角UI被遮住時會暫停計時。若要獲得準確結果，請保持UI可見。升級導致最大值改變時，會更新角色資訊。切換角色後會分別計算時間。如果不同角色的最大HP/MP/SP恰好完全相同，GodiNavi將無法區分。'}},
             {'image': 'tutorials/tutorial_009_playtime_alert.png'},
             {'text': {'KR': '메뉴를 클릭하면 플레이타임 알림을 설정할 수 있습니다.\n'
                             '플레이타임은 매일 0시에 초기화되며 고유 캐릭터 판단을 처음부터 다시합니다.\n'
                             '\n'
                             '캐릭터의 고유정보는 외부 네트워크로 공유되지 않으며, 이에 따라 하루에 다른 여러 PC에서 플레이한 기록은 합산되지 않습니다.',
                       'JP': 'メニューをクリックするとプレイ時間通知を設定できます。プレイ時間は毎日0時にリセットされ、キャラクターの識別も最初から行います。\n'
                             '\n'
                             'キャラクターの識別情報は外部ネットワークに共有されません。そのため、同じ日に複数のPCでプレイした時間は合算されません。',
                       'EN': 'Click the menu to configure playtime alerts. Playtime resets at midnight every '
                             'day, and character identification starts afresh.\n'
                             '\n'
                             'Character identifiers are not shared over external networks, so playtime from '
                             'different PCs on the same day is not combined.',
                       'ZH': '點擊選單即可設定遊玩時間提醒。遊玩時間每天0時重設，並重新識別角色。\n'
                             '\n'
                             '角色識別資訊不會透過外部網路分享，因此同一天在不同PC上的遊玩時間不會合併。'}}]},)

class TutorialUI:
    def __init__(self, master, language_provider, config, save_config):
        self.master = master
        self.language_provider = language_provider
        self.config = config
        self.save_config = save_config
        self.window = None
        self.built_language = None
        self.listbox = None
        self.title_label = None
        self.content_label = None
        self.content_text = None
        self.content_images = []
        self.content_render_job = None
        self.mark_all_button = None
        self.selected_index = 0
        self.notice_window = None
        self.notice_icon = None
        self.notice_close_callback = None
        self.notice_shown_this_session = False

    def language(self):
        value = self.language_provider() if self.language_provider else "KR"
        return value if value in TEXTS else "EN"

    def texts(self):
        return TEXTS[self.language()]

    def read_flags(self):
        value = self.config.setdefault("tutorial_read_flags", {})
        if not isinstance(value, dict):
            value = {}
            self.config["tutorial_read_flags"] = value
        # Preserve read state from IDs used before sequential numbering.
        for old_id, new_id in (
            ("tutorial_intro", "Tutorial_001_intro"),
            ("Tutorial_003_clock_alarm", "Tutorial_004_clock_alarm"),
            ("Tutorial_004_stopwatch_exp", "Tutorial_005_stopwatch_exp"),
        ):
            if old_id in value:
                value.setdefault(new_id, value.pop(old_id))
        return value

    def is_read(self, tutorial):
        return bool(self.read_flags().get(tutorial["id"], False))

    def has_unread(self):
        return any(not self.is_read(tutorial) for tutorial in TUTORIALS)

    def alert_badge(self):
        if not self.has_unread():
            return ""
        phase = time.monotonic() % 1.0
        opacity = phase / 0.5 if phase < 0.5 else (1.0 - phase) / 0.5
        return "!", max(0, min(100, round(opacity * 20) * 5))

    def should_show_notice(self):
        return (
            bool(self.config.get("onboarding_complete"))
            and not bool(self.config.get("tutorial_notice_dismissed", False))
            and not self.notice_shown_this_session
            and self.has_unread()
        )

    def show_notice(self, close_callback=None):
        if close_callback is not None:
            self.notice_close_callback = close_callback
        if self.notice_window and self.notice_window.winfo_exists():
            self.notice_window.deiconify()
            self.notice_window.lift()
            activate_modal(self.notice_window)
            return
        self.notice_shown_this_session = True
        text = NOTICE_TEXTS[self.language()]
        window = tk.Toplevel(self.master)
        self.notice_window = window
        window.withdraw()
        window.overrideredirect(True)
        window.configure(bg=GOLD)
        window.transient(self.master)
        outer = tk.Frame(window, bg=BG, padx=1, pady=1)
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        header = tk.Frame(outer, bg=HEADER, height=44, cursor="fleur")
        header.pack(fill="x")
        header.pack_propagate(False)
        title = tk.Label(
            header, text=text["title"], bg=HEADER, fg="#ffe09a", anchor="w",
            padx=14, font=(current_font_family(), 11, "bold"), cursor="fleur",
        )
        title.pack(fill="both", expand=True)
        content = tk.Frame(outer, bg=BG, padx=18, pady=18)
        content.pack(fill="both", expand=True)
        try:
            with Image.open(BUNDLE_DIR / "assets" / "icons" / "godinavi" / "encyclopedia.jpg") as source:
                icon = source.convert("RGBA").resize((75, 70), Image.Resampling.LANCZOS)
            self.notice_icon = ImageTk.PhotoImage(icon, master=window)
            tk.Label(content, image=self.notice_icon, bg=BG, bd=0).pack(side="left", padx=(0, 16))
        except (OSError, ValueError, tk.TclError):
            self.notice_icon = None
        tk.Label(
            content, text=text["message"], bg=BG, fg=TEXT, justify="left", anchor="w",
            font=(current_font_family(), 10),
        ).pack(side="left", fill="both", expand=True)
        footer = tk.Frame(outer, bg=PANEL, padx=12, pady=10)
        footer.pack(fill="x")
        tk.Button(
            footer, text=text["close"], command=lambda: self.close_notice(False),
            bg="#3b3022", fg="#f3d68f", activebackground=HEADER, activeforeground="#fff4d2",
            relief="flat", bd=0, padx=18, pady=6, font=(current_font_family(), 9, "bold"), cursor="hand2",
        ).pack(side="right")
        tk.Button(
            footer, text=text["never_show"], command=lambda: self.close_notice(True),
            bg="#6b5537", fg="#fff1c9", activebackground="#806846", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, font=(current_font_family(), 9), cursor="hand2",
        ).pack(side="right", padx=(0, 8))

        def bounds():
            owner = find_godius_window()
            return client_screen_rect(owner) if owner else (0, 0, window.winfo_screenwidth(), window.winfo_screenheight())

        bind_modal_drag(window, (header, title), bounds, "tutorial_notice")
        bind_modal_escape(window, lambda: self.close_notice(False))
        place_modal(window, minimum_width=540, minimum_height=245, position_key="tutorial_notice")
        activate_modal(window)

    def close_notice(self, never_show=False):
        if never_show:
            self.config["tutorial_notice_dismissed"] = True
            self.save_config()
        if self.notice_window and self.notice_window.winfo_exists():
            self.notice_window.destroy()
        self.notice_window = None
        self.notice_icon = None
        callback, self.notice_close_callback = self.notice_close_callback, None
        if callback:
            callback()

    def open(self):
        language = self.language()
        if self.window and self.window.winfo_exists() and self.built_language != language:
            self.window.destroy()
            self.window = None
        if not self.window or not self.window.winfo_exists():
            self.build_window()
        self.window.deiconify()
        self.window.lift()
        activate_modal(self.window)
        first_unread = next((index for index, item in enumerate(TUTORIALS) if not self.is_read(item)), None)
        self.select_tutorial(first_unread if first_unread is not None else min(self.selected_index, len(TUTORIALS) - 1))

    def build_window(self):
        text = self.texts()
        window = tk.Toplevel(self.master)
        self.window = window
        self.built_language = self.language()
        window.overrideredirect(True)
        window.configure(bg=GOLD)
        window.withdraw()
        outer = tk.Frame(window, bg=BG, padx=1, pady=1)
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        header = tk.Frame(outer, bg=HEADER, height=46, cursor="fleur")
        header.pack(fill="x")
        header.pack_propagate(False)
        header_label = tk.Label(
            header, text=text["window_title"], bg=HEADER, fg="#ffe09a",
            anchor="w", padx=14, font=(current_font_family(), 12, "bold"), cursor="fleur",
        )
        header_label.pack(fill="both", expand=True)

        body = tk.Frame(outer, bg=BG, padx=12, pady=12)
        body.pack(fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1, uniform="tutorial_columns")
        body.grid_columnconfigure(1, weight=3, uniform="tutorial_columns")

        left = tk.Frame(body, bg=PANEL, highlightbackground="#6b5537", highlightthickness=1)
        right = tk.Frame(body, bg=PANEL, highlightbackground="#6b5537", highlightthickness=1)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.listbox = tk.Listbox(
            left, bg=PANEL, fg=TEXT, selectbackground=HEADER, selectforeground="#fff1c9",
            relief="flat", bd=0, highlightthickness=0, activestyle="none",
            font=(current_font_family(), 10), exportselection=False, cursor="hand2",
        )
        self.listbox.pack(fill="both", expand=True, padx=8, pady=8)
        self.listbox.bind("<<ListboxSelect>>", self.on_list_selected)

        self.title_label = tk.Label(
            right, text="", bg=PANEL, fg="#ffe09a", anchor="w",
            padx=18, pady=14, font=(current_font_family(), 13, "bold"),
        )
        self.title_label.pack(fill="x")
        content_frame = tk.Frame(right, bg=PANEL)
        content_frame.pack(fill="both", expand=True, padx=(18, 6), pady=(6, 12))
        content_scrollbar = tk.Scrollbar(
            content_frame, orient="vertical", bg=HEADER, troughcolor=PANEL,
            activebackground="#806846", relief="flat", bd=0,
        )
        self.content_text = tk.Text(
            content_frame, bg=PANEL, fg=TEXT, wrap="word", relief="flat", bd=0,
            highlightthickness=0, padx=0, pady=0, cursor="arrow",
            font=(current_font_family(), 10), spacing1=1, spacing3=1,
            yscrollcommand=content_scrollbar.set,
        )
        self.content_label = self.content_text
        content_scrollbar.configure(command=self.content_text.yview)
        content_scrollbar.pack(side="right", fill="y")
        self.content_text.pack(side="left", fill="both", expand=True)
        self.content_text.tag_configure("body", foreground=TEXT, font=(current_font_family(), 10))
        self.content_text.configure(state="disabled")
        self.content_text.bind("<Configure>", self.schedule_content_render, add="+")

        footer = tk.Frame(outer, bg=PANEL, padx=12, pady=10)
        footer.pack(fill="x", padx=12, pady=(0, 12))
        close_button = tk.Button(
            footer, text=text["close"], command=self.close,
            bg="#3b3022", fg="#f3d68f", activebackground=HEADER, activeforeground="#fff4d2",
            relief="flat", bd=0, padx=18, pady=6, font=(current_font_family(), 9, "bold"), cursor="hand2",
        )
        close_button.pack(side="right")
        self.mark_all_button = tk.Button(
            footer, text=text["mark_all_read"], command=self.mark_all_read,
            bg="#6b5537", fg="#fff1c9", activebackground="#806846", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, font=(current_font_family(), 9, "bold"), cursor="hand2",
        )
        self.mark_all_button.pack(side="right", padx=(0, 8))

        def bounds():
            owner = find_godius_window()
            return client_screen_rect(owner) if owner else (0, 0, window.winfo_screenwidth(), window.winfo_screenheight())

        bind_modal_drag(window, (header, header_label), bounds, "tutorial_window")
        bind_modal_escape(window, self.close)
        place_modal(window, minimum_width=840, minimum_height=520, position_key="tutorial_window")
        self.refresh_list()

    def close(self):
        if self.window and self.window.winfo_exists():
            self.window.withdraw()

    def schedule_content_render(self, _event=None):
        if self.content_render_job or not self.window or not self.window.winfo_exists():
            return
        self.content_render_job = self.window.after(80, self.render_selected_content)

    def render_selected_content(self):
        self.content_render_job = None
        if not self.content_text or not TUTORIALS:
            return
        tutorial = TUTORIALS[max(0, min(self.selected_index, len(TUTORIALS) - 1))]
        language = self.language()
        text_widget = self.content_text
        text_widget.configure(state="normal")
        text_widget.delete("1.0", "end")
        self.content_images.clear()
        blocks = tutorial.get("blocks")
        if not blocks:
            text_widget.insert("end", tutorial["contents"][language], "body")
        else:
            available_width = max(160, text_widget.winfo_width() - 8)
            for index, block in enumerate(blocks):
                image_path = block.get("image")
                if image_path:
                    path = BUNDLE_DIR / "assets" / image_path
                    try:
                        with Image.open(path) as source:
                            rendered = source.convert("RGBA")
                        max_width = min(available_width, int(block.get("max_width", available_width)))
                        max_height = int(block.get("max_height", rendered.height))
                        scale = min(1.0, max_width / rendered.width, max_height / rendered.height)
                        if scale < 1.0:
                            rendered = rendered.resize(
                                (max(1, round(rendered.width * scale)), max(1, round(rendered.height * scale))),
                                Image.Resampling.LANCZOS,
                            )
                        photo = ImageTk.PhotoImage(rendered)
                        self.content_images.append(photo)
                        text_widget.image_create("end", image=photo)
                    except (OSError, ValueError, tk.TclError):
                        pass
                elif "text" in block:
                    text_widget.insert("end", block["text"][language], "body")
                if index < len(blocks) - 1:
                    text_widget.insert("end", "\n\n", "body")
        text_widget.configure(state="disabled")
        text_widget.yview_moveto(0.0)

    def refresh_list(self):
        if not self.listbox:
            return
        language = self.language()
        self.listbox.delete(0, "end")
        for tutorial in TUTORIALS:
            marker = "" if self.is_read(tutorial) else "⚠ "
            self.listbox.insert("end", f"{marker}{tutorial['titles'][language]}")
        if self.mark_all_button:
            self.mark_all_button.configure(state="normal" if self.has_unread() else "disabled")

    def on_list_selected(self, _event=None):
        selection = self.listbox.curselection() if self.listbox else ()
        if selection:
            index = selection[0]
            if index == self.selected_index and self.is_read(TUTORIALS[index]):
                return
            self.select_tutorial(index)

    def select_tutorial(self, index):
        if not TUTORIALS:
            return
        index = max(0, min(int(index), len(TUTORIALS) - 1))
        tutorial = TUTORIALS[index]
        self.selected_index = index
        if not self.is_read(tutorial):
            self.read_flags()[tutorial["id"]] = True
            self.save_config()
        self.refresh_list()
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(index)
        self.listbox.activate(index)
        language = self.language()
        self.title_label.configure(text=tutorial["titles"][language])
        self.render_selected_content()

    def mark_all_read(self):
        flags = self.read_flags()
        for tutorial in TUTORIALS:
            flags[tutorial["id"]] = True
        self.save_config()
        self.refresh_list()
