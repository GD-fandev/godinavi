import window_policy as wp
from godinavi.ui_fonts import current_font_family
from modal_window import bind_modal_drag
import tkinter as tk
import ctypes
import re
import threading
import time
import unicodedata
import uuid
from collections.abc import Callable
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from map_engine import BUNDLE_DIR, show_interactive_above_owner
from godinavi.window_attachment import (
    attach_above, focus_native_window, make_activatable_toolwindow, make_noactivate_toolwindow,
)
from godinavi.round_slider import RoundSlider


BG = "#2a2118"
FIELD = "#3b3022"
HEADER = "#5a4932"
GOLD = "#d8b15a"
TEXT = "#f1e5c7"
SAFETY_NOTICE_MARKER = "[[PARTY_SAFETY_NOTICE]]"
SAFETY_NOTICE_COLOR = "#e1b85a"
LOG_MARKER_PREFIX = "[[PARTY_LOG:"
CHAT_MARKER_PREFIX = "[[PARTY_CHAT:"
CHAT_CONSENT_VERSION = 1
LOG_COLORS = {
    "chat": "#d7c59d",
    "positive": "#72e6a4",
    "departure": "#d9a35f",
    "profile": "#72c7e6",
    "leadership": "#f0c96a",
    "moderation": "#e89252",
    "danger": "#ef7770",
    "notice": SAFETY_NOTICE_COLOR,
}
LOG_STYLE_BY_KEY = {
    "log_room_created": "leadership",
    "log_joined": "positive",
    "log_reconnected": "positive",
    "log_left": "departure",
    "log_disconnected": "departure",
    "log_profile_updated": "profile",
    "log_transferred": "leadership",
    "log_removed": "moderation",
    "log_banned": "danger",
}
RESOURCE_DIR = BUNDLE_DIR
PARTY_MEMBER_COLORS = (
    "#A8E05F", "#55D66B", "#43D9A3", "#39D5D8",
    "#65C7F7", "#5687F5", "#9A7BF5", "#D86BEF",
    "#F178B6", "#F06565", "#F49A45", "#D6DEE8",
)
PARTY_SELF_COLOR = "#FFE14A"
PARTY_COLOR_NAMES = {'ZH': ('萊姆綠', '綠色', '薄荷綠', '青綠色', '天藍色', '藍色', '紫色', '洋紅色', '粉紅色', '紅色', '橘色', '銀色'),
    "KR": ("연두", "초록", "민트", "청록", "하늘", "파랑", "보라", "자주", "분홍", "빨강", "주황", "은백색"),
    "JP": ("黄緑", "緑", "ミント", "ターコイズ", "水色", "青", "紫", "マゼンタ", "ピンク", "赤", "オレンジ", "シルバー"),
    "EN": ("Lime", "Green", "Mint", "Turquoise", "Sky Blue", "Blue", "Violet", "Magenta", "Pink", "Red", "Orange", "Silver"),
}

JOBS = ("전사", "검투사", "성직자", "마법사", "도둑")
SUB_JOBS = ("바드", "연금술사", "재봉사", "대장장이")
NON_BUFF_SHARING_JOBS = frozenset(("성직자", "마법사"))
JOB_LABELS = {'ZH': {'전사': '戰士', '검투사': '劍鬥士', '성직자': '神職者', '마법사': '魔法師', '도둑': '盜賊'},
    "KR": dict(zip(JOBS, JOBS)),
    "JP": {"전사": "戦士", "검투사": "剣闘士", "성직자": "聖職者", "마법사": "魔法使い", "도둑": "盗賊"},
    "EN": {"전사": "Warrior", "검투사": "Gladiator", "성직자": "Cleric", "마법사": "Mage", "도둑": "Thief"},
}
SUB_JOB_LABELS = {'ZH': {'바드': '吟遊詩人', '연금술사': '鍊金術師', '재봉사': '裁縫師', '대장장이': '鐵匠'},
    "KR": dict(zip(SUB_JOBS, SUB_JOBS)),
    "JP": {"바드": "バード", "연금술사": "錬金術師", "재봉사": "裁縫師", "대장장이": "鍛冶師"},
    "EN": {"바드": "Bard", "연금술사": "Alchemist", "재봉사": "Tailor", "대장장이": "Blacksmith"},
}
JOB_SHORT_LABELS = {'ZH': {'전사': '戰', '검투사': '劍', '성직자': '神', '마법사': '魔', '도둑': '盜'},
    "KR": {"전사": "전", "검투사": "검", "성직자": "성", "마법사": "마", "도둑": "도"},
    "JP": {"전사": "戦", "검투사": "剣", "성직자": "聖", "마법사": "魔", "도둑": "盗"},
    "EN": {"전사": "W", "검투사": "G", "성직자": "C", "마법사": "M", "도둑": "T"},
}
SUB_JOB_SHORT_LABELS = {'ZH': {'바드': '吟', '연금술사': '鍊', '재봉사': '裁', '대장장이': '鐵'},
    "KR": {"바드": "바", "연금술사": "연", "재봉사": "재", "대장장이": "대"},
    "JP": {"바드": "鳥", "연금술사": "錬", "재봉사": "裁", "대장장이": "鍛"},
    "EN": {"바드": "B", "연금술사": "A", "재봉사": "T", "대장장이": "BS"},
}

PARTY_TEXTS = {'ZH': {'party': '隊伍房間',
     'create': '建立隊伍房間',
     'join': '加入隊伍房間',
     'leave': '離開隊伍房間',
     'settings': '隊伍房間總覽',
     'player_id': 'ID',
     'player_hint': '用來辨識你的簡短名稱',
     'job': '主職業',
     'sub_job': '副職業',
     'room_id': '隊伍房間 ID',
     'room_hint': '隊長分享的 ID',
     'join_button': '加入',
     'close': '關閉',
     'invalid_room': '請確認隊伍房間 ID。',
     'invalid_player': '請輸入 ID。',
     'copy': '複製',
     'created': '已建立隊伍房間。',
     'joined': '已加入隊伍房間 {room_id}。',
     'left': '已離開隊伍房間。',
     'copied': '已複製隊伍房間 ID。',
     'reconnecting': '正在重新連線至隊伍伺服器…',
     'room_closed': '隊伍房間已關閉。',
     'connected_room': '已連線至隊伍房間 {room_id}。',
     'admin_room_closed': '因網路錯誤，房間已關閉。\n若問題持續發生，請私訊\nDiscord ID epica_nox。',
     'waiting': '正在等待連線資訊…',
     'leader': '隊長',
     'member': '隊員',
     'member_count': '成員：{count}／8{full}',
     'member_full': '（已滿）',
     'online': '● 線上',
     'offline': '○ 已斷線',
     'no_location': '無位置資訊',
     'already_joined': '請先離開目前房間，再建立新房間。',
     'input_error': '請確認輸入的資料。',
     'retry_later': '請稍後再試。',
     'rooms_full': '目前所有隊伍房間均已使用中。',
     'server_unreachable': '無法連線至隊伍伺服器。',
     'request_failed': '隊伍伺服器請求失敗。',
     'restoring': '正在以隊長身分重新加入先前的房間…',
     'expired': '先前的隊伍房間已到期。',
     'restoring_member': '正在重新加入先前的隊伍房間…',
     'removed': '你已被移出隊伍房間。',
     'banned': '你已被禁止加入隊伍房間。',
     'remove': '移除',
     'ban': '封鎖',
     'track_position': '追蹤位置',
     'track_buff': '追蹤增益效果',
     'enabled': '開啟',
     'disabled': '關閉',
     'confirm_remove': '要將 {name} 移出此隊伍房間嗎？',
     'confirm_ban': '要禁止 {name} 加入此房間及你日後建立的所有房間嗎？',
     'transfer': '移交隊長',
     'confirm_transfer': '要將隊長移交給 {name} 嗎？',
     'leader_leave_warning': '離開隊伍後，隊長將自動移交給清單中緊接在隊長下方的隊員。',
     'portal_copy': '複製傳送指令',
     'portal_copied': '已複製傳送指令。',
     'portal_unavailable': '此隊員沒有位置資訊。',
     'scroll_hint': '使用滑鼠滾輪捲動',
     'expires_in': '距到期：{hours:02d} 時 {minutes:02d} 分',
     'log': '記錄',
     'session_log': '本次房間記錄',
     'no_log': '尚無事件記錄。',
     'log_room_created': '已建立房間：{room_id}',
     'log_joined': '加入：{name}',
     'log_left': '離開：{name}',
     'log_removed': '由隊長移除：{name}',
     'log_banned': '由隊長封鎖：{name}',
     'log_transferred': '隊長已移交：{name}',
     'chat_safety_notice': '[提醒] 請勿在此聊天中分享重要的個人或帳號資訊。因分享敏感資訊而造成的損害，開發者恕不負責。',
     'buff_control': '增益狀態',
     'leave_short': '離開',
     'party_buff_adjusting': '拖曳標題列移動 · 右下角控制點調整大小 · 滾輪調整透明度',
     'party_buff_saved': '已儲存隊伍增益視窗的位置與大小',
     'party_buff_opacity': '::  透明度（滑鼠滾輪）',
     'disband': '解散',
     'confirm': '確認',
     'cancel': '取消',
     'warning': '警告',
     'confirm_disband': '要解散此房間嗎？\n本次連線將立即結束，所有參與者都會斷線。',
     'experimental_title': '通知',
     'experimental_notice': 'GodiNavi 隊伍房間目前為實驗性功能，\n'
                            '可能無法隨時正常運作，使用時請留意。\n'
                            '\n'
                            '若有錯誤回報或建議，歡迎私訊\n'
                            'Discord ID「epica_nox」。\n'
                            '\n'
                            '隊伍房間目前使用由開發者管理的獨立伺服器。\n'
                            '若伺服器環境發生問題，隊員間的資訊交換\n'
                            '可能延遲或中斷連線。\n'
                            '\n'
                            '服務也可能因營運狀況而停止，敬請見諒。',
     'experimental_hide': '不再顯示',
     'outdated_title': '警告',
     'outdated_notice': '你的 GodiNavi 似乎不是最新版本。\n隊員使用舊版本時，隊伍房間可能無法正常運作。\n建議先從齒輪圖示更新後再使用。',
     'outdated_hide': '此次更新不再顯示',
     'personal_buff_timer': '個人增益計時器',
     'fire_crystal': '火之結晶',
     'ice_crystal': '冰之結晶',
     'count_seconds': '偵測後的倒數秒數',
     'timer_display': '顯示計時器',
     'timer_caution': '因辨識方式的限制，計時可能有誤差，僅供參考。',
     'invalid_seconds': '請輸入 1 至 3600 秒。',
     'party_privacy_notice': '使用 GodiNavi 隊伍房間時，以下加密資訊\n'
                             '會透過外部伺服器分享給同房間的隊員。\n'
                             '- 建立或加入房間時輸入的角色名稱\n'
                             '- 主職業與副職業\n'
                             '- 角色的即時位置\n'
                             '- 角色的火／冰增益狀態\n'
                             '離開房間或連線結束時，\n'
                             '伺服器會立即刪除這些資訊。\n'
                             '同意上述內容後再使用本功能。',
     'clear': '清除'},
    "KR": {
        "party": "파티룸", "create": "파티룸 생성", "join": "파티룸 입실", "leave": "파티룸 퇴실",
        "settings": "파티룸 확인", "player_id": "ID", "player_hint": "인원을 식별할 이름 (약 5글자)",
        "job": "직업", "sub_job": "부직업", "room_id": "파티룸 ID", "room_hint": "파티장이 공유한 ID",
        "join_button": "참가", "close": "닫기", "invalid_room": "파티룸 ID를 확인해 주세요.",
        "invalid_player": "ID를 입력해 주세요.", "copy": "복사", "created": "파티룸을 생성했습니다.",
        "joined": "파티룸 {room_id}에 입실했습니다.", "left": "파티룸에서 퇴실했습니다.",
        "copied": "파티룸 ID를 복사했습니다.", "reconnecting": "파티 서버에 재연결 중입니다…",
        "room_closed": "파티룸이 종료되었습니다.", "connected_room": "파티룸 {room_id} 연결 완료",
        "admin_room_closed": "네트워크 에러로 인해 방이 폐쇄되었습니다.\n에러가 지속될 경우\n디스코드ID epica_nox 로 DM 부탁드립니다.",
        "waiting": "접속 정보를 기다리는 중…", "leader": "파티장", "member": "파티원", "member_count": "파티원 {count} / 8명{full}", "member_full": " (만실)",
        "online": "● 접속", "offline": "○ 연결 끊김", "no_location": "위치 정보 없음",
        "already_joined": "현재 파티룸에서 퇴실한 뒤 새 방을 생성할 수 있습니다.",
        "input_error": "입력값을 확인해 주세요.", "retry_later": "잠시 후 다시 시도해 주세요.",
        "rooms_full": "현재 생성 가능한 파티룸이 모두 사용 중입니다.",
        "server_unreachable": "파티 서버에 연결할 수 없습니다.", "request_failed": "파티 서버 요청에 실패했습니다.",
        "restoring": "직전 파티룸에 파티장으로 다시 연결합니다…", "expired": "직전 파티룸의 이용시간이 만료되었습니다.",
        "restoring_member": "직전 파티룸에 다시 연결합니다…", "removed": "파티룸에서 퇴실 처리되었습니다.",
        "banned": "파티룸에서 추방되었습니다.", "remove": "퇴실", "ban": "추방",
        "track_position": "위치 추적", "track_buff": "버프 추적", "enabled": "활성화", "disabled": "비활성화",
        "confirm_remove": "{name} 님을 현재 파티룸에서 퇴실시키겠습니까?", "confirm_ban": "{name} 님을 추방하고 이후 생성하는 방에서도 차단하겠습니까?",
        "transfer": "파티장 위임", "confirm_transfer": "{name} 님에게 파티장을 위임하시겠습니까?",
        "leader_leave_warning": "파티에서 퇴실할 경우 자동으로 파티장 목록 바로 아래의 파티원에게 파티장이 위임 됩니다.",
        "portal_copy": "포탈 명령어 복사", "portal_copied": "포탈 명령어를 복사했습니다.", "portal_unavailable": "상대방의 위치 정보가 없습니다.",
        "scroll_hint": "마우스 휠로 스크롤",
        "expires_in": "만료시간 : {hours:02d}시간 {minutes:02d}분",
        "log": "로그", "session_log": "세션 로그", "no_log": "기록이 없습니다.",
        "log_room_created": "방 생성: {room_id}", "log_joined": "입실: {name}", "log_left": "퇴실: {name}",
        "log_removed": "파티장 퇴실 처리: {name}", "log_banned": "파티장 강퇴 처리: {name}",
        "log_transferred": "파티장 위임: {name}",
        "chat_safety_notice": "[안내] 본 채팅에 중요한 개인정보 및 계정정보를 절대로 공유하지 말아주세요. 민감한 정보를 공유하여 발생한 피해에 대해서는 제작자가 책임을 질 수 없습니다.",
        "buff_control": "버프창 제어", "leave_short": "퇴실",
        "party_buff_adjusting": "헤더 드래그로 이동 · 우하단 핸들로 크기 조절 · 휠로 투명도 조절",
        "party_buff_saved": "버프 확인창 위치·크기 저장 완료",
        "party_buff_opacity": "::  투명도 (휠 상하)",
        "disband": "해산", "confirm": "확인", "cancel": "취소", "warning": "경고",
        "confirm_disband": "정말 해산하시겠습니까?\n즉시 세션이 종료되며 모든 참가자들의 연결이 종료됩니다.",
        "experimental_title": "안내",
        "experimental_notice": "가디내비의 파티룸은 실험적 기능입니다.\n아직 정상적으로 동작하지 않을 수 있으니\n이용에 유의해 주세요.\n\n버그 제보나 개선 의견은 Discord ID epica_nox로\n편하게 연락해 주시면 감사하겠습니다.\n\n현재 파티룸은 개발자가 직접 운영하는 별도 서버의\n리소스를 사용하고 있습니다.\n서버 운영 환경에 문제가 발생하면 파티 멤버 간\n정보 교환이 느려지거나 연결이 중단될 수 있습니다.\n\n또한 운영상의 사정에 따라 서비스 제공이\n종료될 수 있는 점을 미리 양해 부탁드립니다.",
        "experimental_hide": "다음에 다시 보지 않기",
        "outdated_title": "주의",
        "outdated_notice": "가디내비가 최신 버전이 아닌 것 같습니다.\n파티룸 기능은 파티원끼리의 버전이 최신이 아닐 경우\n정상적으로 동작하지 않을 가능성이 높습니다.\n가능하면 톱니바퀴 아이콘을 통해 업데이트 진행 후 이용해 주세요.",
        "outdated_hide": "이번에 다시 보지 않기",
        "personal_buff_timer": "개인 버프 타이머", "fire_crystal": "불의 결정", "ice_crystal": "얼음의 결정",
        "count_seconds": "인식 시 카운트할 초", "timer_display": "타이머 표시",
        "timer_caution": "동작원리문제로 카운트가 부정확하므로 참고용도로만 써주세요",
        "invalid_seconds": "카운트 초수는 1~3600 사이의 숫자로 입력해 주세요.",
        "party_privacy_notice": "가디내비의 파티룸 기능을 이용하실 경우\n아래의 정보가 암호화된 상태로 외부서버를 경유하여\n같은 방의 파티원들에게 공유됩니다.\n- 입실 또는 개설시 입력한 캐릭터명\n- 직업과 부직업\n- 내 캐릭터의 실시간 위치정보\n- 내 캐릭터의 불/얼음 버프상태 정보\n파티룸을 나가거나 세션을 종료하면\n정보는 즉시 서버에서 파기됩니다.\n위 내용에 동의하시는 경우에만 이용 부탁드립니다.",
        "clear": "비우기",
    },
    "JP": {
        "party": "パーティールーム", "create": "パーティールーム作成", "join": "パーティールーム入室", "leave": "パーティールーム退出",
        "settings": "パーティールーム確認", "player_id": "ID", "player_hint": "メンバーを識別する名前（5文字程度）",
        "job": "職業", "sub_job": "副職業", "room_id": "ルームID", "room_hint": "リーダーから共有されたID",
        "join_button": "参加", "close": "閉じる", "invalid_room": "パーティールームIDが正しいか\nもう一度ご確認ください。",
        "invalid_player": "IDを入力してください。", "copy": "コピー", "created": "パーティールームを作成しました。",
        "joined": "パーティールーム {room_id} に参加しました。", "left": "パーティールームから退出しました。",
        "copied": "パーティールームIDをコピーしました。", "reconnecting": "パーティーサーバーに再接続中…",
        "room_closed": "パーティールームが終了しました。", "connected_room": "パーティールーム {room_id} に接続しました。",
        "admin_room_closed": "ネットワークエラーによりルームが閉鎖されました。\nエラーが続く場合は、Discord ID「epica_nox」まで\nDMでご連絡ください。",
        "waiting": "接続情報を待っています…", "leader": "リーダー", "member": "メンバー", "member_count": "PTメンバー {count} / 8人{full}", "member_full": "（満員）",
        "online": "● 接続中", "offline": "○ 切断", "no_location": "位置情報なし",
        "already_joined": "現在のパーティールームから退出してから新しいルームを作成できます。",
        "input_error": "入力内容を確認してください。", "retry_later": "しばらくしてからもう一度お試しください。",
        "rooms_full": "現在作成可能なパーティールームはすべて使用中です。",
        "server_unreachable": "パーティーサーバーに接続できません。", "request_failed": "パーティーサーバーへのリクエストに失敗しました。",
        "restoring": "前回のパーティールームにリーダーとして再接続します…", "expired": "前回のパーティールームは有効期限が切れました。",
        "restoring_member": "前回のパーティールームに再接続します…", "removed": "パーティールームから退出させられました。",
        "banned": "パーティールームから追放されました。", "remove": "退出", "ban": "追放",
        "track_position": "位置追跡", "track_buff": "バフ追跡", "enabled": "有効", "disabled": "無効",
        "confirm_remove": "{name} を現在のパーティールームから退出させますか？", "confirm_ban": "{name} を追放し、今後作成するルームでもブロックしますか？",
        "transfer": "リーダー委任", "confirm_transfer": "{name} にリーダーを委任しますか？",
        "leader_leave_warning": "パーティーから退出すると、リーダー一覧のすぐ下にいるメンバーへ自動的にリーダーが委任されます。",
        "portal_copy": "ポータルコマンドをコピー", "portal_copied": "ポータルコマンドをコピーしました。", "portal_unavailable": "相手の位置情報がありません。",
        "scroll_hint": "マウスホイールでスクロール",
        "expires_in": "部屋の有効期限 : {hours:02d}時間 {minutes:02d}分",
        "log": "ログ", "session_log": "セッションログ", "no_log": "記録はありません。",
        "log_room_created": "部屋を作成: {room_id}", "log_joined": "入室: {name}", "log_left": "退出: {name}",
        "log_removed": "リーダーによる退出処理: {name}", "log_banned": "リーダーによる追放処理: {name}",
        "log_transferred": "リーダー委任: {name}",
        "chat_safety_notice": "【ご注意】このチャットでは、重要な個人情報やアカウント情報を絶対に共有しないでください。機密情報の共有によって生じた損害について、製作者は責任を負いかねます。",
        "buff_control": "バフ画面制御", "leave_short": "退出",
        "party_buff_adjusting": "ヘッダーで移動・右下ハンドルでサイズ調整・ホイールで透明度調整",
        "party_buff_saved": "バフ確認画面の位置とサイズを保存しました",
        "party_buff_opacity": "::  透明度（ホイール上下）",
        "disband": "解散", "confirm": "確認", "cancel": "キャンセル", "warning": "警告",
        "confirm_disband": "本当に解散しますか？\nセッションは直ちに終了し、すべての参加者の接続が切断されます。",
        "experimental_title": "ご案内",
        "experimental_notice": "ガディナビのパーティールームは実験的な機能です。\n現時点では正常に動作しない場合がありますので\nご注意ください。\n\n不具合や改善点はDiscord ID「epica_nox」の\nDMまでお気軽にご連絡ください。\n\n現在、パーティールームは開発者が運営する別サーバーの\nリソースを利用しているため、サーバーの運営環境に\n問題が生じた場合、PTメンバー間の情報交換に遅延が\n生じたり、接続が切断されたりする可能性があります。\n\nなお、運営上の都合により、サービスの提供を終了する\n可能性がありますので、あらかじめご了承ください。",
        "experimental_hide": "次回から表示しない",
        "outdated_title": "注意",
        "outdated_notice": "ガディナビが最新バージョンではないようです。\n\nPTメンバーとバージョンが異なる場合\nパーティールーム機能が正常に動作しない可能性が\nあります。可能であればツールバーの歯車アイコンから\nバージョンを更新してからご利用ください。",
        "outdated_hide": "今回は表示しない",
        "personal_buff_timer": "個人バフタイマー", "fire_crystal": "炎の結晶", "ice_crystal": "氷の結晶",
        "count_seconds": "認識時のカウント秒数", "timer_display": "タイマー表示",
        "timer_caution": "動作原理上カウントは正確ではないため、参考用としてご利用ください。",
        "invalid_seconds": "カウント秒数は1～3600の数値で入力してください。",
        "party_privacy_notice": "ガディナビのパーティールーム機能を利用すると、\n下記の情報が暗号化され、外部サーバーを経由し\n同じ部屋のPTメンバーと共有されます。\n- 入室時に記入したキャラ名\n- 職業・副職業\n- キャラの位置情報(リアルタイム)\n- キャラの氷・炎バフ状態\n部屋を退出するか、セッションを終了すると\n情報は直ちにサーバーから破棄されます。\n上記に同意いただける場合のみご利用ください。",
        "clear": "クリア",
    },
    "EN": {
        "party": "Party Room", "create": "Create party room", "join": "Join party room", "leave": "Leave party room",
        "settings": "Party room overview", "player_id": "ID", "player_hint": "A short name identifying you",
        "job": "Class", "sub_job": "Sub-class", "room_id": "Party room ID", "room_hint": "ID shared by the leader",
        "join_button": "Join", "close": "Close", "invalid_room": "Please check the party room ID.",
        "invalid_player": "Please enter an ID.", "copy": "Copy", "created": "Party room created.",
        "joined": "Joined party room {room_id}.", "left": "Left the party room.",
        "copied": "Party room ID copied.", "reconnecting": "Reconnecting to the party server…",
        "room_closed": "The party room has closed.", "connected_room": "Connected to party room {room_id}.",
        "admin_room_closed": "The room was closed due to a network error.\nIf the error persists, please send a DM to\nDiscord ID epica_nox.",
        "waiting": "Waiting for connection information…", "leader": "Leader", "member": "Member", "member_count": "Members: {count} / 8{full}", "member_full": " (Full)",
        "online": "● Online", "offline": "○ Disconnected", "no_location": "Location unavailable",
        "already_joined": "Leave the current party room before creating a new one.",
        "input_error": "Please check the entered information.", "retry_later": "Please try again shortly.",
        "rooms_full": "All available party rooms are currently in use.",
        "server_unreachable": "Unable to connect to the party server.", "request_failed": "Party server request failed.",
        "restoring": "Reconnecting to the previous party room as leader…", "expired": "The previous party room has expired.",
        "restoring_member": "Reconnecting to the previous party room…", "removed": "You were removed from the party room.",
        "banned": "You were banned from the party room.", "remove": "Remove", "ban": "Ban",
        "track_position": "Track position", "track_buff": "Track buffs", "enabled": "On", "disabled": "Off",
        "confirm_remove": "Remove {name} from this party room?", "confirm_ban": "Ban {name} from this and all future rooms you create?",
        "transfer": "Transfer leader", "confirm_transfer": "Transfer party leadership to {name}?",
        "leader_leave_warning": "If you leave the party, leadership will automatically transfer to the member directly below the leader in the list.",
        "portal_copy": "Copy portal command", "portal_copied": "Portal command copied.", "portal_unavailable": "This member has no location information.",
        "scroll_hint": "Scroll with mouse wheel",
        "expires_in": "Expires in: {hours:02d}h {minutes:02d}m",
        "log": "Log", "session_log": "Session log", "no_log": "No events recorded.",
        "log_room_created": "Room created: {room_id}", "log_joined": "Joined: {name}", "log_left": "Left: {name}",
        "log_removed": "Removed by leader: {name}", "log_banned": "Banned by leader: {name}",
        "log_transferred": "Leadership transferred: {name}",
        "chat_safety_notice": "[Notice] Never share important personal or account information in this chat. The developer cannot accept responsibility for harm resulting from sharing sensitive information.",
        "buff_control": "Buff Check", "leave_short": "Leave",
        "party_buff_adjusting": "Drag the header to move · Bottom-right handle resizes · Wheel adjusts opacity",
        "party_buff_saved": "Party buff window position and size saved",
        "party_buff_opacity": "::  Opacity (mouse wheel)",
        "disband": "Disband", "confirm": "Confirm", "cancel": "Cancel", "warning": "Warning",
        "confirm_disband": "Disband this room?\nThe session will end immediately and all participants will be disconnected.",
        "experimental_title": "Notice",
        "experimental_notice": "GodiNavi Party Rooms are an experimental feature.\nThey may not always work correctly at this time, so\nplease keep this in mind when using them.\n\nFor bug reports or suggestions, please feel free to contact\nDiscord ID “epica_nox” by DM.\n\nParty Rooms currently use resources on a separate server\noperated by the developer. If problems occur in the server\nenvironment, information exchange between party members may\nbe delayed or connections may be interrupted.\n\nPlease also understand that the service may be discontinued\ndue to operational circumstances.",
        "experimental_hide": "Don't show this again",
        "outdated_title": "Warning",
        "outdated_notice": "GodiNavi does not appear to be up to date.\nParty Rooms may not work correctly when party members use older versions.\nIf possible, please update from the gear icon before using this feature.",
        "outdated_hide": "Don't show again for this update",
        "personal_buff_timer": "Personal buff timer", "fire_crystal": "Fire Crystal", "ice_crystal": "Ice Crystal",
        "count_seconds": "Seconds to count when detected", "timer_display": "Show timer",
        "timer_caution": "Timing is approximate due to how detection works. Use it for reference only.",
        "invalid_seconds": "Enter a number from 1 to 3600 seconds.",
        "party_privacy_notice": "When using the GodiNavi Party Room feature, the following encrypted information\nis shared with members in the same room through an external server.\n- Character name entered when joining or creating a room\n- Class and sub-class\n- Your character's real-time location\n- Your character's Fire/Ice buff status\nWhen you leave the room or the session ends,\nthe information is immediately deleted from the server.\nPlease use this feature only if you agree to the above.",
        "clear": "Clear",
    },
}

PARTY_TEXTS["ZH"].update({
    "profile_manage": "管理角色資料", "profile_apply": "套用", "profile_add": "新增",
    "profile_delete": "刪除", "profile_edit": "編輯", "profile_save": "儲存",
    "profile_required": "請先建立角色資料", "profile_first": "建立第一份角色資料",
    "ban_manage": "管理封鎖名單", "ban_date": "封鎖時間", "ban_memo": "備註",
    "ban_empty": "目前沒有已封鎖的使用者。", "log_chat": "聊天",
    "chat_placeholder": "輸入訊息…", "send": "傳送", "chat_overlay_adjust": "調整浮動視窗",
    "chat_sound": "音效", "chat_time": "顯示時間", "chat_overlay": "浮動視窗",
    "log_profile_updated": "{old} 已將角色資料變更為 {new}",
    "log_disconnected": "{name} 已中斷連線", "log_reconnected": "{name} 已重新連線",
    "chat_consent_title": "聊天功能使用須知", "chat_consent_accept": "同意並使用聊天",
    "chat_consent_decline": "不同意", "chat_report": "檢舉", "chat_report_title": "檢舉對話",
    "chat_report_reason": "檢舉原因（選填）", "chat_report_send": "傳送檢舉資料",
    "chat_report_done_title": "已收到檢舉", "display_color": "變更顯示顏色",
    "automatic": "自動", "map_member_names": "顯示名稱（小地圖）",
    "chat_report_done": "已成功收到檢舉資料。\n\n案件編號：{id}",
    "chat_consent_notice": "GodiNavi 聊天是協助隊伍房間成員溝通的選用功能。\n\n請勿用於非法交易、詐騙、買賣個人資料或帳號等違法用途。對於使用者因聊天而產生的交易或糾紛，開發者不承擔責任，也不提供調解。\n\n一般聊天紀錄不會儲存在伺服器上，開發者也無法查看日常對話。但使用檢舉功能時，包含被檢舉訊息在內的最近最多 20 則訊息會傳送至伺服器，並可能依偵查機關的合法要求提供作為相關資料。\n\n請僅在同意上述內容的情況下使用聊天功能。即使不同意，仍可接收成員加入、離開及連線狀態等系統通知。",
    "chat_report_notice": "要檢舉這段對話嗎？\n\n檢舉後，包含所選訊息在內的最近最多 20 則訊息會傳送至伺服器。\n\n此功能用於提交資料，以便回應偵查機關的合法要求，並非由開發者調解使用者間的糾紛。若確認有違法行為或嚴重濫用服務，可能會強制關閉房間或限制使用。\n\n請勿因一般私人爭執而檢舉。若懷疑有違法行為，請提交資料後自行向相關機關報案。",
    "party_privacy_notice": "使用隊伍房間功能時，角色名稱、職業、副職業、\n即時位置及火／冰增益狀態會加密後與成員分享。\n中斷連線時，位置及增益資料會立即刪除。為方便重新連線，\n角色資料及成員資格會保留至離開房間、房間解散，\n或全體成員離線滿 240 小時為止。請僅在同意上述內容時使用。",
})

PARTY_TEXTS["KR"].update({
    "profile_manage": "프로필 관리", "profile_apply": "적용", "profile_add": "추가",
    "profile_delete": "삭제", "profile_edit": "수정", "profile_save": "저장", "profile_required": "프로필을 먼저 만들어 주세요",
    "profile_first": "첫 프로필 만들기", "ban_manage": "추방 관리", "ban_date": "추방일시",
    "ban_memo": "메모", "ban_empty": "추방된 사용자가 없습니다.",
    "log_chat": "채팅", "chat_placeholder": "메시지 입력…", "send": "전송", "chat_overlay_adjust": "오버레이 조정", "chat_sound": "효과음", "chat_time": "시간표시", "chat_overlay": "오버레이",
    "log_profile_updated": "{old} → {new} 프로필 변경",
    "log_disconnected": "{name} 연결 끊김",
    "log_reconnected": "{name} 재접속",
    "chat_consent_title": "채팅 기능 이용 안내", "chat_consent_accept": "동의하고 채팅 이용",
    "chat_consent_decline": "거절", "chat_report": "신고하기", "chat_report_title": "대화 신고",
    "chat_report_reason": "신고 사유 (선택)", "chat_report_send": "신고 자료 전송",
    "chat_report_done_title": "신고 접수 완료",
    "display_color": "표시 색상 변경", "automatic": "자동", "map_member_names": "이름표시(미니맵)",
    "chat_report_done": "신고 자료가 정상적으로 접수되었습니다.\n\n접수번호: {id}",
    "chat_consent_notice": "가디내비의 채팅은 파티룸 이용자 간의 원활한 소통을 돕기 위한 보조 기능입니다.\n\n불법 거래, 사기, 개인정보나 계정의 거래 등 법령에 위반되는 목적으로 사용하지 말아주세요. 채팅 이용으로 발생한 이용자 간의 거래나 분쟁에 대해 제작자는 책임을 지거나 중재하지 않습니다.\n\n일반 채팅 기록은 서버에 저장되지 않으며, 제작자에게도 평상시 대화를 열람하는 기능은 제공되지 않습니다. 다만 신고 기능을 이용하면 신고한 메시지를 포함한 직전 대화 최대 20건이 서버로 전송되며, 적법한 수사기관의 요청이 있을 경우 관련 자료로 제공될 수 있습니다.\n\n위 내용에 동의하시는 경우에만 채팅을 이용해 주세요. 동의하지 않으셔도 파티원의 입실·퇴실 및 연결 상태 등의 시스템 알림은 계속 받아보실 수 있으니 부담 없이 거절하셔도 됩니다.",
    "chat_report_notice": "이 대화를 신고하시겠습니까?\n\n신고하면 선택한 메시지를 포함하여 그 이전 대화가 최대 20건까지 서버로 전송됩니다.\n\n본 기능은 적법한 수사기관 요청에 대응하기 위한 자료 제출 기능이며, 제작자가 이용자 간 분쟁을 중재하는 기능이 아닙니다. 법령 위반 또는 중대한 서비스 악용이 확인되면 방 강제 폐쇄나 이용 제한 조치가 이루어질 수 있습니다.\n\n단순한 이용자 간 다툼에 대한 신고는 자제해 주세요. 불법행위가 의심되면 자료 제출 후 직접 수사기관에 신고해 주세요.",
})
PARTY_TEXTS["JP"].update({
    "profile_manage": "プロフィール管理", "profile_apply": "適用", "profile_add": "追加",
    "profile_delete": "削除", "profile_edit": "編集", "profile_save": "保存", "profile_required": "先にプロフィールを作成してください",
    "profile_first": "最初のプロフィールを作成", "ban_manage": "追放管理", "ban_date": "追放日時",
    "ban_memo": "メモ", "ban_empty": "追放したユーザーはいません。",
    "log_chat": "チャット", "chat_placeholder": "メッセージを入力…", "send": "送信", "chat_overlay_adjust": "オーバーレイ調整", "chat_sound": "効果音", "chat_time": "時刻表示", "chat_overlay": "オーバーレイ",
    "log_profile_updated": "{old}がプロフィールを{new}に変更",
    "log_disconnected": "{name}の接続が切断されました",
    "log_reconnected": "{name}が再接続しました",
    "chat_consent_title": "チャット機能の利用案内", "chat_consent_accept": "同意してチャットを利用",
    "chat_consent_decline": "拒否", "chat_report": "通報する", "chat_report_title": "会話を通報",
    "chat_report_reason": "通報理由（任意）", "chat_report_send": "通報データを送信",
    "chat_report_done_title": "通報受付完了",
    "display_color": "表示色を変更", "automatic": "自動", "map_member_names": "名前表示(マップ上)",
    "chat_report_done": "通報データが正常に受け付けられました。\n\n受付番号: {id}",
    "chat_consent_notice": "ガディナビのチャットは、パーティールーム利用者間の円滑なコミュニケーションを補助する機能です。\n\n違法取引、詐欺、個人情報やアカウントの売買など、法令に違反する目的では利用しないでください。チャットの利用によって生じた利用者間の取引や紛争について、製作者は責任を負わず、仲裁も行いません。\n\n通常のチャット履歴はサーバーに保存されず、製作者が普段の会話を閲覧する機能もありません。ただし、通報機能を利用すると、通報したメッセージを含む直前の会話が最大20件サーバーへ送信され、適法な捜査機関から要請があった場合に資料として提供されることがあります。\n\n上記に同意いただける場合のみチャットをご利用ください。同意しない場合でも、メンバーの入退室や接続状態などのシステム通知は引き続き表示されますので、無理に同意する必要はありません。",
    "chat_report_notice": "この会話を通報しますか？\n\n通報すると、選択したメッセージを含む直前の会話が最大20件サーバーへ送信されます。\n\n本機能は、適法な捜査機関からの要請に対応するための資料提出機能であり、製作者が利用者間の紛争を仲裁する機能ではありません。法令違反または重大なサービス悪用が確認された場合、ルームの強制閉鎖や利用制限を行うことがあります。\n\n単なる利用者間の口論についての通報はお控えください。違法行為が疑われる場合は、資料を送信した後、ご自身で捜査機関へ届け出てください。",
})
PARTY_TEXTS["EN"].update({
    "profile_manage": "Manage profiles", "profile_apply": "Apply", "profile_add": "Add",
    "profile_delete": "Delete", "profile_edit": "Edit", "profile_save": "Save", "profile_required": "Create a profile first",
    "profile_first": "Create your first profile", "ban_manage": "Manage bans", "ban_date": "Banned at",
    "ban_memo": "Memo", "ban_empty": "No banned users.",
    "log_chat": "Chat", "chat_placeholder": "Enter a message…", "send": "Send", "chat_overlay_adjust": "Adjust overlay", "chat_sound": "Sound", "chat_time": "Timestamps", "chat_overlay": "Overlay",
    "log_profile_updated": "{old} changed profile to {new}",
    "log_disconnected": "{name} disconnected",
    "log_reconnected": "{name} reconnected",
    "chat_consent_title": "Chat feature notice", "chat_consent_accept": "Agree and use chat",
    "chat_consent_decline": "Decline", "chat_report": "Report", "chat_report_title": "Report conversation",
    "chat_report_reason": "Reason (optional)", "chat_report_send": "Submit report data",
    "chat_report_done_title": "Report received",
    "display_color": "Change display color", "automatic": "Automatic", "map_member_names": "Name display (minimap)",
    "chat_report_done": "Your report data was received successfully.\n\nReport ID: {id}",
    "chat_consent_notice": "GodiNavi Chat is an optional feature intended to help Party Room members communicate.\n\nDo not use it for illegal transactions, fraud, trading personal information or accounts, or any unlawful purpose. The developer does not accept responsibility for or mediate transactions and disputes between users arising from chat use.\n\nOrdinary chat history is not stored on the server, and the developer has no feature for viewing ordinary conversations. If you use the report feature, up to 20 messages ending with the reported message are submitted to the server and may be provided in response to a lawful request from investigative authorities.\n\nPlease use chat only if you agree to the above. If you decline, you will still receive system notices such as member joins, leaves, and connection status, so you do not need to agree in order to use those notices.",
    "chat_report_notice": "Report this conversation?\n\nUp to 20 messages ending with the selected message will be submitted to the server.\n\nThis feature submits material for possible lawful requests from investigative authorities. It is not a developer mediation service. Confirmed unlawful or serious abuse may result in room closure or service restrictions.\n\nPlease do not report ordinary personal disputes. If you suspect illegal activity, submit the material and then contact the appropriate authorities yourself.",
})
PARTY_TEXTS["KR"]["party_privacy_notice"] = "가디내비의 파티룸 기능 이용 시 캐릭터명·직업·부직업과\n실시간 위치 및 불/얼음 버프 상태가 암호화되어 공유됩니다.\n연결이 끊기면 위치와 버프 정보는 즉시 삭제되며, 재접속을 위해\n프로필과 멤버 자격은 퇴실·해산 또는 전원 미접속 240시간까지 보존됩니다.\n위 내용에 동의하시는 경우에만 이용 부탁드립니다."
PARTY_TEXTS["JP"]["party_privacy_notice"] = "パーティールーム機能では、キャラ名・職業・副職業と\nリアルタイムの位置・氷/炎バフ状態が暗号化され共有されます。\n切断時に位置とバフ情報は直ちに削除され、再接続のためプロフィールと\nメンバー資格は退出・解散または全員未接続240時間まで保存されます。\n上記に同意いただける場合のみご利用ください。"
PARTY_TEXTS["EN"]["party_privacy_notice"] = "Party Rooms share your encrypted character name, class, sub-class,\nreal-time location, and Fire/Ice buff status with room members.\nLocation and buff data are deleted on disconnect. Your profile and membership\nare retained for reconnection until you leave, the room is disbanded, or all\nmembers remain offline for 240 hours. Use this feature only if you agree."


def normalize_player_id(value: str) -> str:
    value = unicodedata.normalize("NFKC", str(value)).strip()
    return "".join(ch for ch in value if unicodedata.category(ch) not in {"Cc", "Cf"})[:8]


def shares_buff_status(job: str) -> bool:
    return job not in NON_BUFF_SHARING_JOBS


def bounded_seconds(value, fallback=598):
    try:
        return max(1, min(3600, int(value)))
    except (TypeError, ValueError):
        return fallback


class PartyUI:
    def __init__(
        self,
        root: tk.Misc,
        config: dict,
        save_config: Callable[[], None],
        language: Callable[[], str],
        client_rect: Callable[[], tuple[int, int, int, int] | None],
        owner_hwnd: Callable[[], int | None],
        party_client,
        message_callback: Callable[[str, int], None] | None = None,
        map_engine=None,
        center_message_callback: Callable[[str, int], None] | None = None,
    ):
        self.root = root
        self.config = config
        self.save_config = save_config
        self.language = language
        self.client_rect = client_rect
        self.owner_hwnd = owner_hwnd
        self.party_client = party_client
        self.message_callback = message_callback or (lambda _text, _duration=1600: None)
        self.center_message_callback = center_message_callback or self.message_callback
        self.map_engine = map_engine
        self.members = {}
        self.session_color_assignments = {}
        self.member_color_preferences = self.config.setdefault("party_member_color_preferences", {})
        self.party_map_names_visible = bool(self.config.get("party_map_names_visible", True))
        self.member_color_menu_icons = []
        self.member_list_frame = None
        self.member_row_widgets = {}
        self.member_marquee_states = {}
        self.member_marquee_job = None
        self.member_count_label = None
        self.expiration_label = None
        self.session_logs = []
        self.recent_chat_records = []
        self.rendered_chat_lines = {}
        self.safety_notice_pending = False
        self.log_panel = None
        self.log_text = None
        self.log_visible = False
        self.chat_overlay_window = None
        self.chat_overlay_label = None
        self.chat_overlay_header = None
        self.chat_overlay_grip = None
        self.chat_overlay_lock_button = None
        self.chat_overlay_minus_button = None
        self.chat_overlay_plus_button = None
        self.chat_overlay_chat_button = None
        self.chat_overlay_input_frame = None
        self.chat_overlay_input_entry = None
        self.chat_overlay_input_var = None
        self.chat_overlay_input_active = False
        self.chat_overlay_locked = bool(self.config.get("party_chat_overlay_locked", True))
        self.chat_overlay_font_scale = max(
            1.0, min(1.5, float(self.config.get("party_chat_overlay_font_scale", 1.0)))
        )
        self.chat_overlay_enabled = bool(self.config.get("party_chat_overlay_enabled", False))
        self.chat_timestamps_enabled = bool(self.config.get("party_chat_timestamps_enabled", True))
        self.chat_sound_enabled = bool(self.config.get("party_chat_sound_enabled", False))
        self.chat_sound_volume = max(0, min(100, int(self.config.get("party_chat_sound_volume", 60))))
        self.chat_sound_lock = threading.Lock()
        self.chat_volume_scale = None
        self.settings_main_panel = None
        self.buff_bar_window = None
        self.buff_bar_images = []
        self.buff_timer_canvas_items = {}
        self.buff_bar_lock_window = None
        self.buff_bar_header_window = None
        self.buff_bar_grip_window = None
        self.buff_bar_adjusting = False
        self.buff_bar_drag_origin = None
        self.buff_bar_resize_origin = None
        self.buff_bar_scale = max(0.5, min(2.0, float(self.config.get("party_buff_bar_scale", 1.0))))
        self.buff_bar_opacity = max(50, min(100, int(self.config.get("party_buff_bar_opacity_percent", 100))))
        timer_config = self.config.setdefault("party_personal_buff_timer", {})
        self.personal_buff_durations = {
            "fire": bounded_seconds(timer_config.get("fire_seconds", 598)),
            "ice": bounded_seconds(timer_config.get("ice_seconds", 598)),
        }
        self.personal_buff_timer_visible = bool(timer_config.get("show_timer", False))
        self.personal_timer_window = None
        self.remote_buff_timers = {}
        self.local_buff_presence = None
        self.last_sent_buff_presence = object()
        self.last_position = None
        self.last_position_sent_at = 0.0
        self.tracking_preferences = self.config.setdefault("party_tracking_preferences", {})
        self.join_window: tk.Toplevel | None = None
        self.create_window: tk.Toplevel | None = None
        self.room_window: tk.Toplevel | None = None
        self.settings_window: tk.Toplevel | None = None
        self.profile_window: tk.Toplevel | None = None
        self.create_profile_selector = None
        self.join_profile_selector = None
        self.ban_window: tk.Toplevel | None = None
        self.ban_records = []
        self.notice_windows: list[tk.Toplevel] = []
        self.owner_overlays_suspended = False
        self.party_client.on_state = self._on_client_state
        self.party_client.on_event = self._on_client_event
        self.root.after(0, self._restore_session)
        self.root.after(0, self.party_client.start_status_monitor)
        self.root.after(500, self._tick_remote_buff_timers)

    @property
    def joined(self):
        return self.party_client.has_session

    @property
    def overview_open(self):
        return self._window_exists(self.settings_window)

    def texts(self):
        return PARTY_TEXTS.get(self.language(), PARTY_TEXTS["EN"])

    def join_action_text(self):
        texts = self.texts()
        return texts["leave"] if self.joined else texts["join"]

    def create_room(self):
        if not self.server_available:
            return
        if self.joined:
            self.message_callback(self.texts()["already_joined"], 2400)
            return
        self.open_create_dialog()

    def join_or_leave(self):
        if not self.server_available and not self.joined:
            return
        if self.joined:
            if self._is_leader() and len(self.members) > 1:
                if not self._confirm(
                    self.texts()["leave"], self.texts()["leader_leave_warning"],
                    show_header_close=False,
                ):
                    return
            self.config["party_last_room_id"] = self.party_client.room_id
            self.save_config()
            self.party_client.leave()
            self.message_callback(self.texts()["left"], 2000)
            return
        self.open_join_dialog()

    def toggle_settings(self):
        if self._window_exists(self.settings_window):
            try:
                self._save_dialog_position(self.settings_window)
                self.log_visible = False
                self._cancel_member_marquees()
                self.settings_window.destroy()
                self._sync_chat_overlay()
            except tk.TclError:
                pass
            return
        self.open_settings()

    def open_create_dialog(self):
        if self.joined:
            self.message_callback(self.texts()["already_joined"], 2400)
            return
        if self._show_existing(self.create_window):
            return
        texts = self.texts()
        window, _content, body, close = self._create_dialog(texts["create"], 450, 450)
        self.create_window = window
        self._configure_form_style(window)
        body.configure(style="Party.TFrame")
        footer = self._privacy_footer(body, texts["party_privacy_notice"])
        form = ttk.Frame(body, style="Party.TFrame", padding=(16, 12, 16, 0))
        form.pack(side="top", fill="x")
        footer.pack(side="top", fill="both", expand=True, padx=16, pady=(2, 6))
        form.columnconfigure(0, weight=1)
        profile_box = self._add_profile_selector(form, 0, "create", window)
        buttons = tk.Frame(footer, bg=BG)
        buttons.pack(side="bottom", anchor="e", pady=(4, 0))

        def success(result):
            self._remember_session(result, "leader")
            self._start_session_log()
            self._append_session_log("log_room_created", room_id=result["room_id"])
            self._append_safety_notice()
            if self._window_exists(window):
                close()
            self._show_room_dialog(result["room_id"])
            self.message_callback(texts["created"], 2200)

        def failure(error):
            self.safety_notice_pending = False
            if not self._window_exists(window):
                return
            create_button.configure(state="normal")
            self._alert(texts["create"], self._localized_error(error))

        def create():
            current = self._selected_profile(self.create_profile_selector)
            if current is None:
                return
            create_button.configure(state="disabled")
            self.safety_notice_pending = True
            self.party_client.create_room(current, success, failure)

        create_button = self._button(buttons, texts["create"], create)
        create_button.pack(side="left", padx=(0, 6))
        self._button(buttons, texts["close"], close).pack(side="left")
        window.bind("<Return>", lambda _event: create())
        window.after_idle(profile_box.focus_set)

    def open_join_dialog(self):
        if self._show_existing(self.join_window):
            return
        texts = self.texts()
        window, content, body, close = self._create_dialog(texts["join"], 450, 550)
        self.join_window = window

        self._configure_form_style(window)

        body.configure(style="Party.TFrame")
        footer = self._privacy_footer(body, texts["party_privacy_notice"])
        form = ttk.Frame(body, style="Party.TFrame", padding=(16, 12, 16, 0))
        form.pack(side="top", fill="x")
        footer.pack(side="top", fill="both", expand=True, padx=16, pady=(2, 12))
        form.columnconfigure(0, weight=1)
        saved_room = str(self.config.get("party_last_room_id", ""))
        compact_room = "".join(ch for ch in saved_room.upper() if ch.isalnum())[:8]
        room_left_var = tk.StringVar(value=compact_room[:4])
        room_right_var = tk.StringVar(value=compact_room[4:8])

        self._add_profile_selector(form, 0, "join", window)
        room_left_entry, room_right_entry = self._add_room_code_field(
            form, 4, texts["room_id"], room_left_var, room_right_var, texts["room_hint"]
        )

        buttons = tk.Frame(footer, bg=BG)
        buttons.pack(side="bottom", anchor="e", pady=(4, 0))

        def join():
            current = self._selected_profile(self.join_profile_selector)
            if current is None:
                return
            room_id = f"{room_left_var.get()}-{room_right_var.get()}"
            if len(room_left_var.get()) != 4 or len(room_right_var.get()) != 4:
                self._alert(texts["join"], texts["invalid_room"])
                return
            join_button.configure(state="disabled")
            self.safety_notice_pending = True
            self.party_client.join_room(room_id, current, success, failure)

        def success(result):
            self.config["party_last_room_id"] = result["room_id"]
            self._remember_session(result, "member")
            self._start_session_log()
            self._append_session_log("log_joined", name=self._saved_profile().get("player_id", "?"))
            self._append_safety_notice()
            if self._window_exists(window):
                close()
            self.message_callback(texts["joined"].format(room_id=result["room_id"]), 2400)
            self.root.after_idle(self.open_settings)

        def failure(error):
            self.safety_notice_pending = False
            if not self._window_exists(window):
                return
            join_button.configure(state="normal")
            self._alert(texts["join"], self._localized_error(error))

        join_button = self._button(buttons, texts["join_button"], join)
        join_button.configure(pady=10)
        join_button.pack(side="left", padx=(0, 6))
        close_button = self._button(buttons, texts["close"], close)
        close_button.configure(pady=10)
        close_button.pack(side="left")
        window.bind("<Return>", lambda _event: join())
        window.after_idle(room_left_entry.focus_set)

    def open_settings(self):
        if not self.server_available:
            return
        if not self.joined:
            self.open_join_dialog()
            return
        if self._show_existing(self.settings_window):
            return
        self.log_visible = False
        texts = self.texts()
        window, _content, body, close = self._create_dialog(
            texts["settings"], 460, 580, show_header_close=False, modal=False,
            position_key="party_room_overview",
        )
        self.settings_window = window
        window.bind(
            "<Destroy>",
            lambda event: self._cancel_member_marquees() if event.widget is window else None,
            add="+",
        )
        style = ttk.Style(window)
        style.configure("Party.TFrame", background=BG)
        body.configure(style="Party.TFrame")
        main_panel = tk.Frame(body, bg=BG)
        self.settings_main_panel = main_panel
        main_panel.pack(side="left", fill="both", expand=True)
        self.log_panel = tk.Frame(body, bg="#17130f", width=290, highlightthickness=1,
                                  highlightbackground="#6f5c3e")
        self.log_panel.pack_propagate(False)
        log_header = tk.Frame(self.log_panel, bg=HEADER)
        log_header.pack(fill="x")
        tk.Label(
            log_header, text=texts["log_chat"], bg=HEADER, fg="#ffe3a1",
            font=(current_font_family(), 10, "bold"), anchor="w", padx=12, pady=8,
        ).pack(side="left", fill="x", expand=True)
        volume = RoundSlider(
            log_header, value=self.chat_sound_volume, length=80,
            background=HEADER, trough=FIELD, fill=GOLD,
        )
        self.chat_volume_scale = volume
        volume.bind("<ButtonRelease-1>", self._save_chat_volume)
        if self.chat_sound_enabled:
            volume.pack(side="left", padx=(2, 4))
        settings_button = tk.Button(
            log_header, text="⚙", command=lambda: self._show_chat_settings_menu(settings_button),
            bg=HEADER, fg="#ffe3a1", activebackground=FIELD, activeforeground="#fff4d2",
            relief="flat", bd=0, padx=9, pady=5, font=(current_font_family(), 11), cursor="hand2",
        )
        settings_button.pack(side="right")
        self.log_text = tk.Text(
            self.log_panel, bg="#17130f", fg="#d7c59d", insertbackground="#d7c59d",
            relief="flat", bd=0, padx=10, pady=8, wrap="word", state="disabled",
            font=("Consolas", 9), cursor="arrow",
        )
        chat_footer = tk.Frame(self.log_panel, bg=BG, padx=6, pady=6)
        chat_footer.pack(side="bottom", fill="x")
        self.chat_var = tk.StringVar()
        chat_entry = tk.Entry(chat_footer, textvariable=self.chat_var, bg=FIELD, fg=TEXT,
                              insertbackground=TEXT, relief="flat", bd=0)
        chat_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self._button(chat_footer, texts["send"], self._send_chat_message).pack(side="right", padx=(6, 0))
        chat_entry.bind("<Return>", lambda _event: self._send_chat_message())
        self.log_text.pack(fill="both", expand=True)
        self.log_text.bind("<MouseWheel>", self._scroll_session_log)
        self.log_text.bind("<Button-3>", self._show_chat_report_menu)
        self.log_text.bind("<Prior>", lambda _event: self._scroll_session_log_page(-1))
        self.log_text.bind("<Next>", lambda _event: self._scroll_session_log_page(1))
        self._render_session_log()
        room_id = self.party_client.room_id or "-"
        room_header = tk.Frame(main_panel, bg=BG, padx=18, pady=7)
        room_header.pack(fill="x")
        tk.Label(room_header, text=f"{texts['room_id']} : {room_id}", bg=BG, fg="#ffe3a1",
                 font=("Consolas", 12, "bold"), anchor="w").pack(side="left", fill="x", expand=True)
        copy_button = self._button(room_header, texts["copy"], lambda: self._copy_room_id(room_id, copy_button))
        copy_button.pack(side="right")
        footer = tk.Frame(main_panel, bg=BG)
        footer.pack(side="bottom", fill="x", padx=12, pady=(2, 8))

        def close_overview():
            if self.log_visible:
                self._toggle_log_panel(main_panel)
            self._cancel_member_marquees()
            close()

        self._button(footer, texts["log_chat"], lambda: self._toggle_log_panel(main_panel)).pack(side="left")
        bulk_button = self._button(footer, texts["buff_control"], self._control_all_buff_tracking)
        bulk_button.pack(side="left", padx=(6, 0))
        self._button(footer, texts["close"], close_overview).pack(side="right")
        self._button(footer, texts["leave_short"], lambda: self._leave_from_settings(close_overview)).pack(
            side="right", padx=(0, 6),
        )
        list_header = tk.Frame(main_panel, bg=BG)
        list_header.pack(side="top", fill="x", padx=16, pady=(0, 4))
        self.member_count_label = tk.Label(
            list_header, text="", bg=BG, fg="#cbb584", anchor="w",
            font=(current_font_family(), 8),
        )
        self.member_count_label.pack(side="left")
        list_area = tk.Frame(main_panel, bg=BG)
        list_area.pack(side="top", fill="both", expand=True, padx=14, pady=(0, 6))
        canvas = tk.Canvas(list_area, bg=BG, highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(
            list_area, orient="vertical", command=canvas.yview, width=16,
            bg="#8f7a52", troughcolor="#17130f", activebackground="#d8b15a",
            relief="flat", bd=0, highlightthickness=0,
        )
        self.member_list_frame = tk.Frame(canvas, bg=BG)
        inner_id = canvas.create_window((0, 0), window=self.member_list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.member_list_frame.bind(
            "<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(inner_id, width=event.width))
        self._refresh_member_list()

    def refresh_language(self):
        if not self._window_exists(self.settings_window):
            return
        log_was_visible = self.log_visible
        try:
            self._save_dialog_position(self.settings_window)
            self.log_visible = False
            self._cancel_member_marquees()
            self.settings_window.destroy()
        except tk.TclError:
            return
        self.open_settings()
        if log_was_visible and self.settings_main_panel and self._window_exists(self.settings_window):
            self._toggle_log_panel(self.settings_main_panel)

    def _privacy_footer(self, body, notice):
        footer = tk.Frame(body, bg=BG)
        tk.Label(
            footer, text=notice, bg=BG, fg="#d8b15a", justify="left", anchor="w",
            wraplength=0, font=(current_font_family(), 7),
        ).pack(side="top", fill="x")
        return footer

    def _saved_profile(self):
        profile = self.config.get("party_profile", {})
        return profile if isinstance(profile, dict) else {}

    def _profiles(self):
        profiles = self.config.get("party_profiles")
        original = profiles if isinstance(profiles, list) else []
        profiles = []
        for item in original:
            if not isinstance(item, dict):
                continue
            player_id = normalize_player_id(item.get("player_id", ""))
            if not player_id:
                continue
            profiles.append({
                "profile_id": str(item.get("profile_id") or uuid.uuid4().hex),
                "player_id": player_id,
                "job": item.get("job") if item.get("job") in JOBS else JOBS[0],
                "sub_job": item.get("sub_job") if item.get("sub_job") in SUB_JOBS else SUB_JOBS[0],
            })
        if not profiles:
            current = self._saved_profile()
            player_id = normalize_player_id(current.get("player_id", ""))
            if player_id:
                seed = {
                    "player_id": player_id,
                    "job": current.get("job") if current.get("job") in JOBS else JOBS[0],
                    "sub_job": current.get("sub_job") if current.get("sub_job") in SUB_JOBS else SUB_JOBS[0],
                }
                profiles = [{"profile_id": uuid.uuid4().hex, **seed}]
        if profiles != original:
            # Open profile dialogs retain this list for add/edit/delete actions.
            # Keep it shared with config when selectors normalize it again.
            original[:] = profiles
            self.config["party_profiles"] = original
            if profiles and not any(
                item["profile_id"] == self.config.get("party_active_profile_id") for item in profiles
            ):
                self.config["party_active_profile_id"] = profiles[0]["profile_id"]
            if not profiles:
                self.config.pop("party_active_profile_id", None)
            self.save_config()
        if not isinstance(self.config.get("party_profiles"), list):
            self.config["party_profiles"] = original
        return original

    def _profile_label(self, profile):
        name = normalize_player_id(profile.get("player_id", "")) or "-"
        job = profile.get("job") if profile.get("job") in JOBS else JOBS[0]
        sub_job = profile.get("sub_job") if profile.get("sub_job") in SUB_JOBS else SUB_JOBS[0]
        return f"{name} ({self._job_label(job)} / {self._sub_job_label(sub_job)})"

    def _refresh_profile_selector(self, selector):
        if not selector:
            return
        box, variable = selector
        try:
            if not box.winfo_exists():
                return
        except tk.TclError:
            return
        profiles = self._profiles()
        labels = tuple(self._profile_label(item) for item in profiles)
        box.configure(values=labels)
        if not profiles:
            variable.set(self.texts()["profile_required"])
            box.set(self.texts()["profile_required"])
            return
        active_id = self.config.get("party_active_profile_id")
        index = next((i for i, item in enumerate(profiles) if item.get("profile_id") == active_id), 0)
        index = max(0, min(index, len(profiles) - 1))
        variable.set(labels[index])
        box.current(index)

    def _refresh_open_profile_selectors(self):
        self._refresh_profile_selector(self.create_profile_selector)
        self._refresh_profile_selector(self.join_profile_selector)

    def _add_profile_selector(self, body, row, target, parent_window):
        texts = self.texts()
        ttk.Label(body, text=texts["player_id"], style="Party.TLabel").grid(row=row, column=0, sticky="w")
        variable = tk.StringVar()
        box = ttk.Combobox(body, textvariable=variable, state="readonly", style="Party.TCombobox")
        box.grid(row=row + 1, column=0, sticky="ew", pady=(4, 4))
        button_row = tk.Frame(body, bg=BG)
        button_row.grid(row=row + 2, column=0, sticky="e", pady=(0, 10))
        self._button(
            button_row, texts["profile_manage"],
            lambda: self._open_profile_manager_from_form(parent_window),
        ).pack(side="right")
        selector = (box, variable)
        if target == "create":
            self.create_profile_selector = selector
        else:
            self.join_profile_selector = selector
        self._refresh_profile_selector(selector)
        return box

    def _open_profile_manager_from_form(self, parent_window):
        try:
            parent_window.grab_release()
        except tk.TclError:
            pass
        self.open_profile_manager()
        manager = self.profile_window
        if not self._window_exists(manager):
            return
        try:
            manager.grab_set()
        except tk.TclError:
            return

        def restore_parent_grab(event):
            if event.widget is manager and self._window_exists(parent_window):
                try:
                    parent_window.grab_set()
                except tk.TclError:
                    pass

        manager.bind("<Destroy>", restore_parent_grab, add="+")

    def _selected_profile(self, selector):
        if not selector:
            return None
        box, _variable = selector
        profiles = self._profiles()
        if not profiles:
            self.open_profile_manager()
            return None
        try:
            index = box.current()
        except tk.TclError:
            return None
        if not 0 <= index < len(profiles):
            return None
        item = profiles[index]
        player_id = normalize_player_id(item.get("player_id", ""))
        if not player_id:
            self._alert(self.texts()["party"], self.texts()["invalid_player"])
            return None
        profile = {
            "player_id": player_id,
            "job": item.get("job") if item.get("job") in JOBS else JOBS[0],
            "sub_job": item.get("sub_job") if item.get("sub_job") in SUB_JOBS else SUB_JOBS[0],
        }
        self.config["party_profile"] = dict(profile)
        self.config["party_active_profile_id"] = item.get("profile_id")
        self.save_config()
        return {"display_name": player_id, "job": profile["job"], "sub_job": profile["sub_job"]}

    def _save_profile(self, player_var, job_var, sub_job_var, window):
        player_id = normalize_player_id(player_var.get())
        if not player_id:
            self._alert(self.texts()["party"], self.texts()["invalid_player"])
            return None
        profile = {"player_id": player_id, "job": self._canonical_job(job_var.get()),
                   "sub_job": self._canonical_sub_job(sub_job_var.get())}
        self.config["party_profile"] = profile
        self.save_config()
        return {"display_name": player_id, "job": profile["job"], "sub_job": profile["sub_job"]}

    def _limit_player_var(self, variable):
        cleaned = normalize_player_id(variable.get())
        if cleaned != variable.get():
            variable.set(cleaned)

    def _configure_form_style(self, window):
        style = ttk.Style(window)
        style.theme_use("clam")
        style.configure("Party.TFrame", background=BG)
        style.configure("Party.TLabel", background=BG, foreground=TEXT)
        style.configure(
            "Party.TEntry", fieldbackground=FIELD, foreground="#fff0c9", insertcolor="#fff0c9",
            bordercolor="#8f7a52", lightcolor="#8f7a52", darkcolor="#8f7a52",
        )
        style.configure(
            "Party.TCombobox", fieldbackground=FIELD, background=FIELD, foreground="#fff0c9",
            arrowcolor="#f1d28c", bordercolor="#8f7a52",
        )
        style.map(
            "Party.TCombobox", fieldbackground=[("readonly", FIELD)], background=[("readonly", FIELD)],
            foreground=[("readonly", "#fff0c9")], selectbackground=[("readonly", FIELD)],
            selectforeground=[("readonly", "#fff0c9")],
        )
        window.option_add("*TCombobox*Listbox.background", FIELD)
        window.option_add("*TCombobox*Listbox.foreground", "#fff0c9")
        window.option_add("*TCombobox*Listbox.selectBackground", HEADER)
        window.option_add("*TCombobox*Listbox.selectForeground", "#fff4d2")

    def _add_field(self, body, row, label, variable, hint="", values=None):
        ttk.Label(body, text=label, style="Party.TLabel").grid(row=row, column=0, sticky="w")
        widget = (
            ttk.Combobox(body, textvariable=variable, values=values, state="readonly", style="Party.TCombobox")
            if values else ttk.Entry(body, textvariable=variable, style="Party.TEntry")
        )
        widget.grid(row=row + 1, column=0, sticky="ew", pady=(4, 2))
        if hint:
            tk.Label(body, text=hint, bg=BG, fg="#a99570", anchor="w", font=(current_font_family(), 8)).grid(
                row=row + 2, column=0, sticky="w", pady=(0, 10)
            )
        return widget

    def _add_compact_job_fields(self, body, row, job_var, sub_job_var):
        texts = self.texts()
        holder = ttk.Frame(body, style="Party.TFrame")
        holder.grid(row=row, column=0, sticky="ew", pady=(0, 8))
        holder.columnconfigure((0, 1), weight=1, uniform="party_job")
        ttk.Label(holder, text=texts["job"], style="Party.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(holder, text=texts["sub_job"], style="Party.TLabel").grid(row=0, column=1, sticky="w", padx=(8, 0))
        job_box = ttk.Combobox(
            holder, textvariable=job_var, values=tuple(self._job_label(job) for job in JOBS),
            state="readonly", style="Party.TCombobox",
        )
        job_box.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        sub_job_box = ttk.Combobox(
            holder, textvariable=sub_job_var, values=tuple(self._sub_job_label(job) for job in SUB_JOBS),
            state="readonly", style="Party.TCombobox",
        )
        sub_job_box.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=(4, 0))
        return job_box, sub_job_box

    def _add_room_code_field(self, body, row, label, left_var, right_var, hint):
        ttk.Label(body, text=label, style="Party.TLabel").grid(row=row, column=0, sticky="w")
        holder = tk.Frame(body, bg=BG)
        holder.grid(row=row + 1, column=0, sticky="ew", pady=(4, 2))
        holder.columnconfigure(0, weight=1)
        holder.columnconfigure(2, weight=1)
        left = ttk.Entry(holder, textvariable=left_var, justify="center", style="Party.TEntry", font=("Consolas", 13, "bold"))
        right = ttk.Entry(holder, textvariable=right_var, justify="center", style="Party.TEntry", font=("Consolas", 13, "bold"))
        left.grid(row=0, column=0, sticky="ew")
        tk.Label(holder, text="−", bg=BG, fg="#d8b15a", font=("Consolas", 15, "bold"), padx=8).grid(row=0, column=1)
        right.grid(row=0, column=2, sticky="ew")
        clear_button = tk.Button(
            holder, text=self.texts()["clear"], command=lambda: (left_var.set(""), right_var.set(""), left.focus_set()),
            bg=FIELD, fg="#f3d68f", activebackground=HEADER, activeforeground="#fff4d2",
            relief="flat", bd=0, padx=9, pady=3, font=(current_font_family(), 8, "bold"), cursor="hand2",
        )
        clear_button.grid(row=0, column=3, sticky="ns", padx=(8, 0))
        allowed = frozenset("ABCDEFGHJKLMNPQRSTUVWXYZ23456789")
        changing = {"value": False}

        def normalize(source, other, move=False):
            if changing["value"]:
                return
            changing["value"] = True
            compact = "".join(ch for ch in unicodedata.normalize("NFKC", source.get()).upper() if ch in allowed)
            if len(compact) > 4 and not other.get():
                other.set(compact[4:8])
            source.set(compact[:4])
            changing["value"] = False
            if move and len(source.get()) == 4:
                right.focus_set()

        left_var.trace_add("write", lambda *_args: normalize(left_var, right_var, True))
        right_var.trace_add("write", lambda *_args: normalize(right_var, left_var))
        tk.Label(body, text=hint, bg=BG, fg="#a99570", anchor="w", font=(current_font_family(), 8)).grid(
            row=row + 2, column=0, sticky="w", pady=(0, 10)
        )
        return left, right

    def _copy_room_id(self, room_id, button=None):
        if not room_id or room_id == "-":
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(room_id)
        self.message_callback(self.texts()["copied"], 1800)
        if button and button.winfo_exists():
            original = button.cget("text")
            button.configure(text="已複製" if self.language() == "ZH" else "COPY")
            self.root.after(900, lambda: button.winfo_exists() and button.configure(text=original))

    def _open_profile_manager_legacy(self):
        if self._show_existing(self.profile_window):
            return
        texts = self.texts()
        window, _content, body, close = self._create_dialog(texts["profile_manage"], 470, 410, modal=False)
        self.profile_window = window
        self._configure_form_style(window)
        body.configure(style="Party.TFrame")
        holder = tk.Frame(body, bg=BG)
        holder.pack(fill="both", expand=True)
        profiles = self._profiles()
        profile_list = tk.Listbox(holder, bg=FIELD, fg=TEXT, selectbackground=HEADER,
                                  relief="flat", width=18, exportselection=False)
        profile_list.pack(side="left", fill="y", padx=(0, 12))
        form = ttk.Frame(holder, style="Party.TFrame")
        form.pack(side="left", fill="both", expand=True)
        form.columnconfigure(0, weight=1)
        name_var, job_var, sub_job_var = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self._add_field(form, 0, texts["player_id"], name_var)
        self._add_compact_job_fields(form, 3, job_var, sub_job_var)

        def refresh(select=None):
            profile_list.delete(0, "end")
            for item in profiles:
                profile_list.insert("end", item.get("player_id", "?"))
            if profiles:
                index = max(0, min(len(profiles) - 1, 0 if select is None else select))
                profile_list.selection_set(index)
                load(index)

        def load(index=None):
            selection = profile_list.curselection()
            index = selection[0] if index is None and selection else index
            if index is None or not 0 <= index < len(profiles):
                return
            item = profiles[index]
            name_var.set(item.get("player_id", ""))
            job_var.set(self._job_label(item.get("job") if item.get("job") in JOBS else JOBS[0]))
            sub_job_var.set(self._sub_job_label(item.get("sub_job") if item.get("sub_job") in SUB_JOBS else SUB_JOBS[0]))

        def values():
            name = normalize_player_id(name_var.get())
            if not name:
                self._alert(texts["profile_manage"], texts["invalid_player"])
                return None
            return {"player_id": name, "job": self._canonical_job(job_var.get()),
                    "sub_job": self._canonical_sub_job(sub_job_var.get())}

        def apply():
            selection = profile_list.curselection()
            value = values()
            if not selection or not value:
                return
            index = selection[0]
            profiles[index].update(value)
            self.config["party_profile"] = dict(value)
            self.config["party_active_profile_id"] = profiles[index]["profile_id"]
            self.save_config()
            self.party_client.send({"type": "update_profile", "display_name": value["player_id"],
                                    "job": value["job"], "sub_job": value["sub_job"]})
            refresh(index)

        def add():
            value = values()
            if not value:
                return
            profiles.append({"profile_id": uuid.uuid4().hex, **value})
            self.save_config()
            refresh(len(profiles) - 1)

        def delete():
            selection = profile_list.curselection()
            if not selection or len(profiles) <= 1:
                return
            index = selection[0]
            if profiles[index].get("profile_id") == self.config.get("party_active_profile_id"):
                return
            del profiles[index]
            self.save_config()
            refresh(max(0, index - 1))

        profile_list.bind("<<ListboxSelect>>", lambda _event: load())
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill="x", pady=(10, 0))
        self._button(buttons, texts["profile_apply"], apply).pack(side="left")
        self._button(buttons, texts["profile_add"], add).pack(side="left", padx=6)
        self._button(buttons, texts["profile_delete"], delete).pack(side="left")
        self._button(buttons, texts["close"], close).pack(side="right")
        refresh()

    def _open_first_profile_dialog(self, profiles):
        texts = self.texts()
        window, _content, body, close = self._create_dialog(
            texts["profile_first"], 440, 345, show_header_close=False,
        )
        self.profile_window = window
        self._configure_form_style(window)
        body.configure(style="Party.TFrame", padding=(18, 16, 18, 14))
        body.columnconfigure(0, weight=1)
        name_var = tk.StringVar()
        job_var = tk.StringVar(value=self._job_label(JOBS[0]))
        sub_job_var = tk.StringVar(value=self._sub_job_label(SUB_JOBS[0]))
        name_entry = self._add_field(body, 0, texts["player_id"], name_var)
        self._add_compact_job_fields(body, 3, job_var, sub_job_var)
        footer = tk.Frame(body, bg=BG)
        footer.grid(row=5, column=0, sticky="e", pady=(18, 0))

        def save_first():
            name = normalize_player_id(name_var.get())
            if not name:
                self._alert(texts["profile_first"], texts["invalid_player"])
                return
            profile = {
                "profile_id": uuid.uuid4().hex,
                "player_id": name,
                "job": self._canonical_job(job_var.get()),
                "sub_job": self._canonical_sub_job(sub_job_var.get()),
            }
            profiles.append(profile)
            self.config["party_profiles"] = profiles
            self.config["party_active_profile_id"] = profile["profile_id"]
            self.config["party_profile"] = {
                key: profile[key] for key in ("player_id", "job", "sub_job")
            }
            self.save_config()
            self._refresh_open_profile_selectors()
            close()

        self._button(footer, texts["profile_save"], save_first).pack(side="left", padx=(0, 6))
        self._button(footer, texts["cancel"], close).pack(side="left")
        window.after_idle(name_entry.focus_set)

    def open_profile_manager(self):
        if self._show_existing(self.profile_window):
            return
        profiles = self._profiles()
        if not profiles:
            self._open_first_profile_dialog(profiles)
            return
        texts = self.texts()
        window, _content, body, close = self._create_dialog(
            texts["profile_manage"], 510, 455, show_header_close=False, modal=False,
        )
        self.profile_window = window
        self._configure_form_style(window)
        body.configure(style="Party.TFrame")
        content = tk.Frame(body, bg=BG, padx=14, pady=12)
        content.pack(fill="both", expand=True)
        holder = tk.Frame(content, bg=BG)
        holder.pack(fill="both", expand=True)
        current = self._saved_profile()
        active_id = self.config.get("party_active_profile_id")
        if not any(item.get("profile_id") == active_id for item in profiles):
            active = next((item for item in profiles if all(item.get(key) == current.get(key) for key in ("player_id", "job", "sub_job"))), profiles[0])
            self.config["party_active_profile_id"] = active["profile_id"]
            self.save_config()

        profile_list = tk.Listbox(
            holder, bg=FIELD, fg=TEXT, selectbackground=HEADER,
            relief="flat", width=18, exportselection=False,
        )
        profile_list.pack(side="left", fill="y", padx=(0, 14))
        form = ttk.Frame(holder, style="Party.TFrame")
        form.pack(side="left", fill="both", expand=True)
        form.columnconfigure(0, weight=1)
        name_var, job_var, sub_job_var = tk.StringVar(), tk.StringVar(), tk.StringVar()
        name_entry = self._add_field(form, 0, texts["player_id"], name_var)
        job_box, sub_job_box = self._add_compact_job_fields(form, 3, job_var, sub_job_var)
        edit_row = tk.Frame(form, bg=BG)
        edit_row.grid(row=4, column=0, sticky="e", pady=(10, 0))
        editing = {"value": False}

        def selected_index():
            selection = profile_list.curselection()
            return selection[0] if selection else None

        def profile_values():
            name = normalize_player_id(name_var.get())
            if not name:
                self._alert(texts["profile_manage"], texts["invalid_player"])
                return None
            return {"player_id": name, "job": self._canonical_job(job_var.get()),
                    "sub_job": self._canonical_sub_job(sub_job_var.get())}

        def load(index=None):
            if index is None:
                index = selected_index()
            if index is None or not 0 <= index < len(profiles):
                return
            item = profiles[index]
            name_var.set(item.get("player_id", ""))
            job_var.set(self._job_label(item.get("job") if item.get("job") in JOBS else JOBS[0]))
            sub_job_var.set(self._sub_job_label(item.get("sub_job") if item.get("sub_job") in SUB_JOBS else SUB_JOBS[0]))

        def set_editing(enabled):
            editing["value"] = enabled
            name_entry.configure(state="normal" if enabled else "disabled")
            job_box.configure(state="readonly" if enabled else "disabled")
            sub_job_box.configure(state="readonly" if enabled else "disabled")
            profile_list.configure(state="disabled" if enabled else "normal")
            add_button.configure(state="disabled" if enabled else "normal")
            apply_button.configure(state="disabled" if enabled else "normal")
            delete_button.configure(state="disabled" if enabled or len(profiles) <= 1 else "normal")
            edit_button.configure(text=texts["profile_save"] if enabled else texts["profile_edit"])

        def refresh(index=None):
            profile_list.configure(state="normal")
            profile_list.delete(0, "end")
            for item in profiles:
                profile_list.insert("end", item.get("player_id", "?"))
            if index is None:
                active = self.config.get("party_active_profile_id")
                index = next((position for position, item in enumerate(profiles) if item.get("profile_id") == active), 0)
            index = max(0, min(len(profiles) - 1, index))
            profile_list.selection_set(index)
            load(index)
            set_editing(False)
            self._refresh_open_profile_selectors()

        def apply_index(index):
            if index is None or not 0 <= index < len(profiles):
                return
            item = profiles[index]
            value = {key: item[key] for key in ("player_id", "job", "sub_job")}
            self.config["party_profile"] = dict(value)
            self.config["party_active_profile_id"] = item["profile_id"]
            self.save_config()
            self.party_client.send({"type": "update_profile", "display_name": value["player_id"],
                                    "job": value["job"], "sub_job": value["sub_job"]})
            refresh(index)

        def edit_or_save():
            index = selected_index()
            if index is None:
                return
            if not editing["value"]:
                set_editing(True)
                name_entry.focus_set()
                return
            value = profile_values()
            if not value:
                return
            active = profiles[index].get("profile_id") == self.config.get("party_active_profile_id")
            profiles[index].update(value)
            self.save_config()
            if active:
                apply_index(index)
            else:
                refresh(index)

        def delete_selected():
            index = selected_index()
            if index is None or len(profiles) <= 1:
                return
            active = profiles[index].get("profile_id") == self.config.get("party_active_profile_id")
            del profiles[index]
            self.save_config()
            if active:
                apply_index(0)
            else:
                refresh(min(index, len(profiles) - 1))

        def open_add_dialog():
            add_window, _add_content, add_body, add_close = self._create_dialog(
                texts["profile_add"], 440, 345, show_header_close=False,
            )
            self._configure_form_style(add_window)
            add_body.configure(style="Party.TFrame", padding=(18, 16, 18, 14))
            add_body.columnconfigure(0, weight=1)
            add_name = tk.StringVar()
            add_job = tk.StringVar(value=self._job_label(JOBS[0]))
            add_sub = tk.StringVar(value=self._sub_job_label(SUB_JOBS[0]))
            self._add_field(add_body, 0, texts["player_id"], add_name)
            self._add_compact_job_fields(add_body, 3, add_job, add_sub)
            footer = tk.Frame(add_body, bg=BG)
            footer.grid(row=5, column=0, sticky="e", pady=(18, 0))

            def save_new():
                name = normalize_player_id(add_name.get())
                if not name:
                    self._alert(texts["profile_add"], texts["invalid_player"])
                    return
                profiles.append({"profile_id": uuid.uuid4().hex, "player_id": name,
                                 "job": self._canonical_job(add_job.get()),
                                 "sub_job": self._canonical_sub_job(add_sub.get())})
                self.save_config()
                add_close()
                refresh(len(profiles) - 1)

            self._button(footer, texts["profile_save"], save_new).pack(side="left", padx=(0, 6))
            self._button(footer, texts["cancel"], add_close).pack(side="left")

        add_button = self._button(edit_row, texts["profile_add"], open_add_dialog)
        add_button.pack(side="left", padx=(0, 6))
        edit_button = self._button(edit_row, texts["profile_edit"], edit_or_save)
        edit_button.pack(side="left")
        profile_list.bind("<<ListboxSelect>>", lambda _event: load())
        buttons = tk.Frame(content, bg=BG)
        buttons.pack(fill="x", pady=(14, 2))
        apply_button = self._button(buttons, texts["profile_apply"], lambda: apply_index(selected_index()))
        apply_button.pack(side="left")
        delete_button = self._button(buttons, texts["profile_delete"], delete_selected)
        delete_button.pack(side="left", padx=6)
        self._button(buttons, texts["close"], close).pack(side="right")
        refresh()

    def open_ban_manager(self):
        if self._show_existing(self.ban_window):
            self.party_client.send({"type": "ban_list"})
            return
        texts = self.texts()
        window, _content, body, close = self._create_dialog(texts["ban_manage"], 570, 410, modal=False)
        self.ban_window = window
        columns = ("name", "date", "memo")
        tree = ttk.Treeview(body, columns=columns, show="headings", selectmode="browse")
        tree.heading("name", text=texts["player_id"])
        tree.heading("date", text=texts["ban_date"])
        tree.heading("memo", text=texts["ban_memo"])
        tree.column("name", width=120); tree.column("date", width=145); tree.column("memo", width=230)
        tree.pack(fill="both", expand=True)
        memo_var = tk.StringVar()
        memo = ttk.Entry(body, textvariable=memo_var, style="Party.TEntry")
        memo.pack(fill="x", pady=(8, 0))

        def selected_record():
            selection = tree.selection()
            if not selection:
                return None
            index = int(selection[0])
            return self.ban_records[index] if index < len(self.ban_records) else None

        def select(_event=None):
            record = selected_record()
            memo_var.set(record.get("memo", "") if record else "")

        def save_memo(_event=None):
            record = selected_record()
            if record and memo_var.get() != record.get("memo", ""):
                record["memo"] = memo_var.get()[:200]
                self.party_client.send({"type": "ban_memo", "ban_id": record["ban_id"], "memo": record["memo"]})

        def remove():
            record = selected_record()
            if record:
                self.party_client.send({"type": "ban_remove", "ban_id": record["ban_id"]})
                self.root.after(150, lambda: self.party_client.send({"type": "ban_list"}))

        tree.bind("<<TreeviewSelect>>", select)
        memo.bind("<FocusOut>", save_memo)
        window._ban_tree = tree
        buttons = tk.Frame(body, bg=BG); buttons.pack(fill="x", pady=(10, 0))
        self._button(buttons, texts["profile_delete"], remove).pack(side="left")
        self._button(buttons, texts["close"], lambda: (save_memo(), close())).pack(side="right")
        self.party_client.send({"type": "ban_list"})

    def _render_ban_records(self):
        if not self._window_exists(self.ban_window):
            return
        tree = getattr(self.ban_window, "_ban_tree", None)
        if not tree:
            return
        for item in tree.get_children():
            tree.delete(item)
        for index, record in enumerate(self.ban_records):
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(record.get("created_at", 0))))
            tree.insert("", "end", iid=str(index), values=(record.get("display_name", "?"), stamp, record.get("memo", "")))

    def _show_member_menu(self, event, member):
        texts = self.texts()
        member_id = member.get("member_id")
        buff_blocked = member.get("job") in NON_BUFF_SHARING_JOBS
        preferences = self.tracking_preferences.setdefault(
            member_id, {"position": True, "buff": self._default_buff_tracking(member)},
        )
        if buff_blocked:
            preferences["buff"] = False
        menu = tk.Menu(self.root, tearoff=False, bg=FIELD, fg=TEXT, activebackground=HEADER, activeforeground="#fff4d2")
        own_id = self.party_client.member_id
        if member_id == own_id:
            menu.add_command(label=texts["profile_manage"], command=self.open_profile_manager)
            status = texts["enabled"] if self.party_map_names_visible else texts["disabled"]
            separator = "：" if self.language() == "JP" else " : " if self.language() == "KR" else ": "
            menu.add_command(
                label=f'{texts["map_member_names"]}{separator}{status}',
                command=self._toggle_party_map_names,
            )
            if member.get("role") == "leader":
                menu.add_command(label=texts["ban_manage"], command=self.open_ban_manager)
            menu.tk_popup(event.x_root, event.y_root)
            return
        for key, label_key in (("position", "track_position"), ("buff", "track_buff")):
            status = texts["enabled"] if preferences.get(key, True) else texts["disabled"]
            menu.add_command(
                label=f"{texts[label_key]}: {status}",
                state="disabled" if key == "buff" and buff_blocked else "normal",
                command=lambda current=key: self._toggle_tracking(member_id, current),
            )
        color_menu = tk.Menu(menu, tearoff=False, bg=FIELD, fg=TEXT, activebackground=HEADER, activeforeground="#fff4d2")
        selected = self.member_color_preferences.get(member_id)
        automatic_selected = selected not in PARTY_MEMBER_COLORS
        color_menu.add_command(
            label=texts["automatic"],
            command=lambda: self._set_member_display_color(member_id, None),
            background="#6b5537" if automatic_selected else FIELD,
            foreground="#ffffff" if automatic_selected else TEXT,
            activebackground="#806846", activeforeground="#ffffff",
        )
        color_menu.add_separator()
        self.member_color_menu_icons = []
        names = PARTY_COLOR_NAMES.get(self.language(), PARTY_COLOR_NAMES["EN"])
        for index, color in enumerate(PARTY_MEMBER_COLORS):
            is_selected = selected == color
            icon = self._color_menu_icon(color, is_selected)
            self.member_color_menu_icons.append(icon)
            label = f'{index + 1} · {names[index]}'
            color_menu.add_command(
                label=label, image=icon, compound="left",
                command=lambda value=color: self._set_member_display_color(member_id, value),
                background="#6b5537" if is_selected else FIELD,
                foreground="#ffffff" if is_selected else TEXT,
                activebackground="#806846", activeforeground="#ffffff",
            )
        menu.add_cascade(label=texts["display_color"], menu=color_menu)
        state = member.get("state") or {}
        menu.add_command(label=texts["portal_copy"], state="normal" if state.get("map_id") else "disabled",
                         command=lambda: self._copy_portal_command(member))
        own = self.members.get(own_id) or {}
        if own.get("role") == "leader":
            menu.add_separator()
            menu.add_command(label=texts["transfer"], command=lambda: self._transfer_leader(member))
            menu.add_command(label=texts["remove"], command=lambda: self._manage_member(member, "remove"))
            menu.add_command(label=texts["ban"], command=lambda: self._manage_member(member, "ban"))
        menu.tk_popup(event.x_root, event.y_root)

    def _color_menu_icon(self, color, selected=False):
        image = Image.new("RGBA", (20, 16), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        if selected:
            draw.ellipse((7, 1, 19, 13), fill="#ffffff", outline="#17130f", width=1)
            draw.ellipse((9, 3, 17, 11), fill=color, outline=color, width=1)
        else:
            draw.ellipse((9, 2, 19, 12), fill=color, outline="#17130f", width=1)
        return ImageTk.PhotoImage(image, master=self.root)

    def _set_member_display_color(self, member_id, color):
        if color in PARTY_MEMBER_COLORS:
            self.member_color_preferences[member_id] = color
        else:
            self.member_color_preferences.pop(member_id, None)
            self.session_color_assignments.pop(member_id, None)
        self._assign_party_member_colors()
        self.save_config()
        self._refresh_member_list()
        self._apply_party_positions()
        self._refresh_buff_bar()

    def _toggle_party_map_names(self):
        self.party_map_names_visible = not self.party_map_names_visible
        self.config["party_map_names_visible"] = self.party_map_names_visible
        self.save_config()
        self._apply_party_positions()

    def _show_member_menu_for_button(self, button, member):
        event = type("MenuEvent", (), {"x_root": button.winfo_rootx(), "y_root": button.winfo_rooty() + button.winfo_height()})()
        self._show_member_menu(event, member)

    def _toggle_tracking(self, member_id, key):
        member = self.members.get(member_id) or {}
        preferences = self.tracking_preferences.setdefault(
            member_id, {"position": True, "buff": self._default_buff_tracking(member)},
        )
        preferences[key] = not preferences.get(key, True)
        self.save_config()
        if key == "position":
            self._apply_party_positions()
        elif key == "buff":
            if preferences["buff"]:
                self._start_current_remote_buff_timer(member_id)
            else:
                getattr(self, "remote_buff_timers", {}).pop(member_id, None)
            self._refresh_buff_bar()

    def _leave_from_settings(self, close):
        was_joined = self.joined
        self.join_or_leave()
        if was_joined and not self.joined:
            close()

    def can_disband(self):
        return self.joined and self._is_leader()

    def disband_room(self):
        if not self._is_leader():
            return
        texts = self.texts()
        if self._confirm(texts["disband"], texts["confirm_disband"]):
            if not self.party_client.send({"type": "disband_room"}):
                self._alert(texts["disband"], texts["server_unreachable"])

    def _default_buff_tracking(self, member):
        own_job = self._saved_profile().get("job")
        return own_job == "마법사" and member.get("job") not in NON_BUFF_SHARING_JOBS

    def _control_all_buff_tracking(self):
        own_id = self.party_client.member_id
        self._initialize_member_tracking()
        eligible = [
            member for member in self.members.values()
            if member.get("member_id") != own_id and member.get("job") not in NON_BUFF_SHARING_JOBS
        ]
        any_enabled = any(
            self.tracking_preferences.get(member.get("member_id"), {}).get(
                "buff", self._default_buff_tracking(member),
            )
            for member in eligible
        )
        for member in eligible:
            member_id = member.get("member_id")
            preferences = self.tracking_preferences.setdefault(
                member_id, {"position": True, "buff": False},
            )
            preferences["buff"] = not any_enabled
            if preferences["buff"]:
                self._start_current_remote_buff_timer(member_id)
            else:
                getattr(self, "remote_buff_timers", {}).pop(member_id, None)
        self.save_config()
        self._refresh_buff_bar()

    def _transfer_leader(self, member):
        texts = self.texts()
        name = member.get("display_name", "?")
        if self._confirm(texts["party"], texts["confirm_transfer"].format(name=name)):
            self.party_client.send({"type": "transfer_leader", "target_id": member.get("member_id")})

    def _copy_portal_command(self, member):
        state = member.get("state") or {}
        map_id = state.get("map_id")
        record = next((item for item in self.map_engine.maps if str(item.get("id", "")) == str(map_id)), None) if self.map_engine else None
        if not record:
            self.message_callback(self.texts()["portal_unavailable"], 1800)
            return
        destination = self.map_engine.preferred_map_name(record, self.language()) or str(map_id)
        command = self.map_engine.favorite_command(destination, self.language())
        self.root.clipboard_clear()
        self.root.clipboard_append(command)
        self.message_callback(self.texts()["portal_copied"], 1800)

    def _manage_member(self, member, action):
        texts = self.texts()
        name = member.get("display_name", "?")
        prompt = texts["confirm_ban" if action == "ban" else "confirm_remove"].format(name=name)
        if not self._confirm(texts["party"], prompt):
            return
        self.party_client.send({"type": "manage_member", "action": action, "target_id": member.get("member_id")})

    def _show_room_dialog(self, room_id):
        texts = self.texts()
        window, _content, body, close = self._create_dialog(texts["create"], 420, 230)
        self.room_window = window
        style = ttk.Style(window)
        style.configure("Party.TFrame", background=BG)
        body.configure(style="Party.TFrame")
        tk.Label(body, text=texts["room_id"], bg=BG, fg="#a99570", font=(current_font_family(), 9)).pack(pady=(24, 6))
        tk.Label(body, text=room_id, bg=BG, fg="#ffe3a1", font=("Consolas", 22, "bold")).pack()

        buttons = tk.Frame(body, bg=BG)
        buttons.pack(anchor="e", padx=12, pady=(22, 12))
        copy_button = self._button(buttons, texts["copy"], lambda: self._copy_room_id(room_id, copy_button))
        copy_button.pack(side="left", padx=(0, 6))
        self._button(buttons, texts["close"], close).pack(side="left")

        def open_settings_after_close(event):
            if event.widget is window and self.joined:
                try:
                    self.root.after_idle(self.open_settings)
                except tk.TclError:
                    pass

        window.bind("<Destroy>", open_settings_after_close, add="+")

    def _on_client_state(self, state, detail):
        texts = self.texts()
        if state == "service":
            return
        if state == "reconnecting":
            self.message_callback(texts["reconnecting"], 2200)
        elif state == "closed":
            if detail == "admin_disbanded":
                self._alert(texts["party"], texts["admin_room_closed"])
            else:
                self.message_callback(texts["room_closed"], 2400)
        elif state == "connected":
            self.message_callback(texts["connected_room"].format(room_id=detail), 1800)
            self._send_local_buff_presence(force=True)
            self._sync_chat_overlay()
        elif state == "expired":
            self.message_callback(texts["expired"], 2400)
        elif state == "removed":
            self.message_callback(texts["banned"] if detail == "ban" else texts["removed"], 2800)
        if state in {"left", "closed", "expired", "removed"}:
            self._forget_session()
            self.members.clear()
            self.session_color_assignments.clear()
            self.last_position = None
            self._apply_party_positions()
            self._refresh_member_list()
            self._clear_session_log()
            self.remote_buff_timers.clear()
            self.last_sent_buff_presence = object()
            self._refresh_buff_bar()

    @property
    def server_available(self):
        return self.party_client.service_status != "offline"

    def server_status_text(self):
        self.party_client.check_server_status(force=False)
        labels = {'ZH': '伺服器狀態',
            "KR": "서버 현황", "JP": "サーバー状態", "EN": "Server Status",
        }
        status = "OFF" if self.party_client.service_status == "offline" else "ON" if self.party_client.service_status == "online" else "…"
        return f"{labels.get(self.language(), labels['EN'])} : {status}"

    def _on_client_event(self, event):
        event_type = event.get("type")
        if event_type == "room_snapshot":
            self._restore_server_session_logs(
                event.get("session_logs"),
                bool(event.get("show_chat_safety_notice")) or self.safety_notice_pending,
            )
            self.safety_notice_pending = False
            self.members = {
                member["member_id"]: member for member in event.get("members", [])
                if isinstance(member, dict) and member.get("member_id")
            }
            self._assign_party_member_colors()
            self._initialize_remote_buff_timers()
            self._sync_session_role()
            self._sync_chat_overlay()
        elif event_type == "member_connected":
            member = event.get("member")
            if isinstance(member, dict) and member.get("member_id"):
                is_new_member = member["member_id"] not in self.members
                self._store_party_member(member)
                if is_new_member and member["member_id"] != self.party_client.member_id:
                    self._append_session_log("log_joined", name=member.get("display_name", "?"))
        elif event_type == "member_connection_lost":
            self._append_session_log("log_disconnected", name=event.get("name", "?"))
        elif event_type == "member_reconnected":
            member = event.get("member")
            if isinstance(member, dict) and member.get("member_id"):
                self._store_party_member(member, preserve_state=True)
                self._append_session_log("log_reconnected", name=member.get("display_name", "?"))
        elif event_type == "member_profile_updated":
            member = event.get("member")
            if isinstance(member, dict) and member.get("member_id") in self.members:
                member_id = member["member_id"]
                old = self.members[member_id]
                old_name = old.get("display_name", "?")
                self._store_party_member(member, preserve_state=True)
                self._append_session_log(
                    "log_profile_updated", old=old_name,
                    new=member.get("display_name", "?"),
                )
                if member.get("job") in NON_BUFF_SHARING_JOBS:
                    preferences = self.tracking_preferences.setdefault(member_id, {"position": True, "buff": False})
                    preferences["buff"] = False
                    self.remote_buff_timers.pop(member_id, None)
                elif member_id != self.party_client.member_id:
                    preferences = self.tracking_preferences.setdefault(
                        member_id, {"position": True, "buff": self._default_buff_tracking(member)},
                    )
                    if self._saved_profile().get("job") == "마법사":
                        preferences["buff"] = True
                if member_id == self.party_client.member_id:
                    self.config["party_profile"] = {
                        "player_id": member.get("display_name", ""),
                        "job": member.get("job"), "sub_job": member.get("sub_job"),
                    }
                    self.save_config()
                    if member.get("job") == "마법사":
                        for target_id, target in self.members.items():
                            if target_id != member_id and target.get("job") not in NON_BUFF_SHARING_JOBS:
                                self.tracking_preferences.setdefault(target_id, {"position": True, "buff": True})["buff"] = True
                    self._send_local_buff_presence(force=True)
        elif event_type == "ban_list":
            records = event.get("records")
            self.ban_records = records if isinstance(records, list) else []
            self._render_ban_records()
        elif event_type == "chat_message":
            record = event.get("record")
            if (isinstance(record, dict)
                    and int(self.config.get("party_chat_consent_version", 0) or 0) >= CHAT_CONSENT_VERSION):
                self._append_chat_record(record)
        elif event_type == "chat_report_received":
            texts = self.texts()
            self._alert(
                texts["chat_report_done_title"],
                texts["chat_report_done"].format(id=event.get("report_id", "?")),
            )
        elif event_type in {"member_disconnected", "member_left", "member_removed"}:
            member_id = event.get("member_id")
            member = self.members.get(member_id) or {}
            name = member.get("display_name", "?")
            if event_type in {"member_left", "member_removed"}:
                self.members.pop(member_id, None)
                self.session_color_assignments.pop(member_id, None)
                if event_type == "member_left":
                    self._append_session_log("log_left", name=name)
                else:
                    key = "log_banned" if event.get("reason") == "ban" else "log_removed"
                    self._append_session_log(key, name=name)
            elif member_id in self.members:
                self.members[member_id]["connected"] = False
                self.members[member_id]["state"] = {
                    "map_id": None, "x": None, "y": None,
                    "buff": None, "buff_present": False,
                }
                self.remote_buff_timers.pop(member_id, None)
        elif event_type == "position_update":
            member = self.members.get(event.get("member_id"))
            if member is not None:
                member.setdefault("state", {}).update({
                    "map_id": event.get("map_id"), "x": event.get("x"), "y": event.get("y"),
                })
                self._update_member_row(event.get("member_id"))
        elif event_type == "buff_state":
            member_id = event.get("member_id")
            member = self.members.get(member_id)
            if member is not None:
                present = event.get("present") is True and event.get("buff") in {"fire", "ice"}
                member.setdefault("state", {}).update({
                    "buff": event.get("buff") if present else None,
                    "buff_present": present,
                })
                self._update_remote_buff_timer(member_id, event.get("buff") if present else None)
        elif event_type == "leader_changed":
            successor_id = event.get("member_id")
            for member_id, member in self.members.items():
                member["role"] = "leader" if member_id == successor_id else "member"
            successor = self.members.get(successor_id) or {}
            self._append_session_log("log_transferred", name=successor.get("display_name", "?"))
            self._sync_session_role()
        if event_type != "position_update":
            self._initialize_member_tracking()
            self._refresh_member_list()
            self._refresh_buff_bar()
        self._apply_party_positions()

    def _assign_party_member_colors(self):
        preferences = getattr(self, "member_color_preferences", {})
        own_id = getattr(getattr(self, "party_client", None), "member_id", None)
        active_ids = set(self.members)
        for member_id in list(self.session_color_assignments):
            if member_id not in active_ids:
                self.session_color_assignments.pop(member_id, None)
        members = sorted(
            self.members.values(),
            key=lambda item: (item.get("role") != "leader", item.get("display_name", "")),
        )
        if own_id in self.members:
            self.session_color_assignments.pop(own_id, None)
            self.members[own_id]["color"] = PARTY_SELF_COLOR
        used = {
            color for member_id, color in preferences.items()
            if member_id in active_ids and member_id != own_id and color in PARTY_MEMBER_COLORS
        }
        for member in members:
            member_id = member.get("member_id")
            if member_id == own_id:
                continue
            preferred = preferences.get(member_id)
            if preferred in PARTY_MEMBER_COLORS:
                self.session_color_assignments[member_id] = preferred
                member["color"] = preferred
        for member in members:
            if member.get("member_id") == own_id:
                continue
            if preferences.get(member.get("member_id")) not in PARTY_MEMBER_COLORS:
                self._assign_party_member_color(member, used)
                used.add(member.get("color"))

    def _store_party_member(self, member, preserve_state=False):
        """Store a server member record, then reapply this client's color choice."""
        member_id = member.get("member_id")
        if not member_id:
            return
        old = self.members.get(member_id, {})
        if preserve_state:
            member["state"] = member.get("state") or old.get("state", {})
        self.members[member_id] = member
        self._assign_party_member_color(member)

    def _assign_party_member_color(self, member, used=None):
        member_id = member.get("member_id")
        if not member_id:
            return
        own_id = getattr(getattr(self, "party_client", None), "member_id", None)
        if member_id == own_id:
            self.session_color_assignments.pop(member_id, None)
            member["color"] = PARTY_SELF_COLOR
            return
        preferred = getattr(self, "member_color_preferences", {}).get(member_id)
        if preferred in PARTY_MEMBER_COLORS:
            self.session_color_assignments[member_id] = preferred
            member["color"] = preferred
            return
        color = self.session_color_assignments.get(member_id)
        if used is None:
            used = set(self.session_color_assignments.values())
            used.discard(color)
        if color not in PARTY_MEMBER_COLORS or color in used:
            color = next((candidate for candidate in PARTY_MEMBER_COLORS if candidate not in used), PARTY_MEMBER_COLORS[0])
            self.session_color_assignments[member_id] = color
        member["color"] = color

    def _sync_session_role(self):
        own = self.members.get(self.party_client.member_id)
        session = self.config.get("party_session")
        if own and isinstance(session, dict) and session.get("role") != own.get("role"):
            session["role"] = own.get("role", "member")
            self.save_config()

    def _is_leader(self):
        return (self.members.get(self.party_client.member_id) or {}).get("role") == "leader"

    def sync_position(self):
        if not self.joined or not self.party_client.connected or not self.map_engine:
            return
        active_map = self.map_engine.active_map
        coordinate = self.map_engine.current_game_coordinate
        if not active_map or not coordinate:
            return
        position = (str(active_map.get("id", "")), int(coordinate[0]), int(coordinate[1]))
        now = time.monotonic()
        if position == self.last_position and now - self.last_position_sent_at < 5.0:
            return
        if now - self.last_position_sent_at < 0.5:
            return
        if self.party_client.send({"type": "position_update", "map_id": position[0], "x": position[1], "y": position[2]}):
            self.last_position = position
            self.last_position_sent_at = now
            own = self.members.get(self.party_client.member_id)
            if own is not None:
                own.setdefault("state", {}).update({"map_id": position[0], "x": position[1], "y": position[2]})
                self._update_member_row(self.party_client.member_id)

    def _apply_party_positions(self):
        if not self.map_engine:
            return
        positions = []
        for member_id, member in self.members.items():
            if member_id == self.party_client.member_id or not member.get("connected"):
                continue
            preferences = self.tracking_preferences.get(member_id, {})
            if preferences.get("position", True) is False:
                continue
            state = member.get("state") or {}
            if state.get("map_id") and isinstance(state.get("x"), int) and isinstance(state.get("y"), int):
                positions.append({
                    "member_id": member_id, "display_name": member.get("display_name", "?"),
                    "map_id": state["map_id"], "x": state["x"], "y": state["y"],
                    "color": member.get("color", "#39D6FF"),
                    "show_name": self.party_map_names_visible,
                })
        self.map_engine.set_party_positions(positions)

    def _refresh_member_list(self):
        frame = self.member_list_frame
        if not self._window_exists(self.settings_window) or not frame or not frame.winfo_exists():
            return
        self._cancel_member_marquees()
        for child in frame.winfo_children():
            child.destroy()
        self.member_row_widgets.clear()
        members = list(self.members.values())
        texts = self.texts()
        if self.member_count_label and self.member_count_label.winfo_exists():
            self.member_count_label.configure(text=texts["member_count"].format(
                count=len(members), full=texts["member_full"] if len(members) >= 8 else "",
            ))
        if not members:
            tk.Label(frame, text=texts["waiting"], bg=BG, fg="#a99570").pack(pady=32)
            return
        members.sort(key=lambda item: (item.get("role") != "leader", item.get("display_name", "")))
        frame.columnconfigure(0, weight=1, uniform="party_member")
        frame.columnconfigure(1, weight=1, uniform="party_member")
        for index, member in enumerate(members):
            state = member.get("state") or {}
            connected = bool(member.get("connected"))
            row = tk.Frame(frame, bg=FIELD, highlightthickness=1, highlightbackground="#6f5c3e")
            row.grid(row=index // 2, column=index % 2, sticky="nsew", padx=3, pady=3)
            color = member.get("color", "#39D6FF")
            crown = tk.Label(
                row, text="♛" if member.get("role") == "leader" else "", bg=FIELD,
                fg="#ffd166", font=("Segoe UI Symbol", 11, "bold"), width=2,
            )
            crown.grid(row=0, column=0, sticky="nw", padx=(4, 0), pady=(3, 0))
            name_label = tk.Label(row, text=member.get("display_name", "?"), bg=FIELD, fg=TEXT,
                                  font=(current_font_family(), 10, "bold"), anchor="w", padx=2, pady=4)
            name_label.configure(fg=color)
            name_label.grid(row=0, column=1, sticky="w")
            job_label = tk.Label(
                row, text=self._short_job_text(member), bg=FIELD, fg="#cbb584",
                anchor="e", padx=7, font=(current_font_family(), 9, "bold"),
            )
            job_label.grid(row=0, column=2, sticky="e")
            location_frame = tk.Frame(row, bg=FIELD, height=27)
            location_frame.grid(row=1, column=0, columnspan=3, sticky="ew", padx=8, pady=(2, 4))
            location_frame.grid_propagate(False)
            location_frame.columnconfigure(1, weight=1)
            status_color = "#72e6a4" if connected else "#9b8b78"
            indicator_label = tk.Label(
                location_frame, text="●" if connected else "○", bg=FIELD, fg=status_color,
                anchor="w", padx=0, pady=0,
            )
            indicator_label.grid(row=0, column=0, sticky="w", padx=(0, 7))
            map_canvas = tk.Canvas(
                location_frame, bg=FIELD, height=25, width=1, bd=0,
                highlightthickness=0, relief="flat",
            )
            map_canvas.grid(row=0, column=1, sticky="ew")
            map_text_item = map_canvas.create_text(
                0, 12, text="", fill=status_color, anchor="w", font=(current_font_family(), 9),
            )
            coordinate_label = tk.Label(
                location_frame, text="", bg=FIELD, fg="#d8b15a", anchor="e",
                padx=0, pady=0, font=(current_font_family(), 9),
            )
            coordinate_label.grid(row=0, column=2, sticky="e", padx=(7, 0))
            member_id = member.get("member_id")
            self.member_row_widgets[member_id] = {
                "indicator": indicator_label,
                "map_canvas": map_canvas,
                "map_item": map_text_item,
                "coordinate": coordinate_label,
                "map_text": None,
            }
            self._update_member_row(member_id)
            row.columnconfigure(1, weight=1)
            own_card = member.get("member_id") == self.party_client.member_id
            cursor = "hand2"
            widgets = (
                row, crown, name_label, job_label, location_frame, indicator_label,
                map_canvas, coordinate_label,
            )
            for widget in widgets:
                widget.configure(cursor=cursor)
                widget.bind("<Enter>", lambda _event, card=row, children=widgets: self._schedule_member_card_hover(card, children))
                widget.bind("<Leave>", lambda _event, card=row, children=widgets: self._schedule_member_card_hover(card, children))
                widget.bind("<Button-1>", lambda event, current=member: self._show_member_menu(event, current))

    def _schedule_member_card_hover(self, card, widgets):
        try:
            card.after_idle(lambda: self._sync_member_card_hover(card, widgets))
        except tk.TclError:
            pass

    @staticmethod
    def _sync_member_card_hover(card, widgets):
        try:
            pointer_x, pointer_y = card.winfo_pointerxy()
            left, top = card.winfo_rootx(), card.winfo_rooty()
            hovered = left <= pointer_x < left + card.winfo_width() and top <= pointer_y < top + card.winfo_height()
            background = HEADER if hovered else FIELD
            card.configure(bg=background, highlightbackground=GOLD if hovered else "#6f5c3e")
            for widget in widgets[1:]:
                widget.configure(bg=background)
        except tk.TclError:
            pass

    def _short_job_text(self, member):
        language = self.language()
        job = JOB_SHORT_LABELS.get(language, JOB_SHORT_LABELS["EN"]).get(member.get("job"), "?")
        sub_job = SUB_JOB_SHORT_LABELS.get(language, SUB_JOB_SHORT_LABELS["EN"]).get(member.get("sub_job"), "?")
        return f"{job} · {sub_job}"

    def _member_location_text(self, member):
        state = member.get("state") or {}
        if state.get("map_id") and isinstance(state.get("x"), int) and isinstance(state.get("y"), int):
            return f"{self._localized_map_name(state['map_id'])}  {state['x']}:{state['y']}"
        return self.texts()["no_location"]

    def _member_location_parts(self, member):
        state = member.get("state") or {}
        if state.get("map_id") and isinstance(state.get("x"), int) and isinstance(state.get("y"), int):
            return self._localized_map_name(state["map_id"]), f"{state['x']}:{state['y']}"
        return self.texts()["no_location"], ""

    def _cancel_member_marquee(self, member_id):
        self.member_marquee_states.pop(member_id, None)

    def _cancel_member_marquees(self):
        self.member_marquee_states.clear()
        if self.member_marquee_job:
            try:
                self.root.after_cancel(self.member_marquee_job)
            except (tk.TclError, ValueError):
                pass
            self.member_marquee_job = None

    def _start_member_marquee(self, member_id):
        self._cancel_member_marquee(member_id)
        widgets = self.member_row_widgets.get(member_id)
        if not widgets:
            return
        canvas = widgets["map_canvas"]
        item = widgets["map_item"]
        try:
            canvas.coords(item, 0, 12)
        except tk.TclError:
            return
        self.member_marquee_states[member_id] = {
            "canvas": canvas,
            "item": item,
            "x": 0,
            "phase": "initial_pause",
            "resume_at": time.monotonic() + 1.3,
        }
        self._ensure_member_marquee_tick()

    def _ensure_member_marquee_tick(self):
        if self.member_marquee_job is not None or not self.member_marquee_states:
            return
        try:
            self.member_marquee_job = self.root.after(45, self._tick_member_marquees)
        except tk.TclError:
            self.member_marquee_job = None

    def _tick_member_marquees(self):
        self.member_marquee_job = None
        now = time.monotonic()
        for member_id, state in tuple(self.member_marquee_states.items()):
            widgets = self.member_row_widgets.get(member_id)
            canvas = state["canvas"]
            item = state["item"]
            if not widgets or widgets.get("map_canvas") is not canvas:
                self.member_marquee_states.pop(member_id, None)
                continue
            try:
                if not canvas.winfo_exists():
                    self.member_marquee_states.pop(member_id, None)
                    continue
                if not canvas.winfo_ismapped():
                    continue
                bounds = canvas.bbox(item)
                viewport = canvas.winfo_width()
                if not bounds or viewport <= 1:
                    continue
                text_width = bounds[2] - bounds[0]
                if text_width <= viewport:
                    canvas.coords(item, 0, 12)
                    self.member_marquee_states.pop(member_id, None)
                    continue
                if now < state["resume_at"]:
                    continue
                if state["phase"] == "end_pause":
                    state.update(x=0, phase="initial_pause", resume_at=now + 1.3)
                    canvas.coords(item, 0, 12)
                    continue
                end_x = viewport - text_width
                state["x"] = max(end_x, state["x"] - 1)
                canvas.coords(item, state["x"], 12)
                if state["x"] <= end_x:
                    state.update(phase="end_pause", resume_at=now + 1.1)
            except tk.TclError:
                self.member_marquee_states.pop(member_id, None)
        self._ensure_member_marquee_tick()

    def _update_member_row(self, member_id):
        widgets = self.member_row_widgets.get(member_id)
        member = self.members.get(member_id)
        if not widgets or not member:
            return
        try:
            connected = bool(member.get("connected"))
            color = "#72e6a4" if connected else "#9b8b78"
            map_text, coordinate = self._member_location_parts(member)
            widgets["indicator"].configure(text="●" if connected else "○", fg=color)
            widgets["coordinate"].configure(text=coordinate, fg="#d8b15a")
            widgets["map_canvas"].itemconfigure(widgets["map_item"], fill=color)
            if widgets.get("map_text") != map_text:
                widgets["map_text"] = map_text
                widgets["map_canvas"].itemconfigure(widgets["map_item"], text=map_text)
                widgets["map_canvas"].coords(widgets["map_item"], 0, 12)
                self._start_member_marquee(member_id)
        except tk.TclError:
            self._cancel_member_marquee(member_id)
            self.member_row_widgets.pop(member_id, None)

    def _start_session_log(self):
        self.session_logs.clear()
        self.recent_chat_records.clear()
        self.rendered_chat_lines.clear()
        self.log_visible = False
        self.tracking_preferences.clear()
        self.save_config()
        self._render_session_log()

    def _initialize_member_tracking(self):
        own_id = self.party_client.member_id
        current_ids = {
            member_id for member_id in self.members
            if member_id and member_id != own_id
        }
        # The current room snapshot is the source of truth. Preferences left by a
        # previous room/member incarnation must never replace current members.
        for member_id in list(self.tracking_preferences):
            if member_id not in current_ids:
                self.tracking_preferences.pop(member_id, None)
        for member_id, member in self.members.items():
            if member_id == own_id:
                continue
            preferences = self.tracking_preferences.setdefault(
                member_id, {"position": True, "buff": self._default_buff_tracking(member)},
            )
            if member.get("job") in NON_BUFF_SHARING_JOBS:
                preferences["buff"] = False
        self.save_config()

    def _clear_session_log(self):
        self.session_logs.clear()
        self.recent_chat_records.clear()
        self.rendered_chat_lines.clear()
        self.safety_notice_pending = False
        self.log_visible = False
        panel = self.log_panel
        if panel and self._window_exists(self.settings_window):
            try:
                panel.pack_forget()
                window = self.settings_window
                rect = wp.bounds(self.client_rect())
                target_width = 460
                current_width = window.winfo_width()
                x, y = window.winfo_x() + max(0, current_width - target_width), window.winfo_y()
                if rect:
                    left, top, right, bottom = rect
                    target_width = min(target_width, max(320, right - left - 24))
                    x = max(left, min(x, right - target_width))
                    y = max(top, min(y, bottom - window.winfo_height()))
                    window._party_offset = wp.relative(self.client_rect(), x, y)
                window.geometry(f"{target_width}x{window.winfo_height()}+{x}+{y}")
            except tk.TclError:
                pass
        self._render_session_log()

    def _append_session_log(self, key, **values):
        template = self.texts().get(key, key)
        try:
            message = template.format(**values)
        except (KeyError, ValueError):
            message = template
        style = LOG_STYLE_BY_KEY.get(key, "chat")
        marker = f"{LOG_MARKER_PREFIX}{style}]]" if style != "chat" else ""
        self.session_logs.append(f"{marker}[{time.strftime('%H:%M:%S')}] {message}")
        del self.session_logs[:-200]
        self._notify_timeline_event()
        self._render_session_log()

    def _append_safety_notice(self, timestamp=None):
        if any(line.startswith(SAFETY_NOTICE_MARKER) for line in self.session_logs):
            return
        timestamp = timestamp or time.strftime("%H:%M:%S")
        self.session_logs.append(
            f"{SAFETY_NOTICE_MARKER}[{timestamp}] {self.texts()['chat_safety_notice']}"
        )
        del self.session_logs[:-200]
        self._render_session_log()

    def _append_chat_record(self, record):
        try:
            timestamp = time.strftime("%H:%M:%S", time.localtime(float(record.get("timestamp", time.time()))))
        except (TypeError, ValueError, OverflowError, OSError):
            timestamp = time.strftime("%H:%M:%S")
        name = str(record.get("name", "?"))[:64]
        message = str(record.get("message", ""))[:200]
        message_id = str(record.get("id", ""))
        if not message_id:
            return
        stored_record = dict(record)
        stored_record.update({"name": name, "message": message})
        self.recent_chat_records.append(stored_record)
        del self.recent_chat_records[:-20]
        self.session_logs.append(f"{CHAT_MARKER_PREFIX}{message_id}]] [{timestamp}] {name}: {message}")
        del self.session_logs[:-200]
        is_own_message = str(record.get("member_id", "")) == str(self.party_client.member_id or "")
        self._notify_timeline_event(play_sound=not is_own_message)
        self._render_session_log()

    def _timeline_lines(self, count=None):
        lines = self.session_logs[-count:] if count else self.session_logs
        return [self._format_timeline_line(line)[0] for line in lines]

    def _format_timeline_line(self, line):
        style = "chat"
        if line.startswith(CHAT_MARKER_PREFIX):
            marker_end = line.find("]]", len(CHAT_MARKER_PREFIX))
            if marker_end >= 0:
                line = line[marker_end + 2:].lstrip()
        elif line.startswith(SAFETY_NOTICE_MARKER):
            line = line[len(SAFETY_NOTICE_MARKER):]
            style = "notice"
        elif line.startswith(LOG_MARKER_PREFIX):
            marker_end = line.find("]]", len(LOG_MARKER_PREFIX))
            if marker_end >= 0:
                candidate = line[len(LOG_MARKER_PREFIX):marker_end]
                if candidate in LOG_COLORS:
                    style = candidate
                line = line[marker_end + 2:]
        if not self.chat_timestamps_enabled:
            line = re.sub(r"^\[\d{2}:\d{2}:\d{2}\]\s*", "", line)
        return line, style

    def _notify_timeline_event(self, play_sound=True):
        if play_sound and self.chat_sound_enabled:
            self._play_chat_sound()
        self._sync_chat_overlay()

    def _play_chat_sound(self):
        sound_path = RESOURCE_DIR / "assets" / "chat.mp3"
        if not sound_path.is_file():
            return
        volume = self.chat_sound_volume

        def play():
            with self.chat_sound_lock:
                try:
                    send = ctypes.windll.winmm.mciSendStringW
                    send("close godinavi_chat", None, 0, None)
                    send(f'open "{sound_path}" type mpegvideo alias godinavi_chat', None, 0, None)
                    send(f"setaudio godinavi_chat volume to {volume * 10}", None, 0, None)
                    send("play godinavi_chat from 0", None, 0, None)
                except (AttributeError, OSError):
                    return

        threading.Thread(target=play, name="godinavi-chat-sound", daemon=True).start()

    def _save_chat_volume(self, _event=None):
        if self.chat_volume_scale:
            self.chat_sound_volume = int(self.chat_volume_scale.get())
            self.config["party_chat_sound_volume"] = self.chat_sound_volume
            self.save_config()
            self._play_chat_sound()

    def _show_chat_settings_menu(self, button):
        texts = self.texts()
        menu = tk.Menu(self.root, tearoff=False, bg=FIELD, fg=TEXT,
                       activebackground=HEADER, activeforeground="#fff4d2")
        status = lambda enabled: "ON" if enabled else "OFF"
        menu.add_command(label=f"{texts['chat_sound']} : {status(self.chat_sound_enabled)}", command=self._toggle_chat_sound)
        menu.add_command(label=f"{texts['chat_time']} : {status(self.chat_timestamps_enabled)}", command=self._toggle_chat_timestamps)
        menu.add_command(label=f"{texts['chat_overlay']} : {status(self.chat_overlay_enabled)}", command=self.toggle_chat_overlay)
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def _toggle_chat_sound(self):
        self.chat_sound_enabled = not self.chat_sound_enabled
        self.config["party_chat_sound_enabled"] = self.chat_sound_enabled
        self.save_config()
        if self.chat_volume_scale and self.chat_volume_scale.winfo_exists():
            if self.chat_sound_enabled:
                self.chat_volume_scale.pack(side="left", padx=(2, 4), before=self.chat_volume_scale.master.winfo_children()[-1])
                self._play_chat_sound()
            else:
                self.chat_volume_scale.pack_forget()

    def _toggle_chat_timestamps(self):
        self.chat_timestamps_enabled = not self.chat_timestamps_enabled
        self.config["party_chat_timestamps_enabled"] = self.chat_timestamps_enabled
        self.save_config()
        self._render_session_log()

    def _send_chat_message(self):
        variable = getattr(self, "chat_var", None)
        if not variable:
            return
        if self._submit_chat_text(variable.get()):
            variable.set("")

    def _restore_server_session_logs(self, records, show_safety_notice=False):
        if not isinstance(records, list):
            return
        key_by_event = {
            "room_created": "log_room_created",
            "joined": "log_joined",
            "left": "log_left",
            "removed": "log_removed",
            "banned": "log_banned",
            "transferred": "log_transferred",
            "profile_updated": "log_profile_updated",
            "disconnected": "log_disconnected",
            "reconnected": "log_reconnected",
        }
        restored = []
        notice_timestamp = time.strftime("%H:%M:%S")
        for record in records:
            if isinstance(record, dict) and record.get("event") == "room_created":
                try:
                    notice_timestamp = time.strftime(
                        "%H:%M:%S", time.localtime(float(record.get("timestamp", 0)))
                    )
                except (ValueError, TypeError, OverflowError, OSError):
                    pass
                break
        if show_safety_notice:
            restored.append(
                f"{SAFETY_NOTICE_MARKER}[{notice_timestamp}] {self.texts()['chat_safety_notice']}"
            )
        for record in records[-200:]:
            if not isinstance(record, dict):
                continue
            if record.get("event") == "chat":
                try:
                    timestamp = time.strftime("%H:%M:%S", time.localtime(float(record.get("timestamp", 0))))
                except (ValueError, TypeError, OverflowError, OSError):
                    continue
                restored.append(f"[{timestamp}] {str(record.get('name', '?'))[:64]}: {str(record.get('message', ''))[:200]}")
                continue
            key = key_by_event.get(record.get("event"))
            template = self.texts().get(key or "")
            if not template:
                continue
            name = str(record.get("name", "?"))[:64]
            if record.get("event") == "room_created":
                values = {"room_id": name}
            elif record.get("event") == "profile_updated":
                values = {"old": str(record.get("old_name", "?"))[:64], "new": name}
            else:
                values = {"name": name}
            try:
                message = template.format(**values)
                timestamp = time.strftime("%H:%M:%S", time.localtime(float(record.get("timestamp", 0))))
            except (KeyError, ValueError, TypeError, OverflowError, OSError):
                continue
            style = LOG_STYLE_BY_KEY.get(key, "chat")
            marker = f"{LOG_MARKER_PREFIX}{style}]]" if style != "chat" else ""
            restored.append(f"{marker}[{timestamp}] {message}")
        self.session_logs[:] = restored
        self._render_session_log()

    def _render_session_log(self):
        widget = self.log_text
        if not widget:
            return
        try:
            if not widget.winfo_exists():
                return
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            self.rendered_chat_lines.clear()
            records_by_id = {str(item.get("id", "")): item for item in self.recent_chat_records}
            for style, color in LOG_COLORS.items():
                widget.tag_configure(style, foreground=color)
            if self.session_logs:
                for index, raw_line in enumerate(self.session_logs):
                    if raw_line.startswith(CHAT_MARKER_PREFIX):
                        marker_end = raw_line.find("]]", len(CHAT_MARKER_PREFIX))
                        message_id = raw_line[len(CHAT_MARKER_PREFIX):marker_end] if marker_end >= 0 else ""
                        if message_id in records_by_id:
                            self.rendered_chat_lines[index + 1] = records_by_id[message_id]
                    line, style = self._format_timeline_line(raw_line)
                    if index:
                        widget.insert("end", "\n")
                    widget.insert("end", line, style)
            else:
                widget.insert("end", self.texts()["no_log"])
            widget.configure(state="disabled")
            widget.see("end")
        except tk.TclError:
            return
        finally:
            self._sync_chat_overlay()

    def toggle_chat_overlay(self):
        if self.chat_overlay_enabled and self.chat_overlay_input_active:
            self._cancel_chat_overlay_input()
        self.chat_overlay_enabled = not self.chat_overlay_enabled
        self.config["party_chat_overlay_enabled"] = self.chat_overlay_enabled
        self.save_config()
        self._sync_chat_overlay()

    def chat_overlay_action_text(self):
        base = self.texts()["log_chat"]
        return f"{base} Overlay: {'ON' if self.chat_overlay_enabled else 'OFF'}"

    def _ensure_chat_overlay(self):
        if self._window_exists(self.chat_overlay_window):
            return True
        rect = wp.chat.reference(self.client_rect())
        if not rect:
            # Do not create the overlay at an arbitrary monitor coordinate
            # before the Godius client rectangle is available.
            return False
        window = tk.Toplevel(self.root)
        self.chat_overlay_window = window
        window.overrideredirect(True)
        window.configure(bg="#17130f")
        width = max(240, int(self.config.get("party_chat_overlay_width", 360)))
        height = max(100, int(self.config.get("party_chat_overlay_height", 170)))
        left, top, right, bottom = rect
        limit = wp.chat.bounds(rect)
        width = min(width, max(240, limit[2] - limit[0]))
        height = min(height, max(100, limit[3] - limit[1]))
        saved_offset_x = self.config.get("party_chat_overlay_offset_x")
        saved_offset_y = self.config.get("party_chat_overlay_offset_y")
        legacy_position = self.config.pop("party_chat_overlay_position", None)
        if saved_offset_x is None or saved_offset_y is None:
            if isinstance(legacy_position, (list, tuple)) and len(legacy_position) == 2:
                saved_offset_x = int(legacy_position[0]) - left
                saved_offset_y = int(legacy_position[1]) - top
            else:
                saved_offset_x = 24
                saved_offset_y = 24
        x, y = wp.chat.fit(rect, left+int(saved_offset_x), top+int(saved_offset_y), width, height)
        offset_x, offset_y = x-left, y-top
        window._party_offset = (offset_x, offset_y)
        self.config["party_chat_overlay_offset_x"] = offset_x
        self.config["party_chat_overlay_offset_y"] = offset_y
        if legacy_position is not None or offset_x != saved_offset_x or offset_y != saved_offset_y:
            self.save_config()
        window.geometry(f"{width}x{height}+{int(x)}+{int(y)}")
        window.attributes("-alpha", max(0.5, min(1.0, float(self.config.get("party_chat_overlay_opacity", .85)))))
        header = tk.Frame(window, bg=HEADER, height=30, cursor="arrow")
        header.pack(side="top", fill="x")
        header.pack_propagate(False)
        title = tk.Label(
            header, text=f"::  {self.texts()['log_chat']}", bg=HEADER, fg=TEXT,
            anchor="w", padx=8, cursor="arrow",
        )
        title.pack(side="left", fill="both", expand=True)
        self.chat_overlay_header = header
        control_style = {
            "bg": HEADER, "fg": TEXT, "activebackground": FIELD, "activeforeground": "#fff4d2",
            "relief": "flat", "bd": 0, "padx": 5, "pady": 1, "font": ("Noto Sans", 8, "bold"),
        }
        minus_button = tk.Button(header, text="−", command=lambda: self._adjust_chat_overlay_font(-0.1), **control_style)
        minus_button.pack(side="left", padx=(1, 0), pady=3)
        plus_button = tk.Button(header, text="+", command=lambda: self._adjust_chat_overlay_font(0.1), **control_style)
        plus_button.pack(side="left", padx=(1, 0), pady=3)
        lock_button = tk.Button(header, command=self._toggle_chat_overlay_lock, **control_style)
        lock_button.configure(font=("Segoe UI Symbol", 8))
        lock_button.pack(side="right", padx=(2, 4), pady=3)
        self.chat_overlay_minus_button = minus_button
        self.chat_overlay_plus_button = plus_button
        self.chat_overlay_lock_button = lock_button
        footer = tk.Frame(window, bg="#17130f", height=30)
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)
        chat_button = tk.Button(
            footer, text="💬", command=self._toggle_chat_overlay_input,
            bg="#17130f", fg=TEXT, activebackground=FIELD, activeforeground="#fff4d2",
            disabledforeground="#6f6658", relief="flat", bd=0, padx=7, pady=1,
            font=("Segoe UI Emoji", 9), cursor="hand2",
        )
        chat_button.pack(side="left", fill="y", padx=(2, 0))
        input_frame = tk.Frame(footer, bg="#17130f")
        input_var = tk.StringVar()
        input_entry = tk.Entry(
            input_frame, textvariable=input_var, bg=FIELD, fg=TEXT, insertbackground=TEXT,
            relief="flat", bd=0, font=(current_font_family(), 9),
        )
        input_entry.pack(fill="both", expand=True, padx=(4, 5), pady=3)
        input_entry.bind("<Return>", self._send_chat_overlay_message)
        input_entry.bind("<Escape>", lambda _event: self._cancel_chat_overlay_input())
        self.chat_overlay_chat_button = chat_button
        self.chat_overlay_input_frame = input_frame
        self.chat_overlay_input_entry = input_entry
        self.chat_overlay_input_var = input_var
        label = tk.Text(
            window, bg="#17130f", fg=LOG_COLORS["chat"], wrap="word", state="disabled",
            relief="flat", bd=0, padx=8, pady=6,
            font=(current_font_family(), self._chat_overlay_font_size()), cursor="arrow",
        )
        label.pack(fill="both", expand=True)
        self.chat_overlay_label = label
        grip = tk.Label(window, text="◢", bg="#17130f", fg=GOLD, cursor="sizing")
        self.chat_overlay_grip = grip
        for drag_widget in (header, title):
            drag_widget.bind("<ButtonPress-1>", self._chat_overlay_drag_start)
            drag_widget.bind("<B1-Motion>", self._chat_overlay_drag)
            drag_widget.bind("<ButtonRelease-1>", lambda _event: self._save_chat_overlay_geometry())
        grip.bind("<ButtonPress-1>", self._chat_overlay_resize_start)
        grip.bind("<B1-Motion>", self._chat_overlay_resize)
        grip.bind("<ButtonRelease-1>", lambda _event: self._save_chat_overlay_geometry())
        for widget in (window, label, header):
            widget.bind("<MouseWheel>", self._chat_overlay_wheel)
        self._apply_chat_overlay_lock_state(save=False)
        make_noactivate_toolwindow(window)
        return True

    def _sync_chat_overlay(self):
        should_show = self.joined and self.chat_overlay_enabled and not self.owner_overlays_suspended
        if not should_show:
            if self.chat_overlay_input_active:
                self._cancel_chat_overlay_input()
            if self._window_exists(self.chat_overlay_window):
                self.chat_overlay_window.withdraw()
            return
        if not self._ensure_chat_overlay():
            return
        raw_lines = self.session_logs
        widget = self.chat_overlay_label
        try:
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            for style, color in LOG_COLORS.items():
                widget.tag_configure(style, foreground=color)
            if raw_lines:
                for index, raw_line in enumerate(raw_lines):
                    line, style = self._format_timeline_line(raw_line)
                    if index:
                        widget.insert("end", "\n")
                    widget.insert("end", line, style)
            else:
                widget.insert("end", self.texts()["no_log"], "chat")
            widget.configure(state="disabled")
            widget.see("end")
        except tk.TclError:
            return
        owner = self.owner_hwnd()
        if owner:
            attach_above(self.chat_overlay_window, owner, self.chat_overlay_window.winfo_x(), self.chat_overlay_window.winfo_y())
        else:
            self.chat_overlay_window.deiconify()

    def _chat_overlay_font_size(self):
        return max(9, min(14, round(9 * self.chat_overlay_font_scale)))

    def _toggle_chat_overlay_input(self):
        if not self.chat_overlay_locked:
            return
        if self.chat_overlay_input_active:
            self._cancel_chat_overlay_input()
            return
        if not self._window_exists(self.chat_overlay_window):
            return
        self.chat_overlay_input_active = True
        self.chat_overlay_input_frame.pack(side="left", fill="both", expand=True)
        make_activatable_toolwindow(self.chat_overlay_window)
        self.chat_overlay_window.deiconify()
        self.chat_overlay_window.lift()
        self.chat_overlay_window.after_idle(self.chat_overlay_input_entry.focus_force)

    def _cancel_chat_overlay_input(self, clear=True):
        if not self.chat_overlay_input_active:
            return "break"
        self.chat_overlay_input_active = False
        if clear and self.chat_overlay_input_var is not None:
            self.chat_overlay_input_var.set("")
        if self.chat_overlay_input_frame and self._window_exists(self.chat_overlay_input_frame):
            self.chat_overlay_input_frame.pack_forget()
        if self._window_exists(self.chat_overlay_window):
            make_noactivate_toolwindow(self.chat_overlay_window)
            owner = self.owner_hwnd()
            if owner:
                attach_above(
                    self.chat_overlay_window, owner,
                    self.chat_overlay_window.winfo_x(), self.chat_overlay_window.winfo_y(),
                )
                focus_native_window(owner)
        return "break"

    def _submit_chat_text(self, raw_message):
        message = " ".join(str(raw_message).replace("\r", " ").replace("\n", " ").split()).strip()
        if not message or not self._ensure_chat_consent():
            return False
        return bool(self.party_client.send({"type": "chat_message", "message": message[:200]}))

    def _ensure_chat_consent(self):
        if int(self.config.get("party_chat_consent_version", 0) or 0) >= CHAT_CONSENT_VERSION:
            return True
        texts = self.texts()
        accepted = self._confirm(
            texts["chat_consent_title"], texts["chat_consent_notice"],
            confirm_text=texts["chat_consent_accept"], cancel_text=texts["chat_consent_decline"],
            width=620, height=460, font_size=9,
        )
        if accepted:
            self.config["party_chat_consent_version"] = CHAT_CONSENT_VERSION
            self.save_config()
        return accepted

    def _show_chat_report_menu(self, event):
        try:
            line_number = int(self.log_text.index(f"@{event.x},{event.y}").split(".")[0])
        except (AttributeError, tk.TclError, ValueError):
            return "break"
        record = self.rendered_chat_lines.get(line_number)
        if not record or str(record.get("member_id", "")) == str(self.party_client.member_id or ""):
            return "break"
        menu = tk.Menu(self.root, tearoff=False, bg=FIELD, fg=TEXT,
                       activebackground=HEADER, activeforeground="#fff4d2")
        menu.add_command(label=self.texts()["chat_report"], command=lambda: self._confirm_chat_report(record))
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    def _confirm_chat_report(self, target):
        texts = self.texts()
        if not self._confirm(
            texts["chat_report_title"], texts["chat_report_notice"],
            confirm_text=texts["chat_report_send"], cancel_text=texts["cancel"],
            width=620, height=510, font_size=9,
        ):
            return
        target_id = str(target.get("id", ""))
        records = []
        for record in self.recent_chat_records:
            records.append(dict(record))
            if str(record.get("id", "")) == target_id:
                break
        if target_id and records:
            self.party_client.send({
                "type": "chat_report", "target_message_id": target_id,
                "reason": "", "messages": records[-20:],
            })

    def _send_chat_overlay_message(self, _event=None):
        if self.chat_overlay_input_var is not None and self._submit_chat_text(self.chat_overlay_input_var.get()):
            self._cancel_chat_overlay_input(clear=True)
        return "break"

    def _adjust_chat_overlay_font(self, delta):
        self.chat_overlay_font_scale = max(1.0, min(1.5, round(self.chat_overlay_font_scale + delta, 1)))
        self.config["party_chat_overlay_font_scale"] = self.chat_overlay_font_scale
        self.save_config()
        if self._window_exists(self.chat_overlay_label):
            self.chat_overlay_label.configure(font=(current_font_family(), self._chat_overlay_font_size()))
        self._apply_chat_overlay_lock_state(save=False)

    def _toggle_chat_overlay_lock(self):
        if self.chat_overlay_input_active:
            self._cancel_chat_overlay_input()
        self.chat_overlay_locked = not self.chat_overlay_locked
        self._apply_chat_overlay_lock_state(save=True)

    def _apply_chat_overlay_lock_state(self, save=False):
        if self.chat_overlay_lock_button and self._window_exists(self.chat_overlay_lock_button):
            self.chat_overlay_lock_button.configure(text="🔒" if self.chat_overlay_locked else "🔓")
        if self.chat_overlay_minus_button and self._window_exists(self.chat_overlay_minus_button):
            self.chat_overlay_minus_button.configure(
                state="disabled" if self.chat_overlay_font_scale <= 1.0 else "normal"
            )
        if self.chat_overlay_plus_button and self._window_exists(self.chat_overlay_plus_button):
            self.chat_overlay_plus_button.configure(
                state="disabled" if self.chat_overlay_font_scale >= 1.5 else "normal"
            )
        if self.chat_overlay_chat_button and self._window_exists(self.chat_overlay_chat_button):
            self.chat_overlay_chat_button.configure(
                state="normal" if self.chat_overlay_locked else "disabled",
                cursor="hand2" if self.chat_overlay_locked else "arrow",
            )
        if self.chat_overlay_grip and self._window_exists(self.chat_overlay_grip):
            if self.chat_overlay_locked:
                self.chat_overlay_grip.place_forget()
            else:
                self.chat_overlay_grip.place(relx=1, rely=1, anchor="se")
        if save:
            self.config["party_chat_overlay_locked"] = self.chat_overlay_locked
            if self.chat_overlay_locked:
                self._save_chat_overlay_geometry()
            self.save_config()

    def _chat_overlay_drag_start(self, event):
        if self.chat_overlay_locked:
            return
        self._chat_drag = (event.x_root, event.y_root, self.chat_overlay_window.winfo_x(), self.chat_overlay_window.winfo_y())

    def _chat_overlay_drag(self, event):
        if self.chat_overlay_locked or not getattr(self, "_chat_drag", None):
            return
        sx, sy, x, y = self._chat_drag
        target_x, target_y = x + event.x_root - sx, y + event.y_root - sy
        rect = wp.chat.reference(self.client_rect())
        if rect:
            left, top, right, bottom = wp.chat.bounds(rect)
            target_x = max(left, min(target_x, right - self.chat_overlay_window.winfo_width()))
            target_y = max(top, min(target_y, bottom - self.chat_overlay_window.winfo_height()))
            self.chat_overlay_window._party_offset = (target_x - rect[0], target_y - rect[1])
        self.chat_overlay_window.geometry(f"+{target_x}+{target_y}")

    def _chat_overlay_resize_start(self, event):
        if self.chat_overlay_locked:
            return
        self._chat_resize = (event.x_root, event.y_root, self.chat_overlay_window.winfo_width(), self.chat_overlay_window.winfo_height())

    def _chat_overlay_resize(self, event):
        if self.chat_overlay_locked or not getattr(self, "_chat_resize", None):
            return
        sx, sy, width, height = self._chat_resize
        target_width = max(240, width + event.x_root - sx)
        target_height = max(100, height + event.y_root - sy)
        rect = wp.chat.bounds(self.client_rect())
        if rect:
            target_width = min(target_width, rect[2] - self.chat_overlay_window.winfo_x())
            target_height = min(target_height, rect[3] - self.chat_overlay_window.winfo_y())
        self.chat_overlay_window.geometry(f"{target_width}x{target_height}")

    def _chat_overlay_wheel(self, event):
        if self.chat_overlay_locked:
            try:
                self.chat_overlay_label.yview_scroll(-3 if event.delta > 0 else 3, "units")
            except tk.TclError:
                pass
            return "break"
        opacity = float(self.chat_overlay_window.attributes("-alpha"))
        opacity = max(.5, min(1.0, opacity + (.05 if event.delta > 0 else -.05)))
        self.chat_overlay_window.attributes("-alpha", opacity)
        self.config["party_chat_overlay_opacity"] = opacity
        self.save_config()
        return "break"

    def _save_chat_overlay_geometry(self):
        if not self._window_exists(self.chat_overlay_window):
            return
        window = self.chat_overlay_window
        rect = wp.chat.reference(self.client_rect())
        if rect:
            window._party_offset = (window.winfo_x() - rect[0], window.winfo_y() - rect[1])
        offset = getattr(window, "_party_offset", None)
        if offset:
            self.config["party_chat_overlay_offset_x"] = int(offset[0])
            self.config["party_chat_overlay_offset_y"] = int(offset[1])
        self.config.pop("party_chat_overlay_position", None)
        self.config["party_chat_overlay_width"] = window.winfo_width()
        self.config["party_chat_overlay_height"] = window.winfo_height()
        self.save_config()

    def _scroll_session_log(self, event):
        widget = self.log_text
        if widget and event.delta:
            try:
                widget.yview_scroll(-3 if event.delta > 0 else 3, "units")
            except tk.TclError:
                pass
        return "break"

    def _scroll_session_log_page(self, direction):
        widget = self.log_text
        if widget:
            try:
                widget.yview_scroll(direction, "pages")
            except tk.TclError:
                pass
        return "break"

    def _toggle_log_panel(self, main_panel):
        panel = self.log_panel
        window = self.settings_window
        if not panel or not self._window_exists(window):
            return
        try:
            window.update_idletasks()
            current_width = window.winfo_width()
            current_height = window.winfo_height()
            current_x, current_y = window.winfo_x(), window.winfo_y()
            self.log_visible = not self.log_visible
            if self.log_visible:
                panel.pack(side="left", fill="both", before=main_panel)
                target_width = 750
            else:
                panel.pack_forget()
                target_width = 460
            self._sync_chat_overlay()
            window.update_idletasks()
            rect = wp.bounds(self.client_rect())
            # Keep the party member panel anchored and grow/collapse the log toward the left.
            target_x = current_x - (target_width - current_width)
            if rect:
                left, top, right, bottom = rect
                target_width = min(target_width, max(320, right - left - 24))
                target_x = current_x - (target_width - current_width)
                current_x = max(left, min(target_x, right - target_width))
                current_y = max(top, min(current_y, bottom - current_height))
                window._party_offset = wp.relative(self.client_rect(), current_x, current_y)
            else:
                current_x = max(0, target_x)
            window.geometry(f"{target_width}x{current_height}+{current_x}+{current_y}")
        except tk.TclError:
            return

    def _tracked_buff_members(self):
        if not self.joined:
            return []
        own_id = self.party_client.member_id
        tracked = []
        for member in self.members.values():
            member_id = member.get("member_id")
            if member_id == own_id or member.get("job") in NON_BUFF_SHARING_JOBS:
                continue
            preferences = self.tracking_preferences.get(member_id, {})
            if preferences.get("buff", self._default_buff_tracking(member)):
                tracked.append(member)
        tracked.sort(key=lambda item: (item.get("role") != "leader", item.get("display_name", "")))
        return tracked

    def update_local_buff_presence(self, buff_key):
        self.local_buff_presence = buff_key if buff_key in {"fire", "ice"} else None
        self._send_local_buff_presence()

    def _send_local_buff_presence(self, force=False):
        if not self.joined or not shares_buff_status(self._saved_profile().get("job")):
            return
        if not force and self.local_buff_presence == self.last_sent_buff_presence:
            return
        payload = {
            "type": "buff_state", "present": self.local_buff_presence is not None,
            "buff": self.local_buff_presence,
        }
        if self.party_client.send(payload):
            self.last_sent_buff_presence = self.local_buff_presence

    def _initialize_remote_buff_timers(self):
        self.remote_buff_timers.clear()
        if not self.personal_buff_timer_visible:
            return
        own_id = self.party_client.member_id
        for member_id, member in self.members.items():
            state = member.get("state") or {}
            buff = state.get("buff") if state.get("buff_present") else None
            if member_id != own_id and buff in {"fire", "ice"}:
                self._update_remote_buff_timer(member_id, buff)

    def _update_remote_buff_timer(self, member_id, buff_key):
        if member_id == self.party_client.member_id:
            return
        if not self.personal_buff_timer_visible or buff_key not in {"fire", "ice"}:
            self.remote_buff_timers.pop(member_id, None)
            return
        duration = self.personal_buff_durations.get(buff_key, 598)
        self.remote_buff_timers[member_id] = {
            "buff": buff_key, "end_time": time.monotonic() + duration,
        }

    def _start_current_remote_buff_timer(self, member_id):
        member = self.members.get(member_id) or {}
        state = member.get("state") or {}
        buff_key = state.get("buff") if state.get("buff_present") else None
        if buff_key in {"fire", "ice"}:
            self._update_remote_buff_timer(member_id, buff_key)

    def _tick_remote_buff_timers(self):
        try:
            now = time.monotonic()
            self._restart_active_expired_buff_timers(now)
            self._update_buff_bar_countdowns(now)
            self.root.after(500, self._tick_remote_buff_timers)
        except tk.TclError:
            return

    def _restart_active_expired_buff_timers(self, now):
        for member_id, timer in list(self.remote_buff_timers.items()):
            if timer.get("end_time", 0) > now:
                continue
            member = self.members.get(member_id) or {}
            state = member.get("state") or {}
            buff_key = state.get("buff") if state.get("buff_present") else None
            if self.personal_buff_timer_visible and buff_key in {"fire", "ice"}:
                duration = self.personal_buff_durations.get(buff_key, 598)
                self.remote_buff_timers[member_id] = {
                    "buff": buff_key,
                    "end_time": now + duration,
                }
            else:
                self.remote_buff_timers.pop(member_id, None)

    def _update_buff_bar_countdowns(self, now=None):
        now = time.monotonic() if now is None else now
        for member_id, items in list(self.buff_timer_canvas_items.items()):
            canvas, shadow_item, text_item = items
            timer = self.remote_buff_timers.get(member_id)
            remaining = max(0, int(timer.get("end_time", 0) - now + 0.999)) if timer else 0
            label = str(remaining) if timer and remaining > 0 else ""
            try:
                canvas.itemconfigure(shadow_item, text=label)
                canvas.itemconfigure(text_item, text=label)
            except tk.TclError:
                self.buff_timer_canvas_items.pop(member_id, None)

    def open_personal_buff_timer(self):
        if self._show_existing(self.personal_timer_window):
            return
        texts = self.texts()
        window, _content, body, close = self._create_dialog(
            texts["personal_buff_timer"], 440, 420, show_header_close=False, modal=False,
        )
        self.personal_timer_window = window
        self._configure_form_style(window)
        body.configure(style="Party.TFrame")
        footer = tk.Frame(body, bg=BG)
        footer.pack(side="bottom", fill="x", padx=18, pady=(6, 14))
        form = ttk.Frame(body, style="Party.TFrame", padding=(18, 14, 18, 0))
        form.pack(side="top", fill="both", expand=True)
        form.columnconfigure(0, weight=1)
        fire_var = tk.StringVar(value=str(self.personal_buff_durations["fire"]))
        ice_var = tk.StringVar(value=str(self.personal_buff_durations["ice"]))
        show_var = tk.BooleanVar(value=self.personal_buff_timer_visible)
        self._add_field(form, 0, texts["fire_crystal"], fire_var, texts["count_seconds"])
        self._add_field(form, 3, texts["ice_crystal"], ice_var, texts["count_seconds"])
        tk.Checkbutton(
            form, text=texts["timer_display"], variable=show_var, bg=BG, fg=TEXT,
            activebackground=BG, activeforeground="#fff4d2", selectcolor=FIELD,
            font=(current_font_family(), 9, "bold"), anchor="w",
        ).grid(row=6, column=0, sticky="w", pady=(5, 12))

        def save_and_close():
            try:
                fire_seconds, ice_seconds = int(fire_var.get()), int(ice_var.get())
            except ValueError:
                self._alert(texts["personal_buff_timer"], texts["invalid_seconds"])
                return
            if not 1 <= fire_seconds <= 3600 or not 1 <= ice_seconds <= 3600:
                self._alert(texts["personal_buff_timer"], texts["invalid_seconds"])
                return
            self.personal_buff_durations = {"fire": fire_seconds, "ice": ice_seconds}
            was_visible = self.personal_buff_timer_visible
            self.personal_buff_timer_visible = bool(show_var.get())
            self.config["party_personal_buff_timer"] = {
                "fire_seconds": fire_seconds, "ice_seconds": ice_seconds,
                "show_timer": self.personal_buff_timer_visible,
            }
            self.save_config()
            if self.personal_buff_timer_visible and not was_visible:
                self._initialize_remote_buff_timers()
            elif not self.personal_buff_timer_visible:
                self.remote_buff_timers.clear()
            self._refresh_buff_bar()
            close()

        self._button(footer, texts["close"], save_and_close).pack(side="right")
        tk.Label(
            footer, text=texts["timer_caution"], bg=BG, fg="#d8b15a", justify="left",
            wraplength=285, anchor="w", font=(current_font_family(), 8),
        ).pack(side="left", fill="x", expand=True, padx=(0, 10))
        window.bind("<Return>", lambda _event: save_and_close())

    def _ensure_buff_bar_window(self):
        if self._window_exists(self.buff_bar_window):
            return self.buff_bar_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg="#17130f")
        window.withdraw()
        window._party_dragging = False
        window._party_offset = None
        self.buff_bar_window = window
        make_noactivate_toolwindow(window)
        return window

    def _refresh_buff_bar(self):
        # Member/state events may arrive while the user is dragging. Rebuilding the
        # canvases then would lose the release event and let owner-follow snap it back.
        if self.buff_bar_drag_origin and self._window_exists(self.buff_bar_window):
            return
        members = self._tracked_buff_members()
        if self.buff_bar_adjusting:
            members = list(members[:7])
            while len(members) < 7:
                slot = len(members) + 1
                members.append({
                    "member_id": f"preview-{slot}", "display_name": f"SLOT {slot}",
                    "job": "전사", "color": "#ffe3a1", "state": {}, "placeholder": True,
                })
        if not members:
            if self._window_exists(self.buff_bar_window):
                self.buff_bar_window.withdraw()
            self._hide_buff_bar_lock()
            return
        window = self._ensure_buff_bar_window()
        was_visible = bool(window.winfo_viewable())
        previous_position = (window.winfo_x(), window.winfo_y()) if was_visible else None
        previous_offset = getattr(window, "_party_offset", None) if was_visible else None
        for child in window.winfo_children():
            child.destroy()
        window.configure(bg=GOLD if self.buff_bar_adjusting else "#17130f")
        window.attributes("-alpha", self.buff_bar_opacity / 100.0)
        card_holder = tk.Frame(window, bg="#17130f")
        card_holder.pack(side="top", fill="both", expand=True)
        self.buff_bar_images.clear()
        self.buff_timer_canvas_items.clear()
        scale = self.buff_bar_scale
        # Keep visual dimensions proportional all the way down to the supported
        # 50% scale. Larger hard minimums create a dead zone when growing again.
        card_width = max(46, round(92 * scale))
        tag_height = max(13, round(25 * scale))
        blank_height = max(43, round(86 * scale))
        card_height = tag_height + blank_height
        blank_path = RESOURCE_DIR / "assets" / "icons" / "godinavi" / "blank.jpg"
        fire_path = RESOURCE_DIR / "assets" / "buff_timer" / "fire_display.png"
        ice_path = RESOURCE_DIR / "assets" / "buff_timer" / "ice_display.png"
        try:
            with Image.open(blank_path) as source:
                background = ImageTk.PhotoImage(source.convert("RGB").resize(
                    (card_width, blank_height), Image.Resampling.LANCZOS,
                ))
            icon_size = max(19, round(38 * scale))
            icons = {}
            for key, path in (("fire", fire_path), ("ice", ice_path)):
                with Image.open(path) as source:
                    icons[key] = ImageTk.PhotoImage(source.convert("RGBA").resize(
                        (icon_size, icon_size), Image.Resampling.LANCZOS,
                    ))
        except OSError:
            return
        self.buff_bar_images.extend((background, icons["fire"], icons["ice"]))
        for member in members:
            card = tk.Canvas(
                card_holder, bg="#17130f", width=card_width, height=card_height,
                highlightthickness=0, bd=0, cursor="arrow",
            )
            card.pack(side="left", padx=0, pady=0)
            card.create_rectangle(1, 1, card_width - 2, tag_height - 1, fill=HEADER, outline=GOLD, width=1)
            card.create_text(
                card_width // 2, tag_height // 2,
                text=member.get("display_name", "?"), fill=member.get("color", TEXT),
                font=(current_font_family(), max(7, round(9 * scale)), "bold"), anchor="center",
            )
            card.create_image(0, tag_height, image=background, anchor="nw")
            state = member.get("state") or {}
            active = state.get("buff") if state.get("buff_present") else None
            keys = (active,) if active in icons else (("fire", "ice") if member.get("placeholder") else ())
            gap = max(3, round(4 * scale))
            total_width = len(keys) * icon_size + max(0, len(keys) - 1) * gap
            start_x = (card_width - total_width) // 2 + icon_size // 2
            icon_y = tag_height + round(blank_height * 0.43)
            for index, key in enumerate(keys):
                card.create_image(start_x + index * (icon_size + gap), icon_y, image=icons[key], anchor="center")
            timer = self.remote_buff_timers.get(member.get("member_id"))
            if self.personal_buff_timer_visible and timer and timer.get("buff") == active:
                remaining = max(0, int(timer.get("end_time", 0) - time.monotonic() + 0.999))
                timer_y = card_height - max(5, round(8 * scale))
                timer_font = ("Consolas", max(17, round(23 * scale)), "bold")
                shadow_item = card.create_text(
                    card_width // 2 + 1, timer_y + 1, text=str(remaining),
                    fill="#18120c", font=timer_font, anchor="s",
                )
                text_item = card.create_text(
                    card_width // 2, timer_y, text=str(remaining),
                    fill="#ffffff", font=timer_font, anchor="s",
                )
                self.buff_timer_canvas_items[member.get("member_id")] = (card, shadow_item, text_item)
            card.bind("<MouseWheel>", self._adjust_buff_bar_opacity)
        window.bind("<MouseWheel>", self._adjust_buff_bar_opacity)
        window.update_idletasks()
        rect = wp.party_buff.reference(self.client_rect())
        width, height = window.winfo_reqwidth(), window.winfo_reqheight()
        if rect and isinstance(previous_offset, (list, tuple)) and len(previous_offset) == 2:
            left, top, _right, _bottom = rect
            x, y = left + int(previous_offset[0]), top + int(previous_offset[1])
        elif previous_position:
            x, y = previous_position
        elif rect:
            left, top, right, _bottom = rect
            saved_x = self.config.get("party_buff_bar_offset_x")
            saved_y = self.config.get("party_buff_bar_offset_y")
            x = left + int(saved_x) if saved_x is not None else left + max(0, (right - left - width) // 2)
            y = top + int(saved_y) if saved_y is not None else top + 14
        else:
            x, y = 100, 100
        if rect:
            left, top, right, bottom = rect
            x, y = wp.party_buff.fit(rect, x, y, width, height)
            window._party_offset = (x - left, y - top)
        window.geometry(f"{width}x{height}+{x}+{y}")
        if self.owner_overlays_suspended:
            window.withdraw()
            return
        owner = self.owner_hwnd()
        if owner:
            # Tk applies geometry asynchronously. Reading winfo_x/y here can
            # briefly return 0,0 during startup and overwrite the restored
            # position when the native owner attachment moves the window.
            attach_above(window, owner, int(x), int(y))
        else:
            window.deiconify()
        if self.buff_bar_adjusting:
            self._show_buff_edit_chrome()

    def toggle_buff_bar_adjustment(self):
        self.buff_bar_adjusting = not self.buff_bar_adjusting
        if self.buff_bar_adjusting:
            self._refresh_buff_bar()
            self.message_callback(self.texts()["party_buff_adjusting"], 3200)
        else:
            self.buff_bar_drag_origin = None
            self.buff_bar_resize_origin = None
            if self._window_exists(self.buff_bar_window):
                self.buff_bar_window._party_dragging = False
            self._hide_buff_edit_chrome()
            self.config["party_buff_bar_scale"] = self.buff_bar_scale
            self.config["party_buff_bar_opacity_percent"] = self.buff_bar_opacity
            self.save_config()
            self._refresh_buff_bar()
            self.message_callback(self.texts()["party_buff_saved"], 2200)
        return self.buff_bar_adjusting

    def _begin_buff_bar_drag(self, event):
        if not self.buff_bar_adjusting or not self._window_exists(self.buff_bar_window):
            return
        self.buff_bar_window._party_dragging = True
        try:
            event.widget.grab_set()
        except tk.TclError:
            pass
        self.buff_bar_drag_origin = (
            event.x_root, event.y_root, self.buff_bar_window.winfo_x(), self.buff_bar_window.winfo_y(),
        )

    def _drag_buff_bar(self, event):
        if not self.buff_bar_adjusting or not self.buff_bar_drag_origin:
            return
        start_x, start_y, origin_x, origin_y = self.buff_bar_drag_origin
        x, y = origin_x + event.x_root - start_x, origin_y + event.y_root - start_y
        rect = wp.party_buff.reference(self.client_rect())
        if rect:
            left, top, right, bottom = wp.party_buff.bounds(rect)
            x = max(left, min(x, right - self.buff_bar_window.winfo_width()))
            y = max(top, min(y, bottom - self.buff_bar_window.winfo_height()))
        self.buff_bar_window.geometry(f"+{round(x)}+{round(y)}")
        if rect:
            self.buff_bar_window._party_offset = (round(x - rect[0]), round(y - rect[1]))
        self._position_buff_edit_chrome()

    def _end_buff_bar_drag(self, _event):
        if not self.buff_bar_drag_origin:
            return
        self.buff_bar_drag_origin = None
        try:
            _event.widget.grab_release()
        except tk.TclError:
            pass
        if self._window_exists(self.buff_bar_window):
            self.buff_bar_window._party_dragging = False
        self._save_buff_bar_position()

    def _adjust_buff_bar_opacity(self, event):
        if not self.buff_bar_adjusting or not event.delta:
            return None
        self.buff_bar_opacity = max(50, min(100, self.buff_bar_opacity + (5 if event.delta > 0 else -5)))
        self.config["party_buff_bar_opacity_percent"] = self.buff_bar_opacity
        if self._window_exists(self.buff_bar_window):
            self.buff_bar_window.attributes("-alpha", self.buff_bar_opacity / 100.0)
        return "break"

    def _begin_buff_bar_resize(self, event):
        if not self.buff_bar_adjusting or not self._window_exists(self.buff_bar_window):
            return
        self.buff_bar_window._party_dragging = True
        self.buff_bar_resize_origin = (
            event.x_root, event.y_root, self.buff_bar_scale,
            self.buff_bar_window.winfo_x(), self.buff_bar_window.winfo_y(),
            self.buff_bar_window.winfo_width(), self.buff_bar_window.winfo_height(),
        )
        try:
            event.widget.grab_set_global()
        except tk.TclError:
            try:
                event.widget.grab_set()
            except tk.TclError:
                pass

    def _drag_buff_bar_resize(self, event):
        if not self.buff_bar_resize_origin:
            return
        start_x, start_y, start_scale, window_x, window_y, start_width, start_height = self.buff_bar_resize_origin
        dx, dy = event.x_root - start_x, event.y_root - start_y
        horizontal_ratio = (start_width + dx) / max(1, start_width)
        vertical_ratio = (start_height + dy) / max(1, start_height)
        ratio = (horizontal_ratio + vertical_ratio) / 2.0
        pending_scale = max(0.5, min(2.0, round(start_scale * ratio, 2)))
        if abs(pending_scale - self.buff_bar_scale) < 0.01:
            return
        self.buff_bar_scale = pending_scale
        self.config["party_buff_bar_scale"] = self.buff_bar_scale
        self._refresh_buff_bar()

    def _end_buff_bar_resize(self, event):
        if not self.buff_bar_resize_origin:
            return
        try:
            event.widget.grab_release()
        except tk.TclError:
            pass
        self.buff_bar_resize_origin = None
        if self._window_exists(self.buff_bar_window):
            self.buff_bar_window._party_dragging = False
        self.config["party_buff_bar_scale"] = self.buff_bar_scale
        self._position_buff_edit_chrome()
        self._save_buff_bar_position()

    def _save_buff_bar_position(self):
        if not self._window_exists(self.buff_bar_window):
            return
        rect = wp.party_buff.reference(self.client_rect())
        if rect:
            self.config["party_buff_bar_offset_x"] = self.buff_bar_window.winfo_x() - rect[0]
            self.config["party_buff_bar_offset_y"] = self.buff_bar_window.winfo_y() - rect[1]
            self.buff_bar_window._party_offset = (
                self.config["party_buff_bar_offset_x"], self.config["party_buff_bar_offset_y"],
            )
        self.save_config()

    def _ensure_buff_bar_lock(self):
        if self._window_exists(self.buff_bar_lock_window):
            return self.buff_bar_lock_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg=GOLD)
        tk.Button(
            window, text="🔓", command=self.toggle_buff_bar_adjustment,
            bg=FIELD, fg="#fff1c9", activebackground=HEADER, activeforeground="#ffffff",
            relief="flat", bd=0, highlightthickness=0, cursor="hand2", font=("Segoe UI Emoji", 12),
        ).pack(fill="both", expand=True, padx=1, pady=1)
        window.withdraw()
        make_noactivate_toolwindow(window)
        self.buff_bar_lock_window = window
        return window

    def _ensure_buff_bar_header(self):
        if self._window_exists(self.buff_bar_header_window):
            return self.buff_bar_header_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        label = tk.Label(
            window, text=self.texts()["party_buff_opacity"], bg=HEADER, fg="#fff1c9",
            anchor="w", padx=8, pady=4, cursor="fleur", font=(current_font_family(), 8, "bold"),
        )
        label.pack(fill="both", expand=True, padx=1, pady=1)
        label.bind("<ButtonPress-1>", self._begin_buff_bar_drag)
        label.bind("<B1-Motion>", self._drag_buff_bar)
        label.bind("<ButtonRelease-1>", self._end_buff_bar_drag)
        label.bind("<MouseWheel>", self._adjust_buff_bar_opacity)
        window.withdraw()
        make_noactivate_toolwindow(window)
        self.buff_bar_header_window = window
        return window

    def _ensure_buff_bar_grip(self):
        if self._window_exists(self.buff_bar_grip_window):
            return self.buff_bar_grip_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg=GOLD)
        grip = tk.Canvas(
            window, width=16, height=16, bg=HEADER, highlightthickness=1,
            highlightbackground=GOLD, cursor="size_nw_se",
        )
        grip.pack(fill="both", expand=True)
        grip.create_line(4, 14, 14, 4, fill="#fff1c9", width=1)
        grip.create_line(9, 14, 14, 9, fill="#fff1c9", width=1)
        grip.bind("<ButtonPress-1>", self._begin_buff_bar_resize)
        grip.bind("<B1-Motion>", self._drag_buff_bar_resize)
        grip.bind("<ButtonRelease-1>", self._end_buff_bar_resize)
        grip.bind("<MouseWheel>", self._adjust_buff_bar_opacity)
        window.withdraw()
        make_noactivate_toolwindow(window)
        self.buff_bar_grip_window = window
        return window

    def _show_buff_edit_chrome(self):
        windows = (self._ensure_buff_bar_header(), self._ensure_buff_bar_grip(), self._ensure_buff_bar_lock())
        self._position_buff_edit_chrome()
        owner = self.owner_hwnd()
        for window in windows:
            window.deiconify()
            if owner:
                attach_above(window, owner, window.winfo_x(), window.winfo_y())

    def _position_buff_edit_chrome(self):
        bar = self.buff_bar_window
        if not self._window_exists(bar):
            return
        header = self._ensure_buff_bar_header()
        grip = self._ensure_buff_bar_grip()
        header_height = 28
        x, y, width, height = bar.winfo_x(), bar.winfo_y(), bar.winfo_width(), bar.winfo_height()
        rect = wp.party_buff.bounds(self.client_rect())
        header_y = y - header_height - 4
        if rect and header_y < rect[1]:
            header_y = y + height + 4
        header.geometry(f"{max(80, width)}x{header_height}+{x}+{header_y}")
        grip.update_idletasks()
        grip_width, grip_height = grip.winfo_reqwidth(), grip.winfo_reqheight()
        grip.geometry(f"+{x + width - grip_width}+{y + height - grip_height}")
        self._position_buff_bar_lock()

    def _hide_buff_edit_chrome(self):
        for window in (self.buff_bar_header_window, self.buff_bar_grip_window, self.buff_bar_lock_window):
            if self._window_exists(window):
                window.withdraw()

    def _show_buff_bar_lock(self):
        lock = self._ensure_buff_bar_lock()
        self._position_buff_bar_lock()
        lock.deiconify()
        owner = self.owner_hwnd()
        if owner:
            attach_above(lock, owner, lock.winfo_x(), lock.winfo_y())

    def _position_buff_bar_lock(self):
        if not self._window_exists(self.buff_bar_window) or not self._window_exists(self.buff_bar_lock_window):
            return
        self.buff_bar_lock_window.update_idletasks()
        x = self.buff_bar_window.winfo_x() + self.buff_bar_window.winfo_width() + 6
        y = self.buff_bar_window.winfo_y()
        rect = wp.party_buff.bounds(self.client_rect())
        if rect:
            left, top, right, bottom = rect
            lock_width = self.buff_bar_lock_window.winfo_reqwidth()
            lock_height = self.buff_bar_lock_window.winfo_reqheight()
            if x + lock_width > right:
                x = self.buff_bar_window.winfo_x() - lock_width - 6
            x = max(left, min(x, right - lock_width))
            y = max(top, min(y, bottom - lock_height))
        self.buff_bar_lock_window.geometry(f"+{x}+{y}")

    def _hide_buff_bar_lock(self):
        if self._window_exists(self.buff_bar_lock_window):
            self.buff_bar_lock_window.withdraw()

    def _localized_map_name(self, map_id):
        if self.map_engine:
            record = next((item for item in self.map_engine.maps if str(item.get("id", "")) == str(map_id)), None)
            if record:
                return self.map_engine.preferred_map_name(record, self.language()) or str(map_id)
        return str(map_id)

    def _job_label(self, value):
        return JOB_LABELS.get(self.language(), JOB_LABELS["EN"]).get(value, value)

    def _sub_job_label(self, value):
        return SUB_JOB_LABELS.get(self.language(), SUB_JOB_LABELS["EN"]).get(value, value)

    def _canonical_job(self, label):
        labels = JOB_LABELS.get(self.language(), JOB_LABELS["EN"])
        return next((key for key, value in labels.items() if value == label), JOBS[0])

    def _canonical_sub_job(self, label):
        labels = SUB_JOB_LABELS.get(self.language(), SUB_JOB_LABELS["EN"])
        return next((key for key, value in labels.items() if value == label), SUB_JOBS[0])

    def _localized_error(self, error):
        texts = self.texts()
        key_by_message = {
            "입력값을 확인해 주세요.": "input_error",
            "잠시 후 다시 시도해 주세요.": "retry_later",
            "현재 생성 가능한 파티룸이 모두 사용 중입니다.": "rooms_full",
            "파티룸 ID를 확인해 주세요.": "invalid_room",
            "파티 서버에 연결할 수 없습니다.": "server_unreachable",
            "파티 서버 요청에 실패했습니다.": "request_failed",
        }
        return texts.get(key_by_message.get(str(error), ""), str(error))

    def _remember_session(self, result, role):
        self.config["party_session"] = {
            "role": role, "room_id": str(result["room_id"]),
            "member_id": str(result["member_id"]), "member_token": str(result["member_token"]),
            "started_at": time.time(),
        }
        self.save_config()

    def _forget_session(self):
        changed = self.config.pop("party_session", None) is not None
        changed = self.config.pop("party_leader_session", None) is not None or changed
        color_preferences = getattr(self, "member_color_preferences", None)
        if color_preferences:
            color_preferences.clear()
            self.session_color_assignments.clear()
            changed = True
        if changed:
            self.save_config()

    def _restore_session(self):
        session = self.config.get("party_session") or self.config.get("party_leader_session")
        if not isinstance(session, dict) or session.get("role") not in {"leader", "member"}:
            return
        if self.party_client.resume_session(session):
            key = "restoring" if session.get("role") == "leader" else "restoring_member"
            self.center_message_callback(self.texts()[key], 2400)
            self.root.after_idle(self._sync_chat_overlay)
        else:
            self._forget_session()

    def follow_owner(self, client_rect, owner_hwnd):
        if not client_rect or not owner_hwnd:
            return
        left, top, _right, _bottom = client_rect
        for window in (
            self.join_window, self.create_window, self.room_window, self.settings_window,
            self.personal_timer_window,
            self.profile_window, self.ban_window,
            self.buff_bar_window,
            self.chat_overlay_window,
            *tuple(self.notice_windows),
        ):
            if not window or not window.winfo_exists() or not window.winfo_viewable():
                continue
            if not getattr(window, "_party_dragging", False):
                offset = getattr(window, "_party_offset", None)
                if offset:
                    policy = (wp.chat if window is self.chat_overlay_window else
                              wp.party_buff if window is self.buff_bar_window else wp.modal)
                    anchor = policy.reference(client_rect)
                    x, y = policy.fit(client_rect, anchor[0]+offset[0], anchor[1]+offset[1],
                                      window.winfo_width(), window.winfo_height())
                    if (x, y) != (window.winfo_x(), window.winfo_y()):
                        window.geometry(f"+{x}+{y}")
        if self.buff_bar_adjusting:
            self._position_buff_edit_chrome()

    def set_owner_overlays_available(self, available):
        """Hide owner-bound overlays while the Godius window is unavailable."""
        overlay_windows = (
            self.buff_bar_window,
            self.buff_bar_header_window,
            self.buff_bar_grip_window,
            self.buff_bar_lock_window,
            self.chat_overlay_window,
        )
        if not available:
            if self.owner_overlays_suspended:
                return
            self.owner_overlays_suspended = True
            for window in overlay_windows:
                if self._window_exists(window) and window.winfo_viewable():
                    window.withdraw()
            return

        if not self.owner_overlays_suspended:
            return
        self.owner_overlays_suspended = False
        self._sync_chat_overlay()
        self._refresh_buff_bar()

    def _show_existing(self, window):
        if not self._window_exists(window):
            return False
        owner = self.owner_hwnd()
        if owner:
            show_interactive_above_owner(window, owner)
        return True

    def _message_parent(self):
        """Return only a live Tk window; destroyed dialog references raise TclError."""
        for window in (
            getattr(self, "personal_timer_window", None), self.settings_window, self.room_window,
            self.join_window, self.create_window,
        ):
            if self._window_exists(window):
                return window
        return self.root

    @staticmethod
    def _window_exists(window):
        if not window:
            return False
        try:
            return bool(window.winfo_exists())
        except tk.TclError:
            return False

    def _confirm(self, title, message, show_header_close=True, confirm_text=None, cancel_text=None,
                 width=440, height=235, font_size=10):
        texts = self.texts()
        window, _content, body, close = self._create_dialog(
            title, width, height, show_header_close=show_header_close,
        )
        self._track_follow_window(window)
        body.configure(style="Party.TFrame", padding=18)
        result = {"value": False}
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(side="bottom", anchor="e")

        message_area = tk.Frame(body, bg=BG)
        message_area.pack(side="top", fill="both", expand=True)
        message_canvas = tk.Canvas(message_area, bg=BG, highlightthickness=0, bd=0)
        message_canvas.pack(side="left", fill="both", expand=True)
        message_label = tk.Label(
            message_canvas, text=message, bg=BG, fg="#f1e5c7", justify="left", anchor="nw",
            font=(current_font_family(), font_size), padx=8, pady=12,
        )
        message_item = message_canvas.create_window(0, 0, anchor="nw", window=message_label)

        def finish(value):
            result["value"] = value
            close()

        self._button(buttons, confirm_text or texts["confirm"], lambda: finish(True)).pack(side="left", padx=(0, 6))
        self._button(buttons, cancel_text or texts["cancel"], lambda: finish(False)).pack(side="left")

        # _create_dialog may clamp the requested width to the attached game
        # window. Measure against that real width, then grow vertically to the
        # actual requested text height instead of guessing a fixed size.
        window.update_idletasks()
        actual_width = max(320, window.winfo_width())
        message_width = max(260, actual_width - 54)
        message_label.configure(wraplength=message_width)
        message_canvas.itemconfigure(message_item, width=message_width + 16)
        window.update_idletasks()
        desired_height = (
            40 + message_label.winfo_reqheight() + buttons.winfo_reqheight() + 36 + 2
        )
        rect = wp.bounds(self.client_rect())
        max_height = (rect[3] - rect[1] - 24) if rect else (window.winfo_screenheight() - 48)
        target_height = min(max(height, desired_height), max_height)
        if target_height != window.winfo_height():
            x = window.winfo_x()
            y = window.winfo_y()
            if rect:
                y = max(rect[1], min(y, rect[3] - target_height))
            else:
                y = max(0, min(y, window.winfo_screenheight() - target_height))
            window.geometry(f"{actual_width}x{target_height}+{x}+{y}")
        window.update_idletasks()
        message_canvas.configure(scrollregion=message_canvas.bbox("all"))
        if desired_height > max_height:
            scrollbar = tk.Scrollbar(message_area, orient="vertical", command=message_canvas.yview)
            scrollbar.pack(side="right", fill="y")
            message_canvas.configure(yscrollcommand=scrollbar.set)
            message_canvas.bind(
                "<MouseWheel>",
                lambda event: message_canvas.yview_scroll(-3 if event.delta > 0 else 3, "units"),
            )
        window.bind("<Return>", lambda _event: finish(True))
        window.bind("<Escape>", lambda _event: finish(False))
        window.wait_window()
        return result["value"]

    def _alert(self, title, message):
        texts = self.texts()
        window, _content, body, close = self._create_dialog(title or texts["warning"], 420, 220)
        self._track_follow_window(window)
        body.configure(style="Party.TFrame", padding=18)
        tk.Label(
            body, text=message, bg=BG, fg="#f1e5c7", justify="left", anchor="w",
            wraplength=370, font=(current_font_family(), 10), padx=8, pady=18,
        ).pack(fill="both", expand=True)
        self._button(body, texts["confirm"], close).pack(side="bottom", anchor="e")
        window.bind("<Return>", lambda _event: close())
        window.bind("<Escape>", lambda _event: close())
        window.wait_window()

    def show_entry_notices(self, latest_version=None):
        self.show_experimental_notice()
        self.show_outdated_notice(latest_version)

    def show_experimental_notice(self):
        if not self.config.get("party_experimental_notice_hidden", False):
            self._show_dismissible_notice(
                self.texts()["experimental_title"],
                self.texts()["experimental_notice"],
                self.texts()["experimental_hide"],
                "party_experimental_notice_hidden",
                True,
                520,
                500,
            )

    def show_outdated_notice(self, latest_version=None, force=False):
        latest_version = str(latest_version or "").strip()
        if (
            latest_version
            and (force or self.config.get("party_outdated_notice_hidden_version") != latest_version)
        ):
            self._show_dismissible_notice(
                self.texts()["outdated_title"],
                self.texts()["outdated_notice"],
                self.texts()["outdated_hide"],
                None if force else "party_outdated_notice_hidden_version",
                latest_version,
                500,
                390,
            )

    def _show_dismissible_notice(self, title, message, checkbox_text, config_key, hidden_value, width, height):
        window, _content, body, close = self._create_dialog(
            title, width, height, show_header_close=False,
        )
        self._track_follow_window(window)

        self._configure_form_style(window)
        body.configure(style="Party.TFrame")
        footer = tk.Frame(body, bg=BG)
        footer.pack(side="bottom", fill="x", padx=20, pady=(10, 18))
        dismissed = tk.BooleanVar(value=False)
        tk.Checkbutton(
            footer, text=checkbox_text, variable=dismissed, bg=BG, fg="#d8b15a",
            activebackground=BG, activeforeground="#ffe3a1", selectcolor=FIELD,
            font=(current_font_family(), 9), cursor="hand2", highlightthickness=0, bd=0,
        ).pack(side="left")

        def finish():
            if dismissed.get() and config_key:
                self.config[config_key] = hidden_value
                self.save_config()
            close()

        close_button = self._button(footer, self.texts()["close"], finish)
        close_button.configure(pady=9)
        close_button.pack(side="right")
        message_area = tk.Frame(body, bg=BG)
        message_area.pack(side="top", fill="both", expand=True, padx=20, pady=(18, 6))
        message_canvas = tk.Canvas(message_area, bg=BG, highlightthickness=0, bd=0)
        message_canvas.pack(side="left", fill="both", expand=True)
        message_label = tk.Label(
            message_canvas, text=message, bg=BG, fg="#f1e5c7", justify="left", anchor="nw",
            font=(current_font_family(), 9),
        )
        message_item = message_canvas.create_window(0, 0, anchor="nw", window=message_label)

        # Bundled fonts can have a taller line box than the platform font that
        # was used when these dialogs had fixed heights. Measure the rendered
        # text and grow the modal when possible; otherwise keep the footer
        # visible and make only the message body scrollable.
        window.update_idletasks()
        actual_width = max(320, window.winfo_width())
        message_width = max(260, actual_width - 54)
        message_label.configure(wraplength=message_width)
        message_canvas.itemconfigure(message_item, width=message_width)
        window.update_idletasks()
        desired_height = 40 + message_label.winfo_reqheight() + footer.winfo_reqheight() + 66
        rect = wp.bounds(self.client_rect())
        max_height = (rect[3] - rect[1] - 24) if rect else (window.winfo_screenheight() - 48)
        target_height = min(max(height, desired_height), max_height)
        if target_height != window.winfo_height():
            x, y = window.winfo_x(), window.winfo_y()
            if rect:
                y = max(rect[1], min(y, rect[3] - target_height))
            else:
                y = max(0, min(y, window.winfo_screenheight() - target_height))
            window.geometry(f"{actual_width}x{target_height}+{x}+{y}")
        window.update_idletasks()
        message_canvas.configure(scrollregion=message_canvas.bbox("all"))
        if desired_height > max_height:
            scrollbar = tk.Scrollbar(message_area, orient="vertical", command=message_canvas.yview)
            scrollbar.pack(side="right", fill="y")
            message_canvas.configure(yscrollcommand=scrollbar.set)
            message_canvas.bind(
                "<MouseWheel>",
                lambda event: message_canvas.yview_scroll(-3 if event.delta > 0 else 3, "units"),
            )
        window.bind("<Return>", lambda _event: finish())
        window.bind("<Escape>", lambda _event: finish())
        window.wait_window()

    def _track_follow_window(self, window):
        if window not in self.notice_windows:
            self.notice_windows.append(window)

        def forget_notice(event):
            if event.widget is window:
                try:
                    self.notice_windows.remove(window)
                except ValueError:
                    pass

        window.bind("<Destroy>", forget_notice, add="+")

    def _button(self, parent, text, command):
        return tk.Button(
            parent, text=text, command=command, bg=FIELD, fg="#f3d68f",
            activebackground=HEADER, activeforeground="#fff4d2", relief="flat", bd=0,
            padx=14, pady=7, font=(current_font_family(), 9, "bold"), cursor="hand2",
        )

    def _save_dialog_position(self, window):
        key = getattr(window, "_party_position_key", None)
        rect = wp.reference(self.client_rect())
        if not key or not rect or not self._window_exists(window):
            return
        try:
            actual_offset_x = window.winfo_x() - rect[0]
            actual_offset_y = window.winfo_y() - rect[1]
            # The session log unfolds to the left. Persist the main room panel's
            # anchor so reopening the normal-width overview does not jump left.
            stored_offset_x = actual_offset_x
            if key == "party_room_overview" and self.log_visible:
                stored_offset_x += max(0, window.winfo_width() - 460)
            self.config[f"{key}_offset_x"] = stored_offset_x
            self.config[f"{key}_offset_y"] = actual_offset_y
            window._party_offset = (actual_offset_x, actual_offset_y)
            self.save_config()
        except tk.TclError:
            pass

    def _create_dialog(self, title, width, height, show_header_close=True, modal=True, position_key=None):
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg=GOLD)
        previous_grab = self.root.grab_current() if modal else None
        if modal:
            window.grab_set()
        content = tk.Frame(window, bg=BG)
        content.pack(fill="both", expand=True, padx=1, pady=1)
        header = tk.Frame(content, bg=HEADER, height=40, cursor="fleur")
        header.pack(fill="x")
        header.pack_propagate(False)
        title_label = tk.Label(
            header, text=title, bg=HEADER, fg="#ffe3a1", font=(current_font_family(), 10, "bold"), padx=12,
        )
        title_label.pack(side="left", fill="y")
        close_button = tk.Button(
            header, text="×", bg=BG, fg=TEXT, activebackground="#6a3028", activeforeground="white",
            relief="flat", bd=0, width=4, font=(current_font_family(), 12, "bold"),
        )
        if show_header_close:
            close_button.pack(side="right", fill="y")
        body = ttk.Frame(content)
        body.pack(fill="both", expand=True)

        def close():
            self._save_dialog_position(window)
            if modal:
                try:
                    window.grab_release()
                except tk.TclError:
                    pass
            window.destroy()
            if modal and previous_grab and self._window_exists(previous_grab):
                try:
                    previous_grab.grab_set()
                except tk.TclError:
                    pass

        close_button.configure(command=close)
        window.protocol("WM_DELETE_WINDOW", close)
        window.bind("<Escape>", lambda _event: close() or "break")
        rect = wp.reference(self.client_rect())
        if rect:
            left, top, right, bottom = rect
            width = min(width, max(320, right - left - 24))
            height = min(height, max(180, bottom - top - 24))
            saved_x = self.config.get(f"{position_key}_offset_x") if position_key else None
            saved_y = self.config.get(f"{position_key}_offset_y") if position_key else None
            if isinstance(saved_x, (int, float)) and isinstance(saved_y, (int, float)):
                x, y = wp.fit(rect, left+round(saved_x), top+round(saved_y), width, height)
            else:
                x = left + max(0, (right - left - width) // 2)
                y = top + max(0, (bottom - top - height) // 2)
        else:
            x = max(0, (window.winfo_screenwidth() - width) // 2)
            y = max(0, (window.winfo_screenheight() - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")
        window._party_offset = (x - rect[0], y - rect[1]) if rect else None
        window._party_position_key = position_key
        window._party_dragging = False

        drag = {"start": None, "origin": None}

        def start_drag(event):
            window._party_dragging = True
            drag["start"] = (event.x_root, event.y_root)
            drag["origin"] = (window.winfo_x(), window.winfo_y())


        def stop_drag(_event):
            window._party_dragging = False
            rect_now = wp.reference(self.client_rect())
            if rect_now:
                window._party_offset = (window.winfo_x() - rect_now[0], window.winfo_y() - rect_now[1])
            self._save_dialog_position(window)

        bind_modal_drag(window, (header, title_label), self.client_rect,
                        on_start=start_drag, on_stop=stop_drag)
        owner = self.owner_hwnd()
        if owner:
            show_interactive_above_owner(window, owner)
        return window, content, body, close
