"""Three-column equipment browser and explicit fitting-room controls."""
import tkinter as tk
import tkinter.font as tkfont
import time
from tkinter import ttk

from PIL import Image, ImageTk

from armor_catalog_store import enhanced_stats, localized_name, localized_field, durability_values, supports_durability_multiplier, supports_enhancement
from catalog_character import CatalogCharacter, comparison_group, HAIR_COLOR_NAMES
from catalog_backgrounds import BACKGROUND_IDS, BACKGROUND_NAMES, scene_layout
from catalog_stats import stat_breakdown, enhanced_value, worn_weight
from modal_window import activate_modal, bind_modal_drag, bind_modal_escape, modal_font_family, place_modal
from godinavi.ui_fonts import current_font_family

BG, PANEL, HEADER = '#17130f', '#2a2118', '#5a4932'
GOLD, TEXT, MUTED, CARD_BG = '#d8b15a', '#f1e5c7', '#bda982', '#211c18'

LABELS = {
    'KR': ('방어구', '무기', '방패', '장신구', '능력치 비교', '비교', '착용 미리보기', '캐릭터',
           '성별 : 남', '성별 : 여', '선택 아이템을\n입기', '헤어스타일', '헤어 색상', '강화', '분류',
           '선택한 장비와 같은 분류만 비교할 수 있습니다.', '캐릭터 자료를 불러올 수 없습니다.', '선택 해제'),
    'JP': ('防具', '武器', '盾', '装飾品', '能力値比較', '比較', '試着プレビュー', 'キャラクター',
           '性別：男', '性別：女', '選択アイテムを\n着る', '髪型', '髪色', '強化', '分類',
           '同じ分類の装備のみ比較できます。', 'キャラクターデータを読み込めません。', '選択解除'),
    'EN': ('Armor', 'Weapons', 'Shields', 'Accessories', 'Stat comparison', 'Compare', 'Fitting room', 'Character',
           'Gender: Male', 'Gender: Female', 'Wear\nselected item', 'Hairstyle', 'Hair color', 'Enhancement', 'Category',
           'Only equipment in the same category can be compared.', 'Character data is unavailable.', 'Clear'),
    'ZH': ('防具', '武器', '盾牌', '飾品', '能力比較', '比較', '試穿預覽', '角色',
           '性別：男', '性別：女', '穿上\n所選裝備', '髮型', '髮色', '強化', '分類',
           '只能比較同類型裝備。', '無法載入角色資料。', '取消選擇'),
}

WORKBENCH_TEXT = {
    'KR': ('초기화', 'Ctrl+왼클릭으로 비교', '선택', '비교'),
    'JP': ('初期化', 'Ctrl＋左クリックで比較', '選択', '比較'),
    'EN': ('Reset', 'Ctrl+left-click to compare', 'Selected', 'Compared'),
    'ZH': ('重設', 'Ctrl＋左鍵點擊比較', '所選', '比較'),
}


class CatalogWorkbench:
    def equipment_text(self, key):
        return {
            'durability': {'KR': '내구', 'JP': '耐久', 'EN': 'Durability', 'ZH': '耐久'},
            'durability_upgrade': {'KR': '내구도 강화', 'JP': '耐久強化', 'EN': 'Durability boost', 'ZH': '耐久強化'},
        }[key][self.language()]

    def tier_text(self, tier):
        if tier == 0:
            return {'KR': '일반', 'JP': '通常', 'EN': 'Normal', 'ZH': '一般'}[self.language()]
        return {'KR': f'{tier}차', 'JP': f'{tier}次', 'EN': f'Tier {tier}', 'ZH': f'{tier}階'}[self.language()]

    def select_equipment_tab(self, index):
        self.category_var.set(('armor', 'weapon', 'shield', 'accessory')[index])
        self.tier_var.set('all')
        self.refresh_list()

    def sync_equipment_tabs(self):
        category = self.category_var.get()
        sort_key = self.sort_choices.get(self.sort_var.get(), 'level_asc')
        order_labels = {
            'KR': ('차수 낮은순', '차수 높은순'), 'JP': ('次数昇順', '次数降順'),
            'EN': ('Tier: low to high', 'Tier: high to low'), 'ZH': ('階級升序', '階級降序'),
        }[self.language()] if category in {'weapon', 'shield'} else (self.texts()['sort_level_asc'], self.texts()['sort_level_desc'])
        if category in {'accessory', 'ring', 'necklace'}:
            order_labels = {'KR': ('기본순', '역순'), 'JP': ('標準順', '逆順'), 'EN': ('Default order', 'Reverse order'), 'ZH': ('預設順序', '反向順序')}[self.language()]
        self.sort_choices = dict(zip((*order_labels, self.texts()['sort_name']), ('level_asc', 'level_desc', 'name')))
        self.sort_combo.configure(values=tuple(self.sort_choices))
        self.sort_var.set(next(label for label, key in self.sort_choices.items() if key == sort_key))
        tab = 1 if category == 'weapon' else 2 if category == 'shield' else 3 if category in {'accessory', 'ring', 'necklace'} else 0
        for index, button in enumerate(self.category_tabs):
            button.configure(bg=HEADER if tab == index else PANEL)
        self.weapon_type_filter.pack_forget()
        self.accessory_filters.pack_forget()
        if tab in {1, 2}:
            self.tier_zero.pack(side='left', before=self.tier_filters.winfo_children()[2])
            self.armor_categories.pack_forget()
            self.gender_filters.pack_forget()
            self.tier_filters.pack(fill='x', before=self.sort_filter_row)
            if tab == 1:
                self.tier_four.pack(side='left')
                self.weapon_type_filter.pack(fill='x', before=self.sort_filter_row)
            else:
                self.tier_four.pack_forget()
        elif tab == 3:
            self.tier_zero.pack_forget()
            self.armor_categories.pack_forget()
            self.gender_filters.pack_forget()
            self.tier_filters.pack(fill='x', before=self.sort_filter_row)
            self.tier_four.pack(side='left')
            self.accessory_filters.pack(fill='x', before=self.sort_filter_row)
        else:
            self.tier_filters.pack_forget()
            self.gender_filters.pack(fill='x', before=self.sort_filter_row)
            self.armor_categories.pack(fill='x', before=self.gender_filters)

    def label(self, index):
        return LABELS[self.language()][index]

    def button(self, parent, text, command, **kwargs):
        return tk.Button(parent, text=text, command=command, bg='#3b3022', fg='#f3d68f',
                         activebackground=HEADER, activeforeground='#fff4d2', disabledforeground='#796b55',
                         relief='flat', bd=0, padx=8, pady=4, cursor='hand2',
                         font=(self.font_family, 9), **kwargs)

    def caption(self, parent, text, size=10, color=TEXT, **kwargs):
        return tk.Label(parent, text=text, bg=parent.cget('bg'), fg=color,
                        font=(self.font_family, size), **kwargs)

    def focus_search_entry(self, _event=None):
        # An override-redirect window in the catalog subprocess may not own
        # native keyboard focus. Only an explicit click requests activation;
        # rendering/filtering must never steal focus from another application.
        from godinavi.window_attachment import make_activatable_toolwindow
        make_activatable_toolwindow(self.window, request_foreground=True)
        self.search_entry.focus_force()

    def build_window(self):
        self.font_family = modal_font_family(self.master, self.language())
        self.title_font = tkfont.Font(root=self.master, family=current_font_family(), size=10, weight='bold')
        self.list_stat_font = tkfont.Font(root=self.master, family=self.font_family, size=9)
        self.card_height = 120
        self.selected_id = getattr(self, 'selected_id', None)
        self.comparison_id = getattr(self, 'comparison_id', None)
        self.comparison_state = getattr(self, 'comparison_state', None)
        self.character = getattr(self, 'character', None) or CatalogCharacter(self.store, self.preferences.get('character'))
        self.character_window = None
        self.displayed_ids.clear()
        self.card_row_count = 0
        self.canvas_controls, self.focused_control = {}, None
        win = tk.Toplevel(self.master)
        self.window, self.built_language = win, self.language()
        win.withdraw()
        win.resizable(False, False)
        win.title(self.texts()['title'])
        win.overrideredirect(True)
        win.configure(bg=GOLD)
        win.protocol('WM_DELETE_WINDOW', self.close)
        bind_modal_escape(win, self.close)
        style = ttk.Style(win)
        style.theme_use('clam')
        style.configure('Armor.TEntry', fieldbackground='#3b3022', foreground=TEXT, insertcolor=TEXT)
        style.configure('Armor.TCombobox', fieldbackground='#3b3022', background=HEADER, foreground=TEXT, arrowcolor=GOLD)
        style.map('Armor.TCombobox', fieldbackground=[('readonly', '#3b3022')], foreground=[('readonly', TEXT)])
        style.configure('Armor.Vertical.TScrollbar', background=HEADER, troughcolor=BG, arrowcolor=GOLD)
        content = tk.Frame(win, bg=BG)
        content.pack(fill='both', expand=True, padx=1, pady=1)
        header = tk.Frame(content, bg=HEADER, height=40)
        header.pack(fill='x')
        header.pack_propagate(False)
        title = self.caption(header, self.texts()['title'], 14, '#ffe09a', padx=12)
        title.pack(side='left', fill='y')
        self.count_label = self.caption(header, '', 9, padx=12)
        self.count_label.pack(side='right', fill='y')
        bind_modal_drag(win, (header, title, self.count_label), lambda: self.bounds, 'armor_catalog')
        footer = tk.Frame(content, bg=PANEL, height=40)
        footer.pack(side='bottom', fill='x', padx=8, pady=(0, 8))
        footer.pack_propagate(False)
        self.button(footer, self.texts()['close'], self.close).pack(side='right', padx=8, pady=4)
        body = tk.Frame(content, bg=BG)
        body.pack(fill='both', expand=True, padx=8, pady=8)
        for column, weight in enumerate((25, 49, 26)):
            body.columnconfigure(column, weight=weight, uniform='panels')
        body.rowconfigure(0, weight=1)
        panels = []
        for column in range(3):
            panel = tk.Frame(body, bg=PANEL, highlightbackground='#5c5044', highlightthickness=1)
            panel.grid(row=0, column=column, sticky='nsew', padx=(0 if column == 0 else 6, 0))
            panel.pack_propagate(False)
            panels.append(panel)
        left, middle, right = panels
        self.search_var = tk.StringVar()
        self.gender_var = tk.StringVar(value=self.preferences['gender'])
        self.category_var = tk.StringVar(value=self.preferences['category'])
        self.tier_var = tk.StringVar(value='all')
        self.weapon_type_var = tk.StringVar(value=self.texts()['all'])
        self.color_var = tk.StringVar(value=self.preferences['color'])
        self.shoe_dye_mode_var = tk.StringVar(value=self.preferences.get('shoe_dye_mode', 'clothing'))
        self.color_choice_var = tk.StringVar()
        filters = tk.Frame(left, bg=PANEL, padx=8, pady=8)
        filters.pack(fill='x')
        search = tk.Frame(filters, bg=PANEL)
        search.pack(fill='x')
        self.search_entry = ttk.Entry(search, textvariable=self.search_var, style='Armor.TEntry', width=12)
        self.search_entry.pack(side='left', fill='x', expand=True)
        self.search_entry.bind('<Button-1>', self.focus_search_entry, add='+')
        self.button(search, self.texts()['search'], self.refresh_list).pack(side='right', padx=(5, 0))
        tabs = tk.Frame(filters, bg=PANEL)
        tabs.pack(fill='x', pady=(8, 5))
        self.category_tabs = []
        for i in range(4):
            tabs.columnconfigure(i, weight=1, uniform='tabs')
            button = self.button(tabs, self.label(i), lambda index=i: self.select_equipment_tab(index),
                                 state='normal', width=1)
            button.grid(row=0, column=i, sticky='ew', padx=1)
            self.category_tabs.append(button)
            if i == 0:
                button.configure(bg=HEADER)
        tabs.bind('<Configure>', lambda e: [button.configure(wraplength=max(30, e.width // 4 - 20))
                                            for button in self.category_tabs])
        categories = tk.Frame(filters, bg=PANEL)
        self.armor_categories = categories
        categories.pack(fill='x')
        self.category_radios = []
        for value in ('armor', 'clothes', 'shoes', 'outfit'):
            radio = self.radio(categories, self.texts()[value], self.category_var, value, self.font_family)
            radio.configure(font=(self.font_family, 8), padx=0)
            self.category_radios.append(radio)
        def arrange_categories(event):
            column = row = occupied = 0
            for radio in self.category_radios:
                width = radio.winfo_reqwidth()
                if column and occupied + width > event.width:
                    row += 1
                    column = occupied = 0
                radio.grid(row=row, column=column, sticky='w')
                occupied += width
                column += 1
        categories.bind('<Configure>', arrange_categories)
        # Establish the initial requested size before the first Configure.
        for column, radio in enumerate(self.category_radios):
            radio.grid(row=0, column=column, sticky='w')
        genders = tk.Frame(filters, bg=PANEL)
        self.gender_filters = genders
        self.tier_filters = tk.Frame(filters, bg=PANEL)
        for value in ('all', '0', '1', '2', '3', '4'):
            text = self.texts()['all'] if value == 'all' else self.tier_text(int(value))
            radio = self.radio(self.tier_filters, text, self.tier_var, value, self.font_family)
            radio.configure(font=(self.font_family, 8), padx=0)
            radio.pack(side='left')
            if value == '4':
                self.tier_four = radio
            if value == '0':
                self.tier_zero = radio
        self.weapon_type_filter = tk.Frame(filters, bg=PANEL)
        self.weapon_type_choices = {self.texts()['all']: 'all'}
        fallback = {'0': ('한손검', '片手剣', 'One-handed sword', '單手劍'),
                    '1': ('양손검', '両手剣', 'Two-handed sword', '雙手劍'),
                    '2': ('도끼', '斧', 'Axe', '斧'), '3': ('도끼', '斧', 'Axe', '斧'),
                    '4': ('둔기', '鈍器', 'Blunt weapon', '鈍器'), '5': ('둔기', '鈍器', 'Blunt weapon', '鈍器'),
                    '7': ('창', '槍', 'Spear', '槍'),
                    '31': ('지팡이', '杖', 'Staff', '法杖'), '54': ('악기', '楽器', 'Instrument', '樂器'),
                    '11': ('화염마법', '炎魔法', 'Fire magic', '火焰魔法'), '19': ('냉동마법', '氷魔法', 'Ice magic', '冰凍魔法')}
        for item in self.items:
            if item['category'] != 'weapon':
                continue
            code = item['weapon_type']
            label = fallback[code][('KR','JP','EN','ZH').index(self.language())] if code in fallback else localized_field(item, 'weapon_type_names', self.locale())
            self.weapon_type_choices[label] = {'2': ('2', '3'), '3': ('2', '3'),
                                               '4': ('4', '5'), '5': ('4', '5')}.get(code, code)
        self.weapon_type_combo = ttk.Combobox(self.weapon_type_filter, textvariable=self.weapon_type_var,
            values=tuple(self.weapon_type_choices), state='readonly', style='Armor.TCombobox')
        self.weapon_type_combo.pack(fill='x', pady=3)
        self.weapon_type_combo.bind('<<ComboboxSelected>>', lambda _: self.refresh_list())
        self.accessory_filters = tk.Frame(filters, bg=PANEL)
        for value in ('accessory', 'ring', 'necklace'):
            self.radio(self.accessory_filters, self.texts()['all'] if value == 'accessory' else self.texts()[value], self.category_var, value, self.font_family).pack(side='left')
        genders.pack(fill='x', pady=3)
        for value in ('all', 'male', 'female'):
            self.radio(genders, self.texts()[value], self.gender_var, value, self.font_family).pack(side='left')
        self.sort_choices = {self.texts()['sort_' + key]: key for key in ('level_asc', 'level_desc', 'name')}
        self.sort_var = tk.StringVar(value=next(label for label, key in self.sort_choices.items() if key == self.preferences['sort']))
        sort_row = tk.Frame(filters, bg=PANEL)
        sort_row.pack(fill='x', pady=3)
        self.sort_filter_row = sort_row
        self.caption(sort_row, self.texts()['sort'], 9, MUTED).pack(side='left')
        combo = ttk.Combobox(sort_row, textvariable=self.sort_var, values=tuple(self.sort_choices),
                             state='readonly', width=16, style='Armor.TCombobox')
        combo.pack(side='right', fill='x', expand=True, padx=(6, 0))
        self.sort_combo = combo
        combo.bind('<<ComboboxSelected>>', lambda _: self.filter_changed())
        self.global_color_frame = tk.Frame(filters, bg=PANEL)
        self.global_color_frame.pack(fill='x', pady=3)
        self.search_var.trace_add('write', lambda *_: self.schedule_refresh())
        list_area = tk.Frame(left, bg=BG)
        list_area.pack(fill='both', expand=True, padx=5, pady=(0, 5))
        self.card_canvas = tk.Canvas(list_area, bg=BG, highlightthickness=0, takefocus=True)
        scroll = ttk.Scrollbar(list_area, orient='vertical', command=self.scrollbar_scroll, style='Armor.Vertical.TScrollbar')
        def viewport_changed(first, last):
            scroll.set(first, last)
            self.schedule_viewport()
        self.card_canvas.configure(yscrollcommand=viewport_changed)
        scroll.pack(side='right', fill='y')
        self.card_canvas.pack(side='left', fill='both', expand=True)
        self.card_canvas.bind('<Configure>', self.resize_viewport)
        self.card_canvas.bind('<MouseWheel>', self.scroll_cards)
        self.card_canvas.bind('<KeyPress-Tab>', self.focus_next_control)
        self.card_canvas.bind('<Shift-KeyPress-Tab>', lambda e: self.focus_next_control(e, -1))
        self.card_canvas.bind('<Return>', self.activate_focused_control)
        self.card_canvas.bind('<space>', self.activate_focused_control)
        self.card_canvas.bind('<FocusOut>', lambda _: self.clear_control_focus())
        self.info_content = middle
        middle.rowconfigure(0, weight=1)
        middle.rowconfigure(1, weight=0)
        middle.columnconfigure(0, weight=1)
        middle.grid_propagate(False)
        self.detail_panel = tk.Frame(middle, bg=PANEL, padx=12, pady=12)
        self.detail_panel.grid(row=0, column=0, sticky='nsew')
        self.compare_panel = tk.Frame(middle, bg=CARD_BG, padx=10, pady=10)
        self.compare_panel.grid(row=1, column=0, sticky='ew')
        preview_header = tk.Frame(right, bg=PANEL)
        preview_header.pack(fill='x', padx=8, pady=8)
        self.caption(preview_header, self.label(6), 10, GOLD).pack(side='left')
        self.background_var = tk.StringVar(value=BACKGROUND_NAMES[self.language()][
            BACKGROUND_IDS.index(self.character.preferences['background'])])
        self.background_combo = ttk.Combobox(preview_header, textvariable=self.background_var,
                                            values=BACKGROUND_NAMES[self.language()], state='readonly',
                                            width=11, style='Armor.TCombobox', font=(self.font_family, -16))
        self.background_combo.pack(side='right')
        self.background_combo.bind('<<ComboboxSelected>>', self.change_background)
        self.preview_area = tk.Frame(right, bg='#151310')
        self.preview_area.pack(fill='both', expand=True, padx=8)
        preview_tools = tk.Frame(self.preview_area, bg='#151310')
        preview_tools.pack(fill='x', padx=6, pady=6)
        self.reset_button = self.button(preview_tools, WORKBENCH_TEXT[self.language()][0], self.reset_character_equipment)
        self.reset_button.pack(side='left')
        self.character_button = self.button(preview_tools, self.label(7), self.show_character_settings)
        self.character_button.pack(side='right')
        worn_panel = tk.Frame(self.preview_area, bg='#151310', height=210, padx=8, pady=8)
        worn_panel.pack(side='bottom', fill='x')
        worn_panel.pack_propagate(False)
        heading = {'KR': '착용 중인 장비', 'JP': '装備中のアイテム', 'EN': 'Worn equipment', 'ZH': '目前裝備'}[self.language()]
        self.center_caption(worn_panel, heading, 15, GOLD, anchor='w').pack(fill='x', pady=(0, 5))
        self.worn_weight_label = self.center_caption(worn_panel, '', 16, GOLD, anchor='w')
        self.worn_weight_label.pack(side='bottom', fill='x', pady=(5, 0))
        self.worn_labels = {}
        for slot in ('body', 'leg', 'weapon', 'shield'):
            label = self.center_caption(worn_panel, '', 15, TEXT, anchor='w', justify='left', width=1)
            label.pack(fill='x')
            label.bind('<Configure>', lambda event, widget=label: widget.configure(wraplength=max(1, event.width - 2)))
            self.worn_labels[slot] = label
        self.character_image = tk.Label(self.preview_area, bg='#151310', fg=MUTED, wraplength=220)
        self.character_image.pack(fill='both', expand=True)
        self.character_image.bind('<Configure>', lambda event: self.render_character())
        controls = tk.Frame(right, bg=PANEL)
        controls.pack(fill='x', padx=8, pady=10)
        controls.columnconfigure(0, weight=1, uniform='wear')
        controls.columnconfigure(1, weight=1, uniform='wear')
        self.gender_button = self.button(controls, '', self.toggle_character_gender, width=1)
        self.gender_button.grid(row=0, column=0, sticky='nsew', padx=(0, 3))
        self.wear_button = self.button(controls, self.label(10), self.wear_selected, width=1)
        self.wear_button.grid(row=0, column=1, sticky='nsew', padx=(3, 0))
        controls.bind('<Configure>', lambda e: [button.configure(wraplength=max(40, e.width // 2 - 22))
                                                for button in (self.gender_button, self.wear_button)])
        self.render_character()

    def build_card(self, item, row, column):
        from godinavi.armor_catalog_ui import CardDrawing, color_index_for_selection, catalog_color_selection
        card = CardDrawing(self.card_canvas, f"card:{item['id']}")
        border = card.create_rectangle(1, 1, 302, 98, fill=CARD_BG, outline='#5c5044')
        image_id = card.create_image(45, 49)
        badge_id = card.create_text(8, 8, anchor='nw', fill='#ff4545', font=(self.font_family, 12, 'bold'))
        name_id = card.create_text(88, 12, anchor='nw', width=200, fill=TEXT, font=self.title_font)
        stats_id = card.create_text(88, 51, anchor='nw', width=200, fill=MUTED, font=self.list_stat_font)
        selected = catalog_color_selection(self.category_var.get(), self.color_var.get())
        state = {'item': item, 'card': card, 'border': border, 'image': image_id,
                 'title_label': name_id, 'summary': stats_id, 'enhancement_badge': badge_id,
                 'enhancement': 0, 'shoe_enhancement': 0,
                 'set_var': tk.BooleanVar(value=False), 'set_check': None,
                 'color': color_index_for_selection(item, self.preview_color_id(item, selected))}
        self.card_states[item['id']] = state
        self.card_canvas.tag_bind(card.tag, '<Button-1>', lambda event, key=item['id']: self.select_item(key, bool(event.state & 4)))
        self.card_canvas.tag_bind(card.tag, '<Double-Button-1>', lambda event, key=item['id']: self.double_click_item(key, event))
        self.canvas_controls[card.tag] = {'item_id': item['id'], 'border': border, 'command': lambda key=item['id']: self.select_item(key)}
        self.update_card(state)
        self.place_card(card, row, column)

    def place_card(self, card, row, column):
        self.card_canvas.itemconfigure(card.tag, state='normal')
        width = max(120, self.card_canvas.winfo_width() - 8)
        state = next((s for s in self.card_states.values() if s['card'] is card), None)
        # Coordinates are local before the CardDrawing group is moved.
        if state:
            x, y = card.x, card.y
            self.card_canvas.coords(state['border'], x + 1, y + 1, x + width - 1, y + self.card_height - 2)
            self.card_canvas.itemconfigure(state['title_label'], width=max(30, width - 94))
            self.card_canvas.itemconfigure(state['summary'], width=max(30, width - 94))
            self.card_canvas.coords(state['image'], x + 43, y + self.card_height / 2)
            self.card_canvas.coords(state['enhancement_badge'], x + 8, y + max(6, self.card_height / 2 - 44))
            title_bounds = self.card_canvas.bbox(state['title_label'])
            if title_bounds:
                self.card_canvas.coords(state['summary'], x + 88, title_bounds[3] + 8)
        card.place(x=4, y=9 + row * (self.card_height + 8))

    def accessory_summary(self, item):
        return (f"{self.texts()[item['category']]} · {self.tier_text(item['tier'])}\n"
                + localized_field(item, 'description', self.locale()))

    def equipment_category_name(self, item):
        if item['category'] != 'weapon':
            return self.texts()[item['category']]
        names = {
            '0': ('한손검', '片手剣', 'One-handed sword', '單手劍'),
            '1': ('양손검', '両手剣', 'Two-handed sword', '雙手劍'),
            '2': ('한손도끼', '片手斧', 'One-handed axe', '單手斧'),
            '3': ('양손도끼', '両手斧', 'Two-handed axe', '雙手斧'),
            '4': ('한손둔기', '片手鈍器', 'One-handed blunt weapon', '單手鈍器'),
            '5': ('양손둔기', '両手鈍器', 'Two-handed blunt weapon', '雙手鈍器'),
            '7': ('창', '槍', 'Spear', '槍'),
        }
        return (names[item['weapon_type']][('KR', 'JP', 'EN', 'ZH').index(self.language())]
                if item['weapon_type'] in names else localized_field(item, 'weapon_type_names', self.locale()))

    def measure_card_height(self):
        width = max(90, self.card_canvas.winfo_width() - 102)
        probe = self.card_canvas.create_text(-10000, -10000, anchor='nw', width=width)
        height = 110
        for item in self.visible_items:
            self.card_canvas.itemconfigure(probe, text=localized_name(item, self.locale()), font=self.title_font)
            box = self.card_canvas.bbox(probe)
            title_height = box[3] - box[1]
            summary = f"{self.texts()[item['category']]} · Lv.999\nAC 999   DC 999   {self.texts()['weight']} 99"
            if item['category'] == 'weapon':
                summary = f"{self.equipment_category_name(item)} · {self.tier_text(item.get('tier', 0))}\nWC 999   HC 999"
            if item['category'] in {'ring', 'necklace'}:
                summary = self.accessory_summary(item)
            self.card_canvas.itemconfigure(probe, text=summary, font=self.list_stat_font)
            box = self.card_canvas.bbox(probe)
            height = max(height, title_height + box[3] - box[1] + 32)
        self.card_canvas.delete(probe)
        return height

    def double_click_item(self, item_id, event):
        if event.state & 4:
            self.select_item(item_id, True)
        else:
            self.select_item(item_id)
            self.wear_selected()
        return 'break'

    def update_card(self, state):
        from godinavi.armor_catalog_ui import zoom_transparent_sprite
        item = state['item']
        if not supports_enhancement(item):
            state['enhancement'] = 0
        level = state['enhancement']
        state['card'].itemconfigure(state['title_label'], text=localized_name(item, self.locale()))
        state['card'].itemconfigure(state['enhancement_badge'], text=f'+{level}' if level else '')
        stats = enhanced_stats(item, level, self.store.enhancement_steps(item['category']))
        summary = (f"{self.equipment_category_name(item)} · {self.tier_text(item['tier'])}" if item['category'] in {'shield', 'weapon'}
                   else f"{self.texts()[item['category']]} · Lv.{item.get('required_level', '—')}")
        if item['category'] in {'ring', 'necklace'}:
            summary = self.accessory_summary(item)
        if stats and item['category'] not in {'ring', 'necklace'}:
            summary += '\n' + '   '.join(f'{self.stat_name(key)} {value}' for key, value in stats.items() if key != 'attack_speed')
        state['card'].itemconfigure(state['summary'], text=summary)
        selected = item['id'] == self.selected_id
        compared = item['id'] == self.comparison_id
        state['card'].itemconfigure(state['border'], outline=GOLD if selected else '#8ba9b3' if compared else '#5c5044',
                                    fill='#352b1f' if selected else CARD_BG)
        colors = item.get('colors', [])
        if colors:
            path = colors[state['color'] % len(colors)]['image']
            key = ('list', path, level if level >= 7 else 0)
            try:
                if key not in self.image_cache:
                    self.image_cache[key] = ImageTk.PhotoImage(zoom_transparent_sprite(self.store.apply_enhancement_outline(self.store.image(path), item, level, 1.7), (78, 88), 1.7))
                state['card'].itemconfigure(state['image'], image=self.image_cache[key])
            except (OSError, ValueError, KeyError):
                state['card'].itemconfigure(state['image'], image='')

    def select_item(self, item_id, compare=False):
        if not compare and item_id == self.selected_id:
            return
        previous_ids = {self.selected_id, self.comparison_id, item_id}
        if compare and self.selected_id:
            selected, candidate = self.items_by_id[self.selected_id], self.items_by_id[item_id]
            if comparison_group(selected) != comparison_group(candidate):
                self.comparison_error = self.label(15)
                self.render_details()
                return
            self.comparison_id = item_id
            source = self.card_states[item_id]
            self.comparison_state = {'item': candidate, 'enhancement': source['enhancement'],
                                     'shoe_enhancement': source.get('shoe_enhancement', 0),
                                     'durability_multiplier_var': tk.IntVar(master=self.master, value=source['durability_multiplier_var'].get() if source.get('durability_multiplier_var') else 1),
                                     'durability_var': tk.BooleanVar(master=self.master, value=bool(source.get('durability_var') and source['durability_var'].get())),
                                     'set_var': tk.BooleanVar(master=self.master, value=source['set_var'].get())}
        else:
            self.selected_id = item_id
            if self.comparison_id and comparison_group(self.items_by_id[self.comparison_id]) != comparison_group(self.items_by_id[item_id]):
                self.comparison_id = None
                self.comparison_state = None
        self.comparison_error = ''
        for changed_id in previous_ids:
            if changed_id in self.card_states:
                self.update_card(self.card_states[changed_id])
        self.render_details()
        self.update_wear_button()

    def item_state(self, item_id):
        return self.card_states.get(item_id)

    def adjust_enhancement(self, item_id, delta, target_state=None, shoes=False):
        state = target_state if target_state is not None else self.item_state(item_id)
        if not state:
            return
        if target_state is not None and hasattr(self, 'view_states'):
            index = next((i for i, proxy in enumerate(self.view_states) if proxy is target_state), None)
            if index is not None:
                state = self.comparison_state if index == 2 else self.item_state(self.selected_id)
        key = 'shoe_enhancement' if shoes else 'enhancement'
        category = 'shoes' if shoes else state['item']['category']
        limit = len(self.store.enhancement_steps(category)) if shoes or supports_enhancement(state['item']) else 0
        state[key] = max(0, min(limit, state.get(key, 0) + delta))
        if 'card' in state and not shoes:
            self.update_card(state)
        self.refresh_stat_views()
        self.refresh_detail_color()
        worn_changed = False
        for worn in self.character.worn[self.character.gender].values():
            if worn['id'] == state['item']['id'] and state is self.item_state(self.selected_id) and not shoes:
                worn['enhancement'] = state['enhancement']
                worn_changed = True
        if shoes and state is self.item_state(self.selected_id):
            shoe = self.breakdown(state)['shoe_item']
            worn = self.character.worn[self.character.gender].get('leg')
            if shoe and worn and worn['id'] == shoe['id']:
                worn['enhancement'] = state.get('shoe_enhancement', 0)
                worn_changed = True
        self.render_character()
        if worn_changed:
            self.save_filter_preferences()

    def breakdown(self, state):
        if not state:
            return None
        return stat_breakdown(self.store, self.items_by_id, state['item'], state['enhancement'],
                              state['set_var'].get(), state.get('shoe_enhancement', 0))

    def stat_lines(self, state):
        result = self.breakdown(state)
        return result['total'] if result else None

    def stat_name(self, key):
        if key in {'ac', 'dc', 'wc', 'hc'}:
            return key.upper()
        return self.texts().get('move_speed' if key == 'move_speed_percent' else key, key)

    def stat_text(self, key):
        labels = {
            'KR': {'shoes': '신발 합산', 'set': '세트 효과', 'total': '합계'},
            'JP': {'shoes': '靴の加算', 'set': 'セット効果', 'total': '合計'},
            'EN': {'shoes': 'Shoes added', 'set': 'Set bonus', 'total': 'Total'},
            'ZH': {'shoes': '鞋子加成', 'set': '套裝效果', 'total': '合計'},
        }
        return labels[self.language()][key]

    def center_caption(self, parent, text, pixels=14, color=TEXT, **kwargs):
        # Fixed pixel fonts: changing values or toggling a set never resizes type.
        return tk.Label(parent, text=text, bg=parent.cget('bg'), fg=color,
                        font=(self.font_family, -pixels), **kwargs)

    def center_button(self, parent, text, command, **kwargs):
        button = self.button(parent, text, command, **kwargs)
        button.configure(font=(self.font_family, -13), padx=6, pady=2)
        return button

    def full_width_name(self, parent, name, pixels=18):
        label = self.center_caption(parent, name, pixels, '#ffe09a', anchor='w', justify='left', width=1)
        label.pack(fill='x', pady=(2, 5))
        label.bind('<Configure>', lambda event: label.configure(wraplength=max(1, event.width - 4)))
        return label

    def stat_cells(self, parent, entries, pixels=14):
        grid = tk.Frame(parent, bg=parent.cget('bg'))
        grid.pack(fill='x', pady=2)
        for column in (0, 1):
            grid.columnconfigure(column, weight=1, uniform='stats')
        for index, (text, color) in enumerate(entries):
            label = self.center_caption(grid, text, pixels, color, anchor='w', justify='left', width=1)
            label.grid(row=index // 2, column=index % 2, sticky='ew', padx=(0, 5), pady=1)
            label.bind('<Configure>', lambda event, widget=label: widget.configure(wraplength=max(1, event.width - 2)))
        return grid

    def enhancement_controls(self, parent, state, shoes=False, enabled=True):
        row = tk.Frame(parent, bg=parent.cget('bg'))
        row.pack(fill='x', pady=3)
        label = self.texts()['shoes'] if shoes else self.label(13)
        self.center_caption(row, label, 16, MUTED).pack(side='left', padx=(0, 7))
        key = 'shoe_enhancement' if shoes else 'enhancement'
        controls = {}
        for delta, text in ((-1, '−'), (0, '+0'), (1, '+')):
            if delta == 0:
                widget = self.center_caption(row, text, 16, '#ffffff' if shoes else '#ff6565', width=3)
            else:
                widget = self.center_button(row, text,
                    lambda amount=delta: self.adjust_enhancement(state['item']['id'], amount, state, shoes))
                widget.configure(font=(self.font_family, -16), padx=9, pady=3)
            widget.pack(side='left')
            controls[delta] = widget
        def update():
            limit = len(self.store.enhancement_steps('shoes' if shoes else state['item']['category']))
            if supports_enhancement(state['item']):
                if not row.winfo_manager():
                    row.pack(fill='x', pady=3)
            else:
                row.pack_forget()
            level = state.get(key, 0)
            active = state['set_var'].get() if shoes else True
            controls[0].configure(text=f'+{level}')
            controls[-1].configure(state='normal' if active and level > 0 else 'disabled')
            controls[1].configure(state='normal' if active and level < limit else 'disabled')
        self.stat_view_updates.append(update)
        return row

    def set_checkbox(self, parent, state):
        if not state['item'].get('set_effect'):
            return None
        check = tk.Checkbutton(parent, text=self.texts()['set'], variable=state['set_var'],
                               command=self.refresh_stat_views, bg=parent.cget('bg'), fg=TEXT,
                               activebackground=parent.cget('bg'), selectcolor=BG,
                               font=(self.font_family, -13), padx=0, pady=0, highlightthickness=0)
        check.pack(side='right')
        return check

    def refresh_stat_views(self):
        self.comparison_deltas = {}
        if hasattr(self, 'view_states'):
            actuals = (self.item_state(self.selected_id), self.item_state(self.selected_id), self.comparison_state if self.comparison_id else None)
            for proxy, actual in zip(self.view_states, actuals):
                if actual:
                    proxy.update(actual)
        for update in getattr(self, 'stat_view_updates', []):
            update()

    def formula_stats(self, parent, state, compared=False):
        rows = tk.Frame(parent, bg=parent.cget('bg'))
        rows.pack(fill='x')
        rows.columnconfigure(0, weight=1)
        rows.columnconfigure(1, weight=1)
        metrics = list(dict.fromkeys(('ac', 'dc', 'weight', 'wc', 'hc', 'attack_speed',
            *(key for item in self.items for key in (item.get('set_effect') or {}).get('bonuses', {})))))
        for index, metric in enumerate(metrics):
            line = tk.Text(rows, height=1, width=1, wrap='none', bd=0,
                           highlightthickness=0, padx=0, pady=0,
                           bg=parent.cget('bg'), fg=TEXT, font=(self.font_family, -16),
                           cursor='arrow', takefocus=False)
            line.grid(row=index if index < 3 else 3 + (index - 3) // 2,
                      column=0 if index < 3 else (index - 3) % 2,
                      columnspan=2 if index < 3 else 1, sticky='ew', pady=0)
            for tag, color in [('base', GOLD), ('armor', '#ff6565'),
                               ('shoe', '#ffae60'), ('shoe_upgrade', '#ffffff'),
                               ('set', '#c3a6ef'), ('positive', '#a6cf8b'), ('negative', '#e89a88')]:
                line.tag_configure(tag, foreground=color)
            def update(widget=line, key=metric):
                data = self.breakdown(state)
                if state['item']['category'] in {'ring', 'necklace'}:
                    widget.grid_remove()
                    rows.pack_forget()
                    return
                if not data:
                    widget.grid_remove()
                    return
                primary = ('wc', 'hc', 'attack_speed', 'weight') if state['item']['category'] == 'weapon' else ('ac', 'dc', 'weight') if state['item']['category'] not in {'ring', 'necklace'} else tuple(data['total'])
                active = list(primary) + [metric for metric in metrics if metric not in primary and bool(data['total'].get(metric))]
                if active and not rows.winfo_manager():
                    children = [child for child in parent.pack_slaves() if child is not rows]
                    rows.pack(fill='x', **({'before': children[0]} if children else {}))
                elif not active:
                    rows.pack_forget()
                visible = key in active
                if visible:
                    position = active.index(key)
                    widget.grid(row=position if position < len(primary) else len(primary) + (position - len(primary)) // 2,
                                column=0 if position < len(primary) else (position - len(primary)) % 2,
                                columnspan=2 if position < len(primary) else 1)
                else:
                    widget.grid_remove()
                value = data['total'].get(key, 0)
                parts = [(data['base'].get(key, 0), 'base'),
                         (data['enhancement'].get(key, 0), 'armor')]
                if state['set_var'].get() and data['shoe_item']:
                    parts += [(data['shoe_base'].get(key, 0), 'shoe'),
                              (data['shoe_enhancement'].get(key, 0), 'shoe_upgrade')]
                if data['set_bonus'].get(key):
                    parts.append((data['set_bonus'][key], 'set'))
                widget.configure(state='normal')
                widget.delete('1.0', 'end')
                display = ('—', 'I', 'II')[min(2, int(value))] if key == 'attack_speed' else value
                widget.insert('end', f'{self.stat_name(key)} {display}')
                if key in {'ac', 'dc', 'weight', 'wc', 'hc'} and state['item']['category'] not in {'ring', 'necklace'}:
                    widget.insert('end', ' (')
                    for index, (amount, tag) in enumerate(parts):
                        widget.insert('end', str(amount) if index == 0 else f'{amount:+}', tag)
                    widget.insert('end', ')')
                if compared:
                    reference = self.stat_lines(self.item_state(self.selected_id)) or {}
                    delta = value - reference.get(key, 0)
                    self.comparison_deltas[key] = delta
                    tag = 'positive' if (delta < 0 if key == 'weight' else delta > 0) else 'negative'
                    if delta:
                        widget.insert('end', f'  {delta:+}', tag)
                widget.configure(state='disabled')
            self.stat_view_updates.append(update)

    def equipment_specs(self, parent, state, compared=False):
        self.formula_stats(parent, state, compared)
        durability_row = tk.Frame(parent, bg=parent.cget('bg'))
        durability_row.pack(fill='x')
        durability = self.center_caption(durability_row, '', 16, TEXT, anchor='w')
        durability.pack(side='left')
        durability_check = tk.Checkbutton(durability_row, text=self.equipment_text('durability_upgrade'),
            command=self.refresh_stat_views, bg=parent.cget('bg'), fg=TEXT, selectcolor=BG,
            font=(self.font_family, -16), padx=0, pady=0, highlightthickness=0)
        suffix = {'KR': '배', 'JP': '倍', 'EN': '×', 'ZH': '倍'}[self.language()]
        multiplier = ttk.Combobox(durability_row, values=tuple(f'{n}{suffix}' for n in range(1, 6)),
                                  width=4, state='readonly', style='Armor.TCombobox', font=(self.font_family, -16))
        def prepare_multiplier_popup():
            # Creating the Tcl popup while the catalog itself is withdrawn
            # can take focus before its first map. Create/style it only on use.
            popup = multiplier.tk.call('ttk::combobox::PopdownWindow', str(multiplier))
            multiplier.tk.call(f'{popup}.f.l', 'configure', '-font', (self.font_family, -16))
        multiplier.configure(postcommand=prepare_multiplier_popup)
        def change_multiplier(_):
            if not supports_durability_multiplier(state['item']) or not multiplier.winfo_viewable():
                return
            state['durability_multiplier_var'].set(multiplier.current() + 1)
            self.refresh_stat_views()
        multiplier.bind('<<ComboboxSelected>>', change_multiplier)
        def update_durability():
            item = state['item']
            eligible = supports_durability_multiplier(item)
            if not eligible:
                multiplier.tk.call('ttk::combobox::Unpost', str(multiplier))
                # Tcl's combobox popup has no Python Widget wrapper.
                # focus_get() tries nametowidget() and raises KeyError there.
                focused = str(multiplier.tk.call('focus'))
                if focused == str(multiplier) or focused.startswith(str(multiplier) + '.'):
                    self.window.focus_set()
                multiplier.configure(state='disabled', takefocus=False)
                multiplier.pack_forget()
            if item['category'] in {'shoes', 'outfit', 'ring', 'necklace'}:
                durability_row.pack_forget()
                return
            if not durability_row.winfo_manager():
                durability_row.pack(fill='x')
            flag = state.get('durability_var')
            if item.get('durability_enhanceable') and flag is not None:
                durability_check.configure(variable=flag)
                durability_check.pack(side='left', padx=(6, 0))
            else:
                durability_check.pack_forget()
            factor = state.get('durability_multiplier_var')
            if eligible and factor is not None:
                multiplier.configure(state='readonly', takefocus=True)
                multiplier.current(max(0, min(4, factor.get() - 1)))
                multiplier.pack(side='left', padx=(6, 0))
            else:
                multiplier.pack_forget()
            values = durability_values(item, bool(flag and flag.get()), factor.get() if factor else 1)
            text = f'{values[0]} ({values[1]}+{values[2]})' if values else '—'
            if values and values[1] == 0:
                text = '∞'
            durability.configure(text=f"{self.equipment_text('durability')} {text}")
        self.stat_view_updates.append(update_durability)
        self.enhancement_controls(parent, state)
        shoes = tk.Frame(parent, bg=parent.cget('bg'))
        name = self.center_caption(shoes, '', 13, anchor='w')
        name.pack(side='left', padx=(0, 6))
        self.enhancement_controls(shoes, state, shoes=True)
        def show_shoes():
            data = self.breakdown(state)
            shoe = data['shoe_item'] if data else None
            if shoe and state['set_var'].get():
                name.configure(text=localized_name(shoe, self.locale()))
                shoes.pack(fill='x')
            else:
                shoes.pack_forget()
        self.stat_view_updates.append(show_shoes)

    def inline_color_chart(self, parent, state):
        chart = tk.Frame(parent, bg=PANEL)
        chart.pack(fill='x', pady=(5, 0))
        self.inline_color_buttons = []
        self.inline_color_cells = []
        self.inline_color_labels = []
        for index in range(8):
            chart.columnconfigure(index, weight=1, uniform='dyes')
            cell = tk.Frame(chart, bg=PANEL)
            cell.grid(row=0, column=index, sticky='ew', padx=1)
            button = self.center_button(cell, '', lambda value=index: self.select_inline_color(state, value))
            button.configure(padx=0, pady=0)
            button.pack()
            button.bind('<Double-Button-1>', lambda event, value=index: self.wear_inline_color(state, value))
            label = self.center_caption(cell, '', 10, MUTED, wraplength=55)
            label.pack(fill='x')
            self.inline_color_cells.append(cell)
            self.inline_color_buttons.append(button)
            self.inline_color_labels.append(label)
        self.inline_chart = chart

    def refresh_color_chart(self, state):
        from godinavi.armor_catalog_ui import variant_slots, zoom_transparent_sprite
        item = state['item']
        if item['category'] in {'shield', 'weapon', 'ring', 'necklace'}:
            self.inline_chart.pack_forget()
        elif not self.inline_chart.winfo_manager():
            self.inline_chart.pack(fill='x', pady=(5, 0))
        slots = variant_slots(item)
        labels = self.store.item_color_labels(item, self.locale())
        self.inline_color_photos = []
        for index, cell in enumerate(self.inline_color_cells):
            self.inline_chart.columnconfigure(index, weight=1 if index < len(slots) else 0)
            if index >= len(slots):
                cell.grid_remove()
                continue
            color, unknown = slots[index]
            photo = None
            if not unknown:
                key = ('chart', item['id'], str(color['id']))
                if key not in self.image_cache:
                    try:
                        self.image_cache[key] = ImageTk.PhotoImage(zoom_transparent_sprite(
                            self.store.equipped_variant_image(item, color), (44, 52), 1.2))
                    except (OSError, ValueError, KeyError):
                        pass
                photo = self.image_cache.get(key)
            self.inline_color_photos.append(photo)
            button = self.inline_color_buttons[index]
            button.configure(image=photo or '', text='' if photo else '?',
                             state='disabled' if unknown else 'normal',
                             bg=HEADER if index == state['color'] else PANEL)
            self.inline_color_labels[index].configure(text=labels.get(str(color['id']), str(color['id'])))
            cell.grid()

    def select_inline_color(self, state, index):
        if index >= len(state['item'].get('colors', [])):
            return
        state['color'] = index
        actual = self.item_state(state['item']['id'])
        actual['color'] = index
        self.update_card(actual)
        self.refresh_detail_color()

    def wear_inline_color(self, state, index):
        if index >= len(state['item'].get('colors', [])):
            return 'break'
        self.select_inline_color(state, index)
        self.wear_selected()
        return 'break'

    def refresh_detail_color(self):
        from godinavi.armor_catalog_ui import zoom_transparent_sprite
        state = self.item_state(self.selected_id)
        if not state or not state['item'].get('colors'):
            return
        color = state['item']['colors'][state['color'] % len(state['item']['colors'])]
        key = ('detail', state['item']['id'], str(color['id']), state['enhancement'] if state['enhancement'] >= 7 else 0)
        if key not in self.image_cache:
            self.image_cache[key] = ImageTk.PhotoImage(zoom_transparent_sprite(
                self.store.equipped_variant_image(state['item'], color, state['enhancement'], 2.2), (108, 112),
                3 if state['item']['category'] in {'ring', 'necklace'} else 2.2))
        self.detail_photo = self.image_cache[key]
        self.detail_art.configure(image=self.detail_photo)
        for index, button in enumerate(self.inline_color_buttons):
            button.configure(bg=HEADER if index == state['color'] else PANEL)

    def build_detail_views(self):
        self.stat_view_updates = []
        self.view_states = [dict(self.item_state(self.selected_id) or next(iter(self.card_states.values()))) for _ in range(3)]
        self.detail_upper = tk.Frame(self.detail_panel, bg=PANEL)
        self.detail_upper.pack(fill='both', expand=True)
        self.detail_name = self.full_width_name(self.detail_upper, '', 23)
        self.dye_credit = self.center_caption(self.detail_upper, '', 12, MUTED, anchor='e')
        self.dye_credit.pack(side='bottom', fill='x')
        self.accessory_pair_panel = tk.Frame(self.detail_panel, bg=PANEL, padx=12, pady=12, highlightbackground='#5c5044', highlightthickness=1)
        self.accessory_pair_art = tk.Label(self.accessory_pair_panel, bg='#151310', width=108, height=112)
        self.accessory_pair_art.pack(side='right', padx=(8, 0), anchor='n')
        pair_content = tk.Frame(self.accessory_pair_panel, bg=PANEL)
        pair_content.pack(fill='both', expand=True)
        self.accessory_pair_heading = self.center_caption(pair_content, '', 18, TEXT, anchor='w')
        self.accessory_pair_heading.pack(fill='x', pady=(0, 12))
        self.accessory_pair_name = self.full_width_name(pair_content, '', 23)
        self.accessory_pair = self.center_caption(pair_content, '', 18, TEXT, anchor='nw', justify='left', width=1)
        self.accessory_pair.pack(fill='both', expand=True)
        self.accessory_pair.bind('<Configure>', lambda e: self.accessory_pair.configure(wraplength=max(1, e.width - 4)))
        self.detail_description = self.center_caption(self.detail_upper, '', 18, TEXT, anchor='w', justify='left', width=1)
        self.detail_description.bind('<Configure>', lambda e: self.detail_description.configure(wraplength=max(1, e.width - 4)))
        top = tk.Frame(self.detail_upper, bg=PANEL)
        top.pack(fill='x')
        self.detail_art = tk.Label(top, bg='#151310', width=108, height=112)
        self.detail_art.pack(side='right', padx=(8, 0))
        info = tk.Frame(top, bg=PANEL)
        info.pack(side='left', fill='both', expand=True)
        self.detail_metadata = self.center_caption(info, '', 14, anchor='w')
        self.detail_metadata.pack(fill='x', pady=(0, 4))
        self.equipment_specs(info, self.view_states[0])
        self.detail_effects = self.center_caption(info, '', 16, TEXT, wraplength=280, justify='left')
        self.detail_effects.pack(anchor='w')
        actions = tk.Frame(self.detail_upper, bg=PANEL)
        actions.pack(fill='x', pady=(4, 0))
        self.detail_set_check = self.persistent_set_check(actions)
        self.inline_color_chart(self.detail_upper, self.view_states[0])
        heading = tk.Frame(self.compare_panel, bg=CARD_BG)
        heading.pack(fill='x', pady=(0, 5))
        self.center_caption(heading, self.label(4), 16, GOLD).pack(side='left')
        self.center_caption(heading, WORKBENCH_TEXT[self.language()][1], 12, MUTED).pack(side='right')
        self.compare_error_label = self.center_caption(self.compare_panel, '', 12, '#e89a88')
        self.compare_error_label.pack(fill='x')
        row = tk.Frame(self.compare_panel, bg=CARD_BG)
        row.pack(fill='both', expand=True)
        self.comparison_boxes, self.comparison_set_checks = [], []
        self.comparison_names, self.comparison_bodies = [], []
        self.comparison_descriptions = []
        for index in range(2):
            row.columnconfigure(index, weight=1, uniform='comparison')
            box = tk.Frame(row, bg=PANEL, padx=8, pady=6, highlightbackground='#5c5044', highlightthickness=1)
            box.grid(row=0, column=index, sticky='nsew', padx=(0, 4) if index == 0 else (4, 0))
            self.comparison_boxes.append(box)
            header = tk.Frame(box, bg=PANEL)
            header.pack(fill='x')
            self.center_caption(header, WORKBENCH_TEXT[self.language()][2 + index], 13, GOLD).pack(side='left')
            self.comparison_set_checks.append(self.persistent_set_check(header))
            self.comparison_names.append(self.full_width_name(box, ''))
            body = tk.Frame(box, bg=PANEL)
            body.pack(fill='x')
            self.comparison_bodies.append(body)
            self.equipment_specs(body, self.view_states[index + 1], compared=bool(index))
            description = self.center_caption(body, '', 16, TEXT, anchor='w', justify='left', width=1)
            description.bind('<Configure>', lambda event, widget=description: widget.configure(wraplength=max(1, event.width - 4)))
            self.comparison_descriptions.append(description)
        self.clear_compare_button = self.center_button(self.compare_panel, self.label(17), self.clear_comparison)
        self.clear_compare_button.pack(anchor='e', pady=(4, 0))
        self.views_owner = self.detail_panel

    def persistent_set_check(self, parent):
        check = tk.Checkbutton(parent, text=self.texts()['set'], command=self.refresh_stat_views,
                               bg=parent.cget('bg'), fg=TEXT, activebackground=parent.cget('bg'),
                               selectcolor=BG, font=(self.font_family, -13), padx=0, pady=0, highlightthickness=0)
        check.pack(side='right')
        return check

    def render_details(self):
        from godinavi.armor_catalog_ui import outfit_effect_keys
        state = self.item_state(self.selected_id)
        for actual in (state, self.comparison_state if self.comparison_id else None):
            if actual and 'durability_multiplier_var' not in actual:
                actual['durability_multiplier_var'] = tk.IntVar(master=self.master, value=1)
            if actual and 'durability_var' not in actual:
                actual['durability_var'] = tk.BooleanVar(master=self.master, value=False)
        if getattr(self, 'views_owner', None) is not self.detail_panel:
            if not self.card_states:
                return
            self.build_detail_views()
        other = self.comparison_state if self.comparison_id else None
        for proxy, actual in zip(self.view_states, (state, state, other)):
            proxy.clear()
            proxy.update(actual or {'item': {'id': '', 'category': 'outfit', 'stats': {}},
                                   'enhancement': 0, 'set_var': tk.BooleanVar(master=self.master, value=False)})
        for check, actual in zip([self.detail_set_check, *self.comparison_set_checks], (state, state, other)):
            if actual and actual['item'].get('set_effect'):
                check.configure(variable=actual['set_var'])
                check.pack(side='right')
            else:
                check.pack_forget()
        self.detail_name.configure(text=localized_name(state['item'], self.locale()) if state else '—')
        self.detail_metadata.configure(text=((f"{self.equipment_category_name(state['item'])} · {self.tier_text(state['item']['tier'])}" if state['item']['category'] in {'shield', 'weapon'}
            else f"{self.texts()[state['item']['category']]} · {self.texts()['level']} {state['item'].get('required_level', '—')}") if state else ''))
        if state and state['item']['category'] in {'ring', 'necklace'}:
            self.detail_metadata.configure(text=f"{self.texts()[state['item']['category']]} · {self.tier_text(state['item']['tier'])}")
        description = localized_field(state['item'], 'description', self.locale()) if state else ''
        # Level/tier already has a dedicated field immediately above the stats.
        description = '\n'.join(line for line in description.splitlines() if not line.startswith(
            ('착용레벨:', '차수구분:', '装備レベル:', '分類:', 'Required Level:', 'Tier:', '裝備等級:')))
        self.detail_description.configure(text=description)
        if description:
            self.detail_description.pack(fill='x', after=self.detail_name, pady=(0, 4))
        else:
            self.detail_description.pack_forget()
        contributors = state['item'].get('dye_contributors', []) if state else []
        anonymous = {'KR': '익명', 'JP': '匿名', 'EN': 'Anonymous', 'ZH': '匿名'}[self.language()]
        names = ', '.join(anonymous if name == 'anonymous' else name for name in contributors)
        self.dye_credit.configure(text=self.texts()['dye_credit'].format(names=names) if names else '')
        pair = self.items_by_id.get(state['item'].get('paired_accessory_id')) if state else None
        if pair:
            heading = {'KR': '세트 액세서리', 'JP': 'セットアクセサリー', 'EN': 'Set accessory', 'ZH': '套裝飾品'}[self.language()]
            self.accessory_pair_heading.configure(text=heading)
            self.accessory_pair_name.configure(text=localized_name(pair, self.locale()))
            text = localized_field(pair, 'description', self.locale())
            bonus = localized_field(state['item'], 'set_description', self.locale()).strip('()（） ')
            if bonus:
                text += f"\n\n{self.stat_text('set')}\n{bonus}"
            self.accessory_pair.configure(text=text)
            from godinavi.armor_catalog_ui import zoom_transparent_sprite
            path = pair['colors'][0]['image']
            key = ('accessory_pair', path)
            if key not in self.image_cache:
                self.image_cache[key] = ImageTk.PhotoImage(zoom_transparent_sprite(self.store.image(path), (108, 112), 3))
            self.accessory_pair_art.configure(image=self.image_cache[key])
            self.detail_upper.pack_forget()
            self.detail_upper.place(relx=0, rely=0, relwidth=1, relheight=0.5)
            self.accessory_pair_panel.place(relx=0, rely=0.5, relwidth=1, relheight=0.5)
        else:
            self.accessory_pair_panel.place_forget()
            self.detail_upper.place_forget()
            self.detail_upper.pack(fill='both', expand=True)
        effects = localized_field(state['item'], 'effects_text', self.locale()) if state else ''
        if not effects and state and not state['item'].get('cosmetic_only'):
            effects = '\n'.join(self.texts()[key] for key in outfit_effect_keys(state['item']))
        self.detail_effects.configure(text=effects)
        if self.detail_effects.cget('text'):
            self.detail_effects.pack(anchor='w')
        else:
            self.detail_effects.pack_forget()
        self.compare_error_label.configure(text=getattr(self, 'comparison_error', ''))
        if self.compare_error_label.cget('text'):
            self.compare_error_label.pack(fill='x', before=self.comparison_boxes[0].master)
        else:
            self.compare_error_label.pack_forget()
        for index, actual in enumerate((state, other)):
            description = self.comparison_descriptions[index]
            if actual and actual['item']['category'] in {'ring', 'necklace'}:
                description.configure(text=localized_field(actual['item'], 'description', self.locale()))
                description.pack(fill='x', pady=3)
            else:
                description.pack_forget()
            self.comparison_names[index].configure(text=localized_name(actual['item'], self.locale()) if actual else '—')
            if actual:
                self.comparison_bodies[index].pack(fill='x')
            else:
                self.comparison_bodies[index].pack_forget()
        if other:
            self.clear_compare_button.pack(anchor='e', pady=(4, 0))
        else:
            self.clear_compare_button.pack_forget()
        if state:
            self.refresh_color_chart(state)
            self.refresh_detail_color()
        else:
            self.detail_art.configure(image='', text='—')
            for cell in self.inline_color_cells:
                cell.grid_remove()
        self.refresh_stat_views()

    def clear_comparison(self):
        self.comparison_id = None
        self.comparison_state = None
        self.comparison_error = ''
        for state in self.card_states.values():
            self.update_card(state)
        self.render_details()

    def update_wear_button(self):
        try:
            enabled = self.character.can_wear(self.items_by_id.get(self.selected_id), switch_gender=True)
        except (OSError, ValueError, KeyError):
            enabled = False
        self.wear_button.configure(state='normal' if enabled else 'disabled')

    def refresh_worn_list(self):
        worn = self.character.worn[self.character.gender]
        for slot, label in self.worn_labels.items():
            equipped = worn.get(slot)
            item = self.items_by_id.get(equipped['id']) if equipped else None
            text = ''
            if item:
                text = localized_name(item, self.locale())
                if equipped.get('enhancement'):
                    text += f" +{equipped['enhancement']}"
                if len(item.get('colors', [])) > 1:
                    color = self.store.item_color_labels(item, self.locale()).get(equipped['color'])
                    if color:
                        text += f" · {color}"
            label.configure(text=text)
        total, base, bonus = worn_weight(self.items_by_id, worn)
        heading = {'KR': '착용 무게', 'JP': '装備重量', 'EN': 'Equipment weight', 'ZH': '裝備重量'}[self.language()]
        value = f'{total:g} ({base:g}{bonus:+g})' if bonus else f'{total:g}'
        self.worn_weight_label.configure(text=f'{heading} {value}')

    def render_character(self, animation=False):
        if not animation:
            self.refresh_worn_list()
            self.gender_button.configure(text=self.label(8 if self.character.gender == 'male' else 9))
        now = time.monotonic()
        elapsed = min(.1, now-getattr(self, '_effect_time', now)) if animation else 0
        self._effect_time = now
        try:
            # Preserve the shared client canvas and pivot for every equipment layer.
            width = max(1, self.character_image.winfo_width() - 12)
            height = max(1, self.character_image.winfo_height() - 12)
            source_width, source_height = self.character.data()['size']
            background_id = self.character.preferences['background']
            scene_key = (background_id, width, height)
            if scene_key != getattr(self, '_scene_key', None):
                path = f'backgrounds/{background_id}.webp'
                if path not in self.character.cache:
                    self.character.cache[path] = self.store.image(path)
                self._scene, self._character_box, self._scene_scale = scene_layout(
                    self.character.cache[path], (width, height), (source_width, source_height))
                self._scene_character_background = self._scene.crop(self._character_box)
                self._scene_key = scene_key
            character = self.character.image(pixel_scale=self._scene_scale, elapsed=elapsed,
                                             background=self._scene_character_background,
                                             background_key=scene_key)
            image = self._scene.copy()
            image.paste(character, self._character_box[:2])
            image = image.resize((width, height), Image.Resampling.NEAREST)
            if (getattr(self, 'character_photo', None) is not None and
                    (self.character_photo.width(), self.character_photo.height()) == image.size):
                self.character_photo.paste(image)
            else:
                self.character_photo = ImageTk.PhotoImage(image)
                self.character_image.configure(image=self.character_photo, text='')
        except (OSError, ValueError, KeyError, IndexError):
            self.character_photo = None
            self.character_image.configure(image='', text=self.label(16))
        if not animation:
            self.update_wear_button()
        if self.character.has_animated_effects():
            if getattr(self, 'effect_job', None) is None:
                self.effect_job = self.window.after(16, self.animate_character)
        elif getattr(self, 'effect_job', None) is not None:
            self.window.after_cancel(self.effect_job)
            self.effect_job = None

    def animate_character(self):
        self.effect_job = None
        if self.window.winfo_exists() and self.window.state() != 'withdrawn':
            self.render_character(animation=True)

    def change_background(self, _event=None):
        index = BACKGROUND_NAMES[self.language()].index(self.background_var.get())
        self.character.preferences['background'] = BACKGROUND_IDS[index]
        self.render_character()
        self.save_filter_preferences()

    def toggle_character_gender(self):
        self.close_character_settings()
        self.character.preferences['gender'] = 'female' if self.character.gender == 'male' else 'male'
        self.render_character()
        self.save_filter_preferences()

    def wear_selected(self):
        state = self.item_state(self.selected_id)
        if state:
            colors = state['item'].get('colors', [])
            if colors and self.character.wear(state['item'], colors[state['color'] % len(colors)]['id'], switch_gender=True, enhancement=state['enhancement']):
                if state['set_var'].get():
                    shoe = self.breakdown(state)['shoe_item']
                    if shoe:
                        color = self.store.matching_shoe_color(shoe, colors[state['color'] % len(colors)]['id'])
                        if color:
                            self.character.wear(shoe, color['id'], switch_gender=True,
                                                enhancement=state.get('shoe_enhancement', 0))
                self.render_character()
                self.save_filter_preferences()

    def reset_character_equipment(self):
        self.character.reset_equipment()
        self.render_character()
        self.save_filter_preferences()

    def show_character_settings(self):
        self.close_character_settings()
        try:
            styles = self.character.styles()
            selected, color = self.character.appearance()
        except (OSError, ValueError, KeyError, IndexError):
            return
        win = tk.Toplevel(self.window)
        self.character_window = win
        win.title(self.label(7))
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg=GOLD)
        win.transient(self.window)
        bind_modal_escape(win, self.close_character_settings)
        content = tk.Frame(win, bg=PANEL)
        content.pack(fill='both', expand=True, padx=1, pady=1)
        header = tk.Frame(content, bg=HEADER)
        header.pack(fill='x')
        title = self.caption(header, self.label(7), 12, GOLD, padx=12, pady=8)
        title.pack(side='left')
        bounds = {'value': (0, 0, 1, 1)}
        bind_modal_drag(win, (header, title), lambda: bounds['value'], 'catalog_character')
        self.caption(content, self.label(11), 10, GOLD).pack(anchor='w', padx=12, pady=(10, 4))
        grid = tk.Frame(content, bg=PANEL)
        grid.pack(padx=12)
        self.hair_buttons, self.hair_photos = {}, []
        from godinavi.armor_catalog_ui import zoom_transparent_sprite
        for index, style in enumerate(styles):
            variant = next((c for c in style['colors'] if c['id'] == color['id']), style['colors'][0])
            image = zoom_transparent_sprite(self.store.image(variant['image']), (62, 52), 2)
            photo = ImageTk.PhotoImage(image)
            self.hair_photos.append(photo)
            button = self.button(grid, str(int(style['id']) + 1), lambda value=style['id']: self.choose_hair(value),
                                 image=photo, compound='top')
            button.configure(bg=HEADER if style['id'] == selected['id'] else '#3b3022',
                             font=(self.font_family, -12), padx=4, pady=3)
            button.grid(row=index // 7, column=index % 7, padx=3, pady=3)
            self.hair_buttons[style['id']] = button
        colors_row = tk.Frame(content, bg=PANEL)
        colors_row.pack(fill='x', padx=12, pady=10)
        self.caption(colors_row, self.label(12), 10, GOLD).pack(side='left')
        self.hair_color_choices = {HAIR_COLOR_NAMES[self.language()][int(c['id'])]: c['id'] for c in selected['colors']}
        self.hair_color_var = tk.StringVar(value=HAIR_COLOR_NAMES[self.language()][int(color['id'])])
        self.hair_color_combo = ttk.Combobox(colors_row, state='readonly', textvariable=self.hair_color_var,
                                            values=list(self.hair_color_choices),
                                            width=12, style='Armor.TCombobox')
        self.hair_color_combo.pack(side='right')
        self.hair_color_combo.bind('<<ComboboxSelected>>', lambda _: self.choose_hair(color=self.hair_color_choices[self.hair_color_var.get()]))
        self.button(content, self.texts()['close'], self.close_character_settings).pack(anchor='e', padx=12, pady=(0, 10))
        _, bounds['value'] = place_modal(win, 650, 820, 'catalog_character')
        win.deiconify()
        activate_modal(win)
        win.grab_set()

    def choose_hair(self, style=None, color=None):
        saved = self.character.preferences[self.character.gender]
        if style is not None:
            saved['style'] = style
        if color is not None:
            saved['color'] = color
        self.character.appearance()
        self.render_character()
        self.save_filter_preferences()
        from godinavi.armor_catalog_ui import zoom_transparent_sprite
        selected, color = self.character.appearance()
        self.hair_color_choices = {HAIR_COLOR_NAMES[self.language()][int(c['id'])]: c['id'] for c in selected['colors']}
        self.hair_color_var.set(HAIR_COLOR_NAMES[self.language()][int(color['id'])])
        self.hair_color_combo.configure(values=list(self.hair_color_choices))
        photos = []
        for entry in self.character.styles():
            variant = next((c for c in entry['colors'] if c['id'] == color['id']), entry['colors'][0])
            photo = ImageTk.PhotoImage(zoom_transparent_sprite(self.store.image(variant['image']), (62, 52), 2))
            photos.append(photo)
            self.hair_buttons[entry['id']].configure(image=photo, bg=HEADER if entry['id'] == selected['id'] else '#3b3022')
        self.hair_photos = photos

    def close_character_settings(self):
        win = getattr(self, 'character_window', None)
        if win and win.winfo_exists():
            win.grab_release()
            win.destroy()
        self.character_window = None
        self.hair_photos = []
