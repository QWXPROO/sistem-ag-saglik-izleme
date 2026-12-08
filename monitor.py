import datetime
import platform
import re
import shutil
import subprocess
import threading
import time

try:
    import keyboard
except ImportError:
    keyboard = None

try:
    import psutil
except ImportError:
    psutil = None

HEDEFLER_DIS = ["8.8.8.8", "1.1.1.1"]
DISK_UYARI_YUZDE = 85.0
RAM_UYARI_YUZDE = 85.0
PING_UYARI_MS = 150.0
KISAYOL_TUSU = "ctrl+alt+m"
LOG_DOSYASI = "sistem_log.txt"
LOG_MAKS_SATIR = 1000  # Bu sayiyi asan en eski satirlar otomatik silinir

ARKA_PLAN_AKTIF = True
KONTROL_ARALIGI_SN = 60
UYARI_TEKRAR_BEKLEME_SN = 300

_son_uyari_zamanlari = {}
_onceki_uyari_vardi_mi = None
_kilit = threading.Lock()


def varsayilan_gateway_bul():
    if platform.system().lower() != "windows":
        return None
    try:
        ps_komut = (
            "Get-NetRoute -DestinationPrefix '0.0.0.0/0' "
            "| Sort-Object RouteMetric "
            "| Select-Object -First 1 -ExpandProperty NextHop"
        )
        sonuc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_komut],
            capture_output=True,
            text=True,
            timeout=5,
        )
        gw = sonuc.stdout.strip()
        if gw and gw != "0.0.0.0":
            return gw
    except Exception:
        pass
    return None


def ping_olc(host):
    is_win = platform.system().lower() == "windows"
    param = "-n" if is_win else "-c"
    komut = ["ping", param, "1", "-w", "1000", host]
    sonuc = subprocess.run(komut, capture_output=True, text=True)

    if sonuc.returncode != 0:
        return False, None

    cikti = sonuc.stdout or ""
    eslesme = re.search(r"(?:time|süre)[=<]\s*(\d+(?:[.,]\d+)?)\s*ms", cikti, re.IGNORECASE)
    if eslesme:
        ms = float(eslesme.group(1).replace(",", "."))
        return True, ms

    return True, None


def log_yaz_ve_temizle(satir):
    """Log satirini ekler ve satir sayisi LOG_MAKS_SATIR sinirini gecerse eskileri siler."""
    try:
        with open(LOG_DOSYASI, "a", encoding="utf-8") as f:
            f.write(satir + "\n")

        with open(LOG_DOSYASI, "r", encoding="utf-8") as f:
            satirlar = f.readlines()

        if len(satirlar) > LOG_MAKS_SATIR:
            kirpilmis = satirlar[-LOG_MAKS_SATIR:]
            with open(LOG_DOSYASI, "w", encoding="utf-8") as f:
                f.writelines(kirpilmis)
    except Exception:
        pass


def sag_ust_bildirim_goster(baslik, mesaj):
    if platform.system().lower() != "windows":
        return

    guvenli_baslik = baslik.replace("'", "''")
    guvenli_mesaj = mesaj.replace("'", "''")
    ps_script = f"""
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime] | Out-Null
    $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
    $textNodes =$template.GetElementsByTagName("text")
    $textNodes.Item(0).AppendChild($template.CreateTextNode('{guvenli_baslik}')) | Out-Null
    $textNodes.Item(1).AppendChild($template.CreateTextNode('{guvenli_mesaj}')) | Out-Null
    $toast = [Windows.UI.Notifications.ToastNotification]::new($template)
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("SistemSaglikIzleme")
    $notifier.Show($toast)
    """
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=6,
        )
    except Exception:
        pass


def sag_ust_kucuk_pencere_goster(baslik, alt_satirlar, uyari_var=False):
    if platform.system().lower() != "windows":
        return

    try:
        import tkinter as tk

        pencere = tk.Tk()
        pencere.overrideredirect(True)
        pencere.attributes("-topmost", True)

        arkaplan = "#161b22"
        vurgu_renk = "#f85149" if uyari_var else "#3fb950"
        baslik_renk = "#ff7b72" if uyari_var else "#79c0ff"

        pencere.configure(bg=arkaplan)

        genislik, yukseklik = 335, 145
        ekran_genislik = pencere.winfo_screenwidth()
        x_pos = ekran_genislik - genislik - 24
        y_pos = 40
        pencere.geometry(f"{genislik}x{yukseklik}+{x_pos}+{y_pos}")

        tk.Frame(pencere, bg=vurgu_renk, width=5).pack(side="left", fill="y")

        icerik = tk.Frame(pencere, bg=arkaplan)
        icerik.pack(side="left", fill="both", expand=True, padx=14, pady=12)

        tk.Label(
            icerik,
            text=baslik,
            fg=baslik_renk,
            bg=arkaplan,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        for satir in alt_satirlar[:3]:
            tk.Label(
                icerik,
                text=satir,
                fg="#e6edf3",
                bg=arkaplan,
                font=("Segoe UI", 9),
                anchor="w",
            ).pack(fill="x", pady=2)

        pencere.after(9500, pencere.destroy)
        pencere.bind("<Button-1>", lambda e: pencere.destroy())
        pencere.mainloop()
    except Exception:
        pass


def yeni_uyari_var_mi(uyarilar):
    simdi_ts = time.time()
    yeni_listesi = []
    for u in uyarilar:
        anahtar = u.split("(")[0].strip()
        onceki_ts = _son_uyari_zamanlari.get(anahtar, 0)
        if simdi_ts - onceki_ts >= UYARI_TEKRAR_BEKLEME_SN:
            _son_uyari_zamanlari[anahtar] = simdi_ts
            yeni_listesi.append(u)
    return len(yeni_listesi) > 0


def kontrol_et(bildirim_ac=True, sadece_degisim_veya_uyarida=False):
    global _onceki_uyari_vardi_mi

    with _kilit:
        simdi = datetime.datetime.now().strftime("%H:%M:%S")
        tarih_saat = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        is_win = platform.system().lower() == "windows"
        kok_dizin = "C:\\" if is_win else "/"
        disk = shutil.disk_usage(kok_dizin)

        toplam_gb = round(disk.total / (1024**3), 1)
        bos_gb = round(disk.free / (1024**3), 1)
        yuzde_dolu = round(((disk.total - disk.free) / disk.total) * 100, 1)

        ram_yuzde = None
        ram_kullanilan_gb = None
        ram_toplam_gb = None
        if psutil is not None:
            try:
                vm = psutil.virtual_memory()
                ram_yuzde = round(vm.percent, 1)
                ram_kullanilan_gb = round(vm.used / (1024**3), 1)
                ram_toplam_gb = round(vm.total / (1024**3), 1)
            except Exception:
                pass

        gw = varsayilan_gateway_bul()
        modem_ok, modem_ms = ping_olc(gw) if gw else (None, None)

        dis_ms_listesi = []
        internet_ok = False
        for h in HEDEFLER_DIS:
            ok, ms = ping_olc(h)
            if ok:
                internet_ok = True
                if ms is not None:
                    dis_ms_listesi.append(ms)

        ort_ping_ms = round(sum(dis_ms_listesi) / len(dis_ms_listesi), 1) if dis_ms_listesi else None

        uyarilar = []
        if yuzde_dolu >= DISK_UYARI_YUZDE:
            uyarilar.append(f"Disk %{yuzde_dolu} dolu")
        if ram_yuzde is not None and ram_yuzde >= RAM_UYARI_YUZDE:
            uyarilar.append(f"RAM %{ram_yuzde} dolu")
        if modem_ok is False:
            uyarilar.append("Modem baglantisi yok")
        if not internet_ok:
            uyarilar.append("Internet baglantisi yok")
        elif ort_ping_ms is not None and ort_ping_ms >= PING_UYARI_MS:
            uyarilar.append(f"Ping yuksek ({ort_ping_ms} ms)")

        uyari_var = len(uyarilar) > 0
        durum_etiketi = "UYARI" if uyari_var else "NORMAL"
        normale_dondu = (_onceki_uyari_vardi_mi is True) and (not uyari_var)
        _onceki_uyari_vardi_mi = uyari_var

        modem_metni = "Bagli" if modem_ok else ("Yok" if modem_ok is None else "Sorun var")
        if not internet_ok:
            ping_metni = "Ping yok"
        elif ort_ping_ms is not None:
            ping_metni = f"Ping {ort_ping_ms:.0f} ms"
        else:
            ping_metni = "Internet aktif"

        ram_log = (
            f"RAM: %{ram_yuzde} ({ram_kullanilan_gb}/{ram_toplam_gb} GB)"
            if ram_yuzde is not None
            else "RAM: psutil yok"
        )

        log_satiri = (
            f"[{tarih_saat}] [{durum_etiketi}] "
            f"Disk: %{yuzde_dolu} ({bos_gb}/{toplam_gb} GB bos) | "
            f"{ram_log} | "
            f"Modem({gw or '-'}): {modem_metni} | {ping_metni}"
            + (f" | Uyari: {', '.join(uyarilar)}" if uyari_var else "")
            + (" | Durum normale dondu" if normale_dondu else "")
        )

        print(log_satiri)
        log_yaz_ve_temizle(log_satiri)

        goster = False
        if bildirim_ac:
            if not sadece_degisim_veya_uyarida:
                goster = True
            elif normale_dondu:
                goster = True
            elif uyari_var and yeni_uyari_var_mi(uyarilar):
                goster = True

        if goster:
            ram_kisa = f"RAM: %{ram_yuzde:.0f}" if ram_yuzde is not None else "RAM: -"
            kaynak_satiri = f"Disk: %{yuzde_dolu:.0f}  ·  {ram_kisa}"
            ag_satiri = f"Modem: {modem_metni}  ·  {ping_metni}"
            if uyari_var:
                durum_satiri = uyarilar[0]
            elif normale_dondu:
                durum_satiri = f"Sorun giderildi, normal ({simdi})"
            else:
                durum_satiri = f"Her şey normal ({simdi})"

            sag_ust_kucuk_pencere_goster(
                f"Sistem Durumu · {durum_etiketi}",
                [kaynak_satiri, ag_satiri, durum_satiri],
                uyari_var=uyari_var,
            )
            sag_ust_bildirim_goster(
                f"Sistem Durumu ({durum_etiketi})",
                f"{kaynak_satiri} | {ag_satiri}",
            )


def arka_plan_dongusu(dur_olayi):
    while not dur_olayi.is_set():
        if dur_olayi.wait(KONTROL_ARALIGI_SN):
            break
        kontrol_et(bildirim_ac=True, sadece_degisim_veya_uyarida=True)


def dinle_ve_calistir():
    print(f"Izleme araci aktif. Kisayol: {KISAYOL_TUSU.upper()} (Cikmak icin Ctrl + C)")
    kontrol_et(bildirim_ac=True, sadece_degisim_veya_uyarida=False)

    dur_olayi = threading.Event()
    if ARKA_PLAN_AKTIF:
        thread = threading.Thread(target=arka_plan_dongusu, args=(dur_olayi,), daemon=True)
        thread.start()

    if keyboard is not None:
        keyboard.add_hotkey(
            KISAYOL_TUSU,
            lambda: kontrol_et(bildirim_ac=True, sadece_degisim_veya_uyarida=False),
        )
    else:
        print("Not: 'keyboard' kutuphanesi bulunamadi.")

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        dur_olayi.set()
        print("\nIzleme araci kapatildi.")


if __name__ == "__main__":
    dinle_ve_calistir()