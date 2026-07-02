import os
import sys
import shutil
import threading
import urllib.request
import zipfile
import requests
import customtkinter as ctk
from tkinter import messagebox, filedialog
from PIL import Image
from datetime import datetime

# Dosya Yolu Fonksiyonu
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ---- SABİT AYARLAR ----
PROFIL_KLASOR_ADI = " "  # GLA VTC Profil klasörünüz (oyun içi şirket isminizin hex hali)

# GitHub Ayarları (VDS yerine artık GitHub Releases kullanılıyor)
GITHUB_KULLANICI = " "
GITHUB_REPO = " "
GITHUB_API_LATEST_RELEASE = f"https://api.github.com/repos/{GITHUB_KULLANICI}/{GITHUB_REPO}/releases/latest"

# İsteğe bağlı: Sadece "Contents: Read-only" izinli bir fine-grained GitHub token buraya girilirse,
# API istek limiti 60/saat yerine 5000/saat olur. Repo zaten public olduğu için token'ın burada
# görünmesi güvenlik açığı oluşturmaz; sadece READ-ONLY (yazma/silme izni olmayan) bir token kullanın.
GITHUB_TOKEN = ""  # Örn: "github_pat_XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX"
# -----------------------

def github_istek_basliklari():
    """ GITHUB_TOKEN doluysa kimlik doğrulamalı, boşsa anonim istek başlıkları döner """
    basliklar = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        basliklar["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return basliklar

BELGELERIM = os.path.expanduser('~\\Documents')
ETS_PROFILES_YOLU = os.path.join(BELGELERIM, "Euro Truck Simulator 2", "profiles")
YEREL_PROFIL_YOLU = os.path.join(ETS_PROFILES_YOLU, PROFIL_KLASOR_ADI)
YEREL_VERSIYON_DOSYASI = os.path.join(YEREL_PROFIL_YOLU, "version.txt")

# AppData dizini
APPDATA_ROAMING = os.getenv('APPDATA')
YEDEK_DIZINI = os.path.join(APPDATA_ROAMING, "GLA_VTC_Manager", "Yedekler")

AYAR_DOSYALARI = ["config.cfg", "config_local.cfg", "controls.sii"]

# Global Yazı Tipleri (Modern Hiyerarşi)
FONT_MAIN_TITLE = ("Segoe UI", 32, "bold")
FONT_SUB_TITLE = ("Segoe UI", 13, "bold")
FONT_SECTION_HEADER = ("Segoe UI", 20, "bold")
FONT_LABEL_BOLD = ("Segoe UI", 15, "bold")
FONT_INFO_TEXT = ("Segoe UI", 12, "normal")
FONT_BUTTON_TEXT = ("Segoe UI", 16, "bold")
FONT_COMBO_TEXT = ("Segoe UI", 13, "bold")

# ---- RENK PALETİ (GLA Logosu Bazlı) ----
COLOR_BG_MAIN = "#0A0E14"          # Logo zemini - neredeyse siyah
COLOR_BG_CARD = "#121A24"          # Kart arka planı - koyu lacivert-mavi
COLOR_BG_CARD_ALT = "#18222E"      # Alternatif kart tonu
COLOR_ACCENT = "#2FB6E0"           # Logonun parlak camgöbeği mavisi (ana vurgu)
COLOR_ACCENT_HOVER = "#1E93B8"     # Hover - biraz koyu mavi
COLOR_ACCENT_DEEP = "#146E89"      # Logonun koyu petrol mavisi (ikincil vurgu)
COLOR_ACCENT_DEEP_HOVER = "#0E5066"
COLOR_STAR = "#BCEAF7"             # Logodaki yıldızın açık buz mavisi
COLOR_SUCCESS = "#2ecc71"
COLOR_SUCCESS_HOVER = "#239b57"
COLOR_WARNING = "#f1c40f"
COLOR_ORANGE_WARN = "#f39c12"
COLOR_ERROR = "#ff7675"
COLOR_TEXT_MUTED = "#7FA3B8"
COLOR_TEXT_SOFT = "#9FB8C8"
COLOR_SEGMENT_UNSEL = "#16212C"
COLOR_SEGMENT_UNSEL_HOVER = "#1D2E3C"

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

class GLAApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # En son GitHub kontrolünde öğrenilen sunucu sürümü (yerel kontrollerde tekrar ağa gitmemek için önbelleğe alınır)
        self.son_bilinen_sunucu_versiyonu = None

        # --- İKON EKLEME ---
        icon_path = resource_path("app_icon.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)
        
        self.title("GLA Save Manager V2.0")
        self.geometry("620x760")
        self.resizable(False, False)
        self.configure(fg_color=COLOR_BG_MAIN)

        # --- ÜST BAŞLIK VE LOGO ALANI ---
        self.top_panel = ctk.CTkFrame(self, fg_color="transparent")
        self.top_panel.pack(pady=(25, 10), fill="x", padx=30)

        logo_path = resource_path("logo.png")
        if os.path.exists(logo_path):
            pil_img = Image.open(logo_path)
            self.ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(125, 125))
            self.logo_label = ctk.CTkLabel(self.top_panel, image=self.ctk_img, text="")
            self.logo_label.pack(side="left", padx=(10, 20))
        
        self.title_block = ctk.CTkFrame(self.top_panel, fg_color="transparent")
        self.title_block.pack(side="left", fill="both", expand=True)
        
        self.main_title_label = ctk.CTkLabel(self.title_block, text="GLA Logistics", font=FONT_MAIN_TITLE, text_color=COLOR_ACCENT, anchor="center")
        self.main_title_label.pack(fill="x", pady=(15, 0))
        
        self.sub_title_label = ctk.CTkLabel(self.title_block, text="Save & Config Yönetim İstasyonu", font=FONT_SUB_TITLE, text_color=COLOR_TEXT_MUTED, anchor="center")
        self.sub_title_label.pack(fill="x", pady=(2, 0))

        # --- SEKME SİSTEMİ ---
        self.tabview = ctk.CTkTabview(self, width=560, height=490, 
                                      fg_color=COLOR_BG_CARD,
                                      segmented_button_fg_color=COLOR_BG_MAIN,
                                      segmented_button_selected_color=COLOR_ACCENT,
                                      segmented_button_selected_hover_color=COLOR_ACCENT_HOVER,
                                      segmented_button_unselected_color=COLOR_SEGMENT_UNSEL,
                                      segmented_button_unselected_hover_color=COLOR_SEGMENT_UNSEL_HOVER,
                                      text_color="#ffffff")
        self.tabview.pack(padx=30, pady=(10, 15), fill="both", expand=True)
        
        self.tabview._segmented_button.configure(font=FONT_LABEL_BOLD)
        
        self.tab_save = self.tabview.add("SAVE'i KUR")
        self.tab_aktar = self.tabview.add("AYARLARI AKTAR")
        self.tab_yedek = self.tabview.add("YEDEKLE")

        # İlk profil taraması
        self.profil_haritasi = self.bilgisayardaki_profilleri_bul()
        self.görünür_profil_isimleri = list(self.profil_haritasi.keys())

        self.setup_tab_save()
        self.setup_tab_aktar()
        self.setup_tab_yedek()

        # ---- GELİŞTİRİCİ İMZASI ----
        self.label_signature = ctk.CTkLabel(self, text="developed by DrFarid", font=("Segoe UI", 11, "italic"), text_color="#3A4452")
        self.label_signature.pack(side="bottom", pady=8)

        # Odak Kontrolü (Pencereye her tıklandığında sadece bilgisayardaki Save/profil listesi yenilenir - yerel işlem, API isteği yok)
        # NOT: event.widget kontrolü şart! <FocusIn> alt widget'lara (ör. ComboBox açılır listesi)
        # da yayılır. Bu kontrol olmadan, ComboBox'a tıklayıp seçim yaparken liste anlık olarak
        # yeniden oluşturuluyor ve ilk tıklama kayboluyor (2-3. tıklamada algılanma sorunu buradan kaynaklanıyordu).
        self.bind("<FocusIn>", self._pencere_odak_aldi)

        # İlk Açılış Kontrolü
        self.after(100, self.canli_sistem_senkronizasyonu)

    def _pencere_odak_aldi(self, event):
        # Sadece ana pencerenin kendisi odak aldığında yenile; ComboBox, buton gibi
        # alt widget'ların odak almasını (ör. dropdown açılması) yok say.
        if event.widget == self:
            self.listeleri_yenile()

    def hex_to_string(self, hex_str):
        try:
            bytes_object = bytes.fromhex(hex_str)
            return bytes_object.decode("utf-8", errors="ignore")
        except ValueError:
            return None

    def bilgisayardaki_profilleri_bul(self):
        profiller = {}
        if os.path.exists(ETS_PROFILES_YOLU):
            for klasor in os.listdir(ETS_PROFILES_YOLU):
                if os.path.isdir(os.path.join(ETS_PROFILES_YOLU, klasor)):
                    gercek_isim = self.hex_to_string(klasor)
                    if gercek_isim:
                        görünen_ad = f"{gercek_isim} ({klasor})"
                        profiller[görünen_ad] = klasor
        return profiller

    def listeleri_yenile(self):
        eski_kaynak = self.combo_kaynak.get()
        eski_hedef = self.combo_hedef.get()
        eski_yedek_kaynak = self.combo_yedek_kaynak.get()
        eski_yedek_hedef = self.combo_yedek_hedef.get()

        self.profil_haritasi = self.bilgisayardaki_profilleri_bul()
        self.görünür_profil_isimleri = list(self.profil_haritasi.keys())
        
        self.combo_kaynak.configure(values=self.görünür_profil_isimleri)
        self.combo_hedef.configure(values=self.görünür_profil_isimleri)
        self.combo_yedek_kaynak.configure(values=self.görünür_profil_isimleri)
        self.combo_yedek_hedef.configure(values=self.görünür_profil_isimleri)

        if eski_kaynak in self.görünür_profil_isimleri: self.combo_kaynak.set(eski_kaynak)
        else: self.combo_kaynak.set("")
            
        if eski_hedef in self.görünür_profil_isimleri: self.combo_hedef.set(eski_hedef)
        else: self.combo_hedef.set("")
            
        if eski_yedek_kaynak in self.görünür_profil_isimleri: self.combo_yedek_kaynak.set(eski_yedek_kaynak)
        else: self.combo_yedek_kaynak.set("")
            
        if eski_yedek_hedef in self.görünür_profil_isimleri: self.combo_yedek_hedef.set(eski_yedek_hedef)
        else: self.combo_yedek_hedef.set("")

        self.yerel_durumu_guncelle()

    def yerel_durumu_guncelle(self):
        """ Save klasörünün varlığını ve yerel sürümü, en son bilinen sunucu sürümüyle karşılaştırıp
        ekranı günceller. Tamamen yerel bir işlemdir, GitHub'a istek atmaz — en son GitHub
        kontrolünde (açılış veya indirme sırasında) öğrenilen sürüm bilgisini kullanır. """

        # SENARYO: Save klasörü (artık) yok
        if not os.path.exists(YEREL_PROFIL_YOLU):
            if self.son_bilinen_sunucu_versiyonu:
                self.label_durum.configure(text="❌ Save Dosyası Bilgisayarda Bulunamadı!", text_color="#e74c3c")
                self.label_versiyon_bilgi.configure(text=f"Kurulum Hazır! Sunucu Sürümü: v{self.son_bilinen_sunucu_versiyonu} (İndirmek için butona basın)", text_color=COLOR_ERROR)
            else:
                self.label_durum.configure(text="❌ Save Dosyası Bilgisayarda Bulunamadı!", text_color="#e74c3c")
                self.label_versiyon_bilgi.configure(text="Kurulum Hazır! (İndirmek için butona basın)", text_color=COLOR_ERROR)
            return

        yerel_versiyon = self.yerel_versiyon_oku()

        # Sunucu sürümü henüz hiç öğrenilmediyse (ör. GitHub'a hiç ulaşılamadıysa) sadece yerel bilgiyi göster
        if not self.son_bilinen_sunucu_versiyonu:
            self.label_versiyon_bilgi.configure(text=f"Bilgisayarınızdaki Sürüm: v{yerel_versiyon}", text_color=COLOR_TEXT_SOFT)
            return

        try:
            if float(self.son_bilinen_sunucu_versiyonu) > float(yerel_versiyon):
                self.label_durum.configure(text="⚠️ Eski Sürüm Save Dosyası Algılandı!", text_color=COLOR_ORANGE_WARN)
                self.label_versiyon_bilgi.configure(text=f"Sürümünüz: v{yerel_versiyon}  |  Güncel Sunucu Sürümü: v{self.son_bilinen_sunucu_versiyonu}", text_color=COLOR_ORANGE_WARN)
            else:
                self.label_durum.configure(text=f"✅ Save dosyanız tamamen güncel! (v{yerel_versiyon})", text_color=COLOR_SUCCESS)
                self.label_versiyon_bilgi.configure(text=f"Bilgisayarınızdaki Sürüm: v{yerel_versiyon}", text_color=COLOR_TEXT_SOFT)
        except ValueError:
            self.label_versiyon_bilgi.configure(text=f"Bilgisayarınızdaki Sürüm: v{yerel_versiyon}", text_color=COLOR_TEXT_SOFT)

    def canli_sistem_senkronizasyonu(self):
        self.listeleri_yenile()
        self.otomatik_guncelleme_kontrolu()

    # --- TAB 1: SAVE İNDİR ---
    def setup_tab_save(self):
        self.status_card = ctk.CTkFrame(self.tab_save, fg_color=COLOR_BG_CARD_ALT, corner_radius=10)
        self.status_card.pack(pady=20, fill="x", padx=20)

        self.label_durum = ctk.CTkLabel(self.status_card, text="Sunucu kontrol ediliyor, lütfen bekleyin...", font=("Segoe UI", 15, "bold"), text_color=COLOR_WARNING)
        self.label_durum.pack(pady=(15, 5), padx=15)

        self.label_versiyon_bilgi = ctk.CTkLabel(self.status_card, text=f"Bilgisayarınızdaki Sürüm: v{self.yerel_versiyon_oku()}", font=FONT_LABEL_BOLD, text_color=COLOR_TEXT_SOFT)
        self.label_versiyon_bilgi.pack(pady=(0, 15), padx=15)

        # İndirme ilerleme çubuğu (varsayılan olarak gizli, sadece indirme sırasında gösterilir)
        self.progress_bar = ctk.CTkProgressBar(self.status_card, width=460, height=14, corner_radius=7,
                                                fg_color=COLOR_BG_MAIN, progress_color=COLOR_ACCENT)
        self.progress_bar.set(0)

        info_text = "En güncel VTC Save dosyası bilgisayarınıza otomatik entegre edilir. İşlem öncesi eski save klasörünüz temizlenir."
        self.info_box = ctk.CTkLabel(self.tab_save, text=info_text, font=("Segoe UI", 15, "bold"), text_color=COLOR_TEXT_SOFT, wraplength=460, justify="center")
        self.info_box.pack(pady=10)

        # KRİTİK UYARI
        warning_text = "⚠️ UYARI ⚠️"
        self.warning_box = ctk.CTkLabel(self.tab_save, text=warning_text, font=("Segoe UI", 20, "bold"), text_color=COLOR_ERROR, wraplength=460, justify="center")
        self.warning_box.pack(pady=(15, 5))

        warning_text = "Sadece VTC'nin Save dosyasını kullanıyorsanız (başka Save'iniz yoksa) ve oyun içi ayarlarınızın yedeği yoksa, yeni Save'i indirmeden önce 'YEDEKLE' penceresinden ayarlarınızı yedekleyiniz !"
        self.warning_box = ctk.CTkLabel(self.tab_save, text=warning_text, font=("Arial", 17, "bold"), text_color=COLOR_ERROR, wraplength=460, justify="center")
        self.warning_box.pack(pady=(15, 5))

        warning_text = " "
        self.warning_box = ctk.CTkLabel(self.tab_save, text=warning_text, font=("Segoe UI", 20, "bold"), text_color=COLOR_ERROR, wraplength=460, justify="center")
        self.warning_box.pack(pady=(15, 5))

        self.btn_direk_indir = ctk.CTkButton(self.tab_save, text="SAVE'İ İNDİR VE KUR", 
                                             width=320, height=52, 
                                             fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER,
                                             font=FONT_BUTTON_TEXT, corner_radius=8,
                                             command=self.save_indir_ve_kur_onayli)
        self.btn_direk_indir.pack(pady=(10, 25))

    def yerel_versiyon_oku(self):
        if not os.path.exists(YEREL_PROFIL_YOLU) or not os.path.exists(YEREL_VERSIYON_DOSYASI):
            return "0.0"
        try:
            with open(YEREL_VERSIYON_DOSYASI, "r") as f: 
                return f.read().strip()
        except: 
            return "0.0"

    def en_son_release_bilgisini_al(self):
        """ GitHub Releases API üzerinden en güncel release'in sürüm numarasını (tag adından)
        ve save.zip indirme linkini döner.
        Dönüş: {"versiyon": ..., "zip_url": ...} veya hata durumunda {"hata": "rate_limit" | "bulunamadi" | "baglanti"} """
        try:
            yanit = requests.get(GITHUB_API_LATEST_RELEASE, headers=github_istek_basliklari(), timeout=8)
        except Exception:
            return {"hata": "baglanti"}

        if yanit.status_code in (403, 429):
            return {"hata": "rate_limit"}

        if yanit.status_code == 404:
            return {"hata": "bulunamadi"}

        if yanit.status_code != 200:
            return {"hata": "baglanti"}

        veri = yanit.json()
        tag = veri.get("tag_name") or veri.get("name") or ""
        sunucu_versiyon = tag.lstrip("vV").strip()

        indirme_linki = None
        for asset in veri.get("assets", []):
            if asset.get("name") == "save.zip":
                indirme_linki = asset.get("browser_download_url")
                break

        if not sunucu_versiyon or not indirme_linki:
            return {"hata": "bulunamadi"}

        return {"versiyon": sunucu_versiyon, "zip_url": indirme_linki}

    def otomatik_guncelleme_kontrolu(self):
        # Ağ isteği ana arayüz thread'ini bloklamasın diye arka planda çalıştırılır.
        threading.Thread(target=self._otomatik_guncelleme_kontrolu_arkaplan, daemon=True).start()

    def _otomatik_guncelleme_kontrolu_arkaplan(self):
        release_bilgisi = self.en_son_release_bilgisini_al()
        # Arayüz güncellemesi mutlaka ana thread üzerinden yapılmalı
        self.after(0, lambda: self._guncelleme_sonucunu_isle(release_bilgisi))

    def _guncelleme_sonucunu_isle(self, release_bilgisi):
        if "hata" in release_bilgisi:
            hata_turu = release_bilgisi["hata"]
            if hata_turu == "rate_limit":
                self.label_durum.configure(text="⏳ GitHub istek limiti doldu, birazdan tekrar denenecek.", text_color=COLOR_ORANGE_WARN)
            elif hata_turu == "bulunamadi":
                self.label_durum.configure(text="🟡 Henüz yayımlanmış bir Save dosyası bulunamadı.", text_color=COLOR_WARNING)
            else:
                self.label_durum.configure(text="❌ GitHub sunucusuna bağlanılamadı (Çevrimdışı Mod)", text_color="#7f8c8d")
            return

        try:
            self.son_bilinen_sunucu_versiyonu = release_bilgisi["versiyon"]
            self.yerel_durumu_guncelle()
        except:
            self.label_durum.configure(text="❌ GitHub sunucusuna bağlanılamadı (Çevrimdışı Mod)", text_color="#7f8c8d")

    def save_indir_ve_kur_onayli(self):
        cevap = messagebox.askyesno("Emin misiniz?", "Mevcut save klasörünüz silinecek ve bulutdaki güncel save sıfırdan kurulacaktır. Devam etmek istiyor musunuz?")
        if cevap: self.save_indir_ve_kur()

    def save_indir_ve_kur(self):
        try:
            self.label_durum.configure(text="Kurulum yapılıyor, lütfen bekleyin...", text_color=COLOR_WARNING)
            self.update()

            release_bilgisi = self.en_son_release_bilgisini_al()
            if "hata" in release_bilgisi:
                hata_turu = release_bilgisi["hata"]
                if hata_turu == "rate_limit":
                    raise Exception("GitHub istek limiti doldu, lütfen birkaç dakika sonra tekrar deneyin.")
                elif hata_turu == "bulunamadi":
                    raise Exception("Henüz yayımlanmış bir Save Release'i bulunamadı.")
                else:
                    raise Exception("GitHub'a bağlanılamadı. İnternet bağlantınızı kontrol edin.")

            self.son_bilinen_sunucu_versiyonu = release_bilgisi["versiyon"]

            if os.path.exists(YEREL_PROFIL_YOLU): shutil.rmtree(YEREL_PROFIL_YOLU)
            if not os.path.exists(ETS_PROFILES_YOLU): os.makedirs(ETS_PROFILES_YOLU)

            gecici_zip = os.path.join(ETS_PROFILES_YOLU, "temp_save.zip")

            son_yuzde = {"deger": -1}

            self.progress_bar.set(0)
            self.progress_bar.pack(pady=(0, 15), padx=15)

            def indirme_ilerleme(blok_no, blok_boyutu, toplam_boyut):
                if toplam_boyut > 0:
                    yuzde = min(100, int((blok_no * blok_boyutu * 100) / toplam_boyut))
                else:
                    yuzde = 0
                if yuzde != son_yuzde["deger"]:
                    son_yuzde["deger"] = yuzde
                    self.label_durum.configure(text=f"Save indiriliyor... (%{yuzde})", text_color=COLOR_WARNING)
                    self.progress_bar.set(yuzde / 100)
                    self.update()

            # GitHub Release asset'inden zip indirme (her release'in linki o sürüme özeldir)
            urllib.request.urlretrieve(release_bilgisi["zip_url"], gecici_zip, reporthook=indirme_ilerleme)

            self.label_durum.configure(text="Save dosyaları çıkartılıyor...", text_color=COLOR_WARNING)
            self.update()

            with zipfile.ZipFile(gecici_zip, 'r') as zip_ref: zip_ref.extractall(ETS_PROFILES_YOLU)
            if os.path.exists(gecici_zip): os.remove(gecici_zip)

            yeni_surum = self.yerel_versiyon_oku()
            self.label_versiyon_bilgi.configure(text=f"Bilgisayarınızdaki Sürüm: v{yeni_surum}")
            self.label_durum.configure(text=f"✅ Başarıyla Güncellendi! Mevcut Sürüm: v{yeni_surum}", text_color=COLOR_SUCCESS)

            self.progress_bar.pack_forget()
            self.listeleri_yenile()
            messagebox.showinfo("Başarılı", "Konvoy save dosyası başarıyla kuruldu!")
        except Exception as e:
            self.progress_bar.pack_forget()
            self.label_durum.configure(text="❌ Kurulum sırasında hata oluştu.", text_color="#e74c3c")
            messagebox.showerror("Kurulum Hatası", f"Hata: {str(e)}")

    # --- TAB 2: AYAR AKTARIMI ---
    def setup_tab_aktar(self):
        self.card_aktar = ctk.CTkFrame(self.tab_aktar, fg_color=COLOR_BG_CARD_ALT, corner_radius=10)
        self.card_aktar.pack(pady=20, fill="both", expand=True, padx=20)

        ctk.CTkLabel(self.card_aktar, text="PROFİLLER ARASI AYAR AKTARIMI", font=FONT_SECTION_HEADER, text_color="#089672").pack(pady=(20, 15))
        
        ctk.CTkLabel(self.card_aktar, text="Ayarları Alınacak Profil:", font=FONT_LABEL_BOLD, text_color="#627aff").pack(anchor="w", padx=40, pady=(5, 2))
        self.combo_kaynak = ctk.CTkComboBox(self.card_aktar, values=self.görünür_profil_isimleri, width=380, height=36, dropdown_fg_color=COLOR_BG_CARD_ALT, font=FONT_COMBO_TEXT, dropdown_font=FONT_COMBO_TEXT)
        self.combo_kaynak.pack(pady=(0, 15))

        ctk.CTkLabel(self.card_aktar, text="Ayarların Aktarılacağı Profil:", font=FONT_LABEL_BOLD, text_color="#627aff").pack(anchor="w", padx=40, pady=(5, 2))
        self.combo_hedef = ctk.CTkComboBox(self.card_aktar, values=self.görünür_profil_isimleri, width=380, height=36, dropdown_fg_color=COLOR_BG_CARD_ALT, font=FONT_COMBO_TEXT, dropdown_font=FONT_COMBO_TEXT)
        self.combo_hedef.pack(pady=(0, 20))

        self.btn_aktar = ctk.CTkButton(self.card_aktar, text="Seçilen Ayarları Eşitle ve Aktar", 
                                       fg_color=COLOR_ACCENT_DEEP, hover_color=COLOR_ACCENT_DEEP_HOVER,
                                       width=260, height=44, font=FONT_BUTTON_TEXT, corner_radius=6,
                                       command=self.ayarlari_aktar)
        self.btn_aktar.pack(pady=(10, 20))

    def ayarlari_aktar(self):
        görünür_kaynak = self.combo_kaynak.get()
        görünür_hedef = self.combo_hedef.get()

        if not görünür_kaynak or not görünür_hedef:
            messagebox.showerror("Hata", "Lütfen profilleri seçin!")
            return
        if görünür_kaynak == görünür_hedef:
            messagebox.showerror("Hata", "Kaynak ve hedef profil aynı olamaz!")
            return

        kaynak_klasor = self.profil_haritasi[görünür_kaynak]
        hedef_klasor = self.profil_haritasi[görünür_hedef]

        kaynak_yol = os.path.join(ETS_PROFILES_YOLU, kaynak_klasor)
        hedef_yol = os.path.join(ETS_PROFILES_YOLU, hedef_klasor)

        kopyalanan = 0
        for dosya in AYAR_DOSYALARI:
            k_dosya = os.path.join(kaynak_yol, dosya)
            h_dosya = os.path.join(hedef_yol, dosya)
            if os.path.exists(k_dosya):
                shutil.copy2(k_dosya, h_dosya)
                kopyalanan += 1

        if kopyalanan > 0:
            messagebox.showinfo("Başarılı", "Ayarlarınız başarıyla aktarıldı!")
        else:
            messagebox.showwarning("Uyarı", "Kopyalanacak ayar dosyası bulunamadı!")

    # --- TAB 3: YEDEKLEME SİSTEMİ ---
    def setup_tab_yedek(self):
        self.scroll_container = ctk.CTkFrame(self.tab_yedek, fg_color="transparent")
        self.scroll_container.pack(fill="both", expand=True, padx=10, pady=5)

        # Kart 1: Yedek Al
        self.card_yedek_al = ctk.CTkFrame(self.scroll_container, fg_color=COLOR_BG_CARD_ALT, corner_radius=8)
        self.card_yedek_al.pack(fill="x", pady=(5, 10), padx=10)

        ctk.CTkLabel(self.card_yedek_al, text="PROFİL AYARLARINI YEDEKLENEYİN", font=FONT_SECTION_HEADER, text_color=COLOR_SUCCESS).pack(pady=(12, 6))
        self.combo_yedek_kaynak = ctk.CTkComboBox(self.card_yedek_al, values=self.görünür_profil_isimleri, width=360, height=32, dropdown_fg_color=COLOR_BG_CARD_ALT, font=FONT_COMBO_TEXT, dropdown_font=FONT_COMBO_TEXT)
        self.combo_yedek_kaynak.pack(pady=5)
        
        self.btn_yedek_al = ctk.CTkButton(self.card_yedek_al, text="Yedek Oluştur", 
                                           fg_color=COLOR_SUCCESS, hover_color=COLOR_SUCCESS_HOVER, text_color="#ffffff",
                                           height=38, font=FONT_BUTTON_TEXT, command=self.yedek_al)
        self.btn_yedek_al.pack(pady=(5, 12))

        # Kart 2: Yedek Yükle
        self.card_yedek_yukle = ctk.CTkFrame(self.scroll_container, fg_color=COLOR_BG_CARD_ALT, corner_radius=8)
        self.card_yedek_yukle.pack(fill="x", pady=5, padx=10)

        ctk.CTkLabel(self.card_yedek_yukle, text="GEÇMİŞ YEDEKLERDEN GERİ YÜKLEYİN", font=FONT_SECTION_HEADER, text_color=COLOR_SUCCESS).pack(pady=(12, 6))
        self.combo_yedek_hedef = ctk.CTkComboBox(self.card_yedek_yukle, values=self.görünür_profil_isimleri, width=360, height=32, dropdown_fg_color=COLOR_BG_CARD_ALT, font=FONT_COMBO_TEXT, dropdown_font=FONT_COMBO_TEXT)
        self.combo_yedek_hedef.pack(pady=5)
        
        self.btn_yedek_yukle = ctk.CTkButton(self.card_yedek_yukle, text="Yedek Seç ve Yükle", 
                                             fg_color=COLOR_SUCCESS, hover_color=COLOR_SUCCESS_HOVER, text_color="#ffffff",
                                             height=38, font=FONT_BUTTON_TEXT, command=self.yedek_geri_yukle)
        self.btn_yedek_yukle.pack(pady=(5, 12))

        # Alt Buton Klasör Açıcı
        self.btn_klasor_ac = ctk.CTkButton(self.scroll_container, text="📂 Yedek Arşiv Klasörünü Aç (AppData)", fg_color=COLOR_ACCENT_DEEP, hover_color=COLOR_ACCENT_DEEP_HOVER, width=280, height=38, font=FONT_BUTTON_TEXT, command=self.yedek_klasorunu_ac)
        self.btn_klasor_ac.pack(pady=(15, 5))

    def yedek_al(self):
        görünür_profil = self.combo_yedek_kaynak.get()
        if not görünür_profil:
            messagebox.showerror("Hata", "Lütfen profil seçin!")
            return

        klasor_adi = self.profil_haritasi[görünür_profil]
        kaynak_yol = os.path.join(ETS_PROFILES_YOLU, klasor_adi)
        
        if not os.path.exists(YEDEK_DIZINI): os.makedirs(YEDEK_DIZINI)
        
        zaman_damgasi = datetime.now().strftime("%Y-%m-%d_%H-%M")
        profil_temiz_isim = görünür_profil.split(" (")[0]
        profil_yedek_yolu = os.path.join(YEDEK_DIZINI, f"Yedek_{profil_temiz_isim}_{zaman_damgasi}")
        
        if not os.path.exists(profil_yedek_yolu): os.makedirs(profil_yedek_yolu)

        basarili = False
        for dosya in AYAR_DOSYALARI:
            dosya_yolu = os.path.join(kaynak_yol, dosya)
            if os.path.exists(dosya_yolu):
                shutil.copy2(dosya_yolu, os.path.join(profil_yedek_yolu, dosya))
                basarili = True

        if basarili:
            messagebox.showinfo("Başarılı", f"Yedek başarıyla oluşturuldu!\nKlasör: Yedek_{profil_temiz_isim}_{zaman_damgasi}")
        else:
            messagebox.showerror("Hata", "Ayar dosyaları bulunamadı.")

    def yedek_geri_yukle(self):
        görünür_hedef = self.combo_yedek_hedef.get()
        if not görünür_hedef:
            messagebox.showerror("Hata", "Hedef profili seçin!")
            return

        if not os.path.exists(YEDEK_DIZINI) or not os.listdir(YEDEK_DIZINI):
            messagebox.showerror("Hata", "Sistemde kayıtlı hiç AppData yedeği bulunamadı!")
            return

        secilen_yedek_klasor = filedialog.askdirectory(initialdir=YEDEK_DIZINI, title="Geri Yüklemek İstediğiniz Tarihli Yedeği Seçin")
        if not secilen_yedek_klasor: return

        hedef_klasor = self.profil_haritasi[görünür_hedef]
        hedef_yol = os.path.join(ETS_PROFILES_YOLU, hedef_klasor)

        basarili = 0
        for dosya in AYAR_DOSYALARI:
            y_dosya = os.path.join(secilen_yedek_klasor, dosya)
            h_dosya = os.path.join(hedef_yol, dosya)
            if os.path.exists(y_dosya):
                shutil.copy2(y_dosya, h_dosya)
                basarili += 1

        if basarili > 0:
            messagebox.showinfo("Başarılı", "Seçtiğiniz tarihli yedek hedef profile başarıyla yüklendi!")
        else:
            messagebox.showerror("Hata", "Seçilen klasörde geçerli ayar dosyaları bulunamadı.")

    def yedek_klasorunu_ac(self):
        try:
            if not os.path.exists(YEDEK_DIZINI):
                os.makedirs(YEDEK_DIZINI)
            os.startfile(YEDEK_DIZINI)
        except Exception as e:
            messagebox.showerror("Hata", f"Klasör açılamadı: {str(e)}")

if __name__ == "__main__":
    app = GLAApp()
    app.mainloop()