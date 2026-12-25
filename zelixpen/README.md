# ZelixPen

An on-screen drawing and annotation tool written in Python and PyQt6.

## Features

- Freehand drawing, lines, arrows, rectangles, and circles.
- Color and pen width selection.
- Undo, redo, and clear actions.
- Pointer mode for interacting with applications underneath.
- Export drawings as PNG images with transparent backgrounds.

## Installation

On a system with the Zelix package repository configured:

```bash
sudo pacman -Syu zelixpen
zelixpen
```

## Running from source

Requires Python and `python-pyqt6`:

```bash
python main.py
```

Select a drawing tool from the toolbar. Switch to pointer mode to interact with the desktop; select a drawing tool to resume drawing. Window layering and pointer behavior depend on the desktop session.

The package recipe is maintained in [zelix-repo](https://github.com/ZelixOS/zelix-repo/tree/main/zelixpen).

## Languages

English, Turkish, and Spanish are supported. Use the language selector to change the interface; the choice is saved for future sessions. The initial language follows `LC_ALL`, `LC_MESSAGES`, then `LANG`. External command output and native dialogs can follow the system locale.

## ZelixPen 1.2 · Sınıfta kullanım

- Kalem, fosforlu kalem, silgi, lazer, metin ve geometrik şekiller sol kenardaki dikey araç çubuğunda. Çubuğu üstteki tutamaçtan sürükleyebilirsiniz.
  Lazer yalnızca dokunurken görünür. Metin eklemek için konuma dokunun.
- Renklerden birine dokunun veya özel bir renk seçin. Kalınlık sürgüsü
  kalem, silgi, fosforlu kalem ve yazı boyutunu etkiler.
- Zemin listesinden beyaz tahta, kara tahta, çizgili, kareli, noktalı,
  koordinat düzlemi veya porte seçin. PNG, JPEG ve WebP görsellerini
  zemin olarak açabilirsiniz. Silgi sadece çizimleri etkiler.
- **İmleç** modunda opak tahtayı geçici olarak gizleyip masaüstünü kullanın.
  Çizim aracına dönünce sayfa geri gelir. Masaüstü zemininde notlar görünür kalır.
- Sayfa sayacının yanındaki **+** yeni sayfa ekler. **‹** ve **›** ile
  sayfa değiştirin. Her sayfanın kendi geri alma geçmişi vardır.
  Temizlenen çizimleri geri alma düğmesiyle kurtarabilirsiniz.
- Sağ üstteki **−** renk, kalınlık, sayfa ve dosya seçeneklerini gizler.
  **+** ile yeniden açın.
- **PNG** yalnızca açık sayfayı, **PDF** bütün sayfaları kaydeder.
  Masaüstü modunda alttaki uygulamalar dosyaya girmez. PNG zemini
  şeffaftır. PDF görüntüleyicileri şeffaf alanı genellikle beyaz gösterir.
  Ders bitmeden kaydedin. Düzenlenebilir sayfalar oturum kapatılınca silinir.

Kısayollar araç çubuğunda odak varken kullanılabilir. Ctrl+N sayfa ekler,
Ctrl+S PNG kaydeder, Ctrl+Z geri alır, Ctrl+Shift+Z yineler ve Esc çıkar.
