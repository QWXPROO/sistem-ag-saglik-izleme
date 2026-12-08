\# Sistem \& Ağ Sağlık İzleme Aracı



BT Destek, Sistem ve Ağ operasyonlarına yönelik geliştirilmiş; sistem kaynaklarını ve ağ bağlantısını tek kısayolla kontrol eden, sorun ve durum değişimlerinde otomatik uyarı üreten masaüstü izleme aracı.



\## Özellikler

\- \*\*Anlık Durum Kartı (`Ctrl + Alt + M`):\*\* Kısayola basıldığında ekranın sağ üst köşesinde sade bir bilgi kartı ve Windows bildirimi gösterir.

\- \*\*Arka Plan İzleme \& Durum Değişimi:\*\* Arka planda periyodik kontrol yapar; eşik aşımı/ağ sorunu oluştuğunda ve sorun düzelip normale döndüğünde bilgilendirir.

\- \*\*Sistem Kaynak Kontrolü:\*\* Disk doluluğunu ve RAM kullanımını ölçer.

\- \*\*Ağ \& Gecikme (Ping) Testi:\*\* Yerel ağ geçidini (modem/router) otomatik bulup bağlantıyı doğrular; harici DNS hedeflerine (`8.8.8.8`, `1.1.1.1`) ping atarak gecikme süresini (`ms`) hesaplar.

\- \*\*Otomatik Log Yönetimi:\*\* Kayıtları `sistem\_log.txt` dosyasına yazar ve belirlenen satır sınırını aştığında en eski kayıtları otomatik temizler.



\## Kurulum ve Çalıştırma



\### Kolay Yöntem (Windows)

1\. Projeyi bilgisayarınıza indirin.

2\. \*\*`baslat.bat`\*\* dosyasına çift tıklayın (gerekli paketler kurulur ve araç başlar).

3\. İstediğiniz an \*\*`Ctrl + Alt + M`\*\* tuşlarına basarak sağ üstte durum kartını açın.



\### Manuel Yöntem (Terminal)

```bash

pip install -r requirements.txt

python monitor.py

