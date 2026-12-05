# ASSETS.md

Wymiary w pikselach logicznych (ekran 480x270, w grze skalowany x4). Do gry trafiają pliki o dokładnie tych nazwach i rozmiarach. Brak pliku = prostokąt zastępczy (dźwięk: cisza), więc można dodawać po jednym.

## Generowanie w ChatGPT
- Rozmiary w ChatGPT muszą mieć obie krawędzie podzielne przez 16 (i proporcje nie szersze niż ok. 3:1). Rozmiary docelowe z tego pliku są tylko dla gry, nie dla generowania. Potem `tools/prep_assets.py` kadruje i zmniejsza metodą nearest. Surowe pliki trzymamy w `assets/_raw/` (nie trafiają do gita).
- **Tła:** generuj 1920x1088, skrypt kadruje do 1920x1080 i zmniejsza 4x do 480x270. Pokój wieloekranowy (960 szer.) to dwa osobne obrazy 1920x1088 sklejone obok siebie. W promptach drugiego ekranu opisz, że lewa krawędź ma pasować do prawej krawędzi pierwszego.
- **Sprite'y postaci i rekwizyty:** generuj pojedynczo (jedna poza = jeden obraz) w 1024x1024 na zielonym tle. Skrypt wycina tło, przycina do zawartości, skaluje do komórki z tabeli i składa klatki w spritesheet. Nie generuj całego arkusza naraz, bo ChatGPT nie utrzyma stałych odstępów.
- **Przedmioty 16x16 i ikony UI:** generuj w 512x512, skrypt zmniejsza.
- **Interfejs (`note_paper`, `dialogue_box`):** 1600x1120 (podzielne przez 16), skrypt skaluje do 260x180 lub 440x60 po przycięciu.
- Wspólny opis stylu w każdym prompcie: „dark pixel art, 2D side view, desaturated winter palette, grimy Soviet panel block apartment, Lone Survivor mood”.
- Przezroczystość: sprite generować na jednolitym zielonym tle, skrypt wycina kolor.
- Postać i gracz: ten sam układ klatek w jednym wierszu (spritesheet), klatki obok siebie, bez odstępów.

## Tła (`assets/images/`)
Szerokość = 480 × liczba ekranów, wysokość 270. Podłoga na wysokości y=220.

| Plik | Wymiar | Ekranów |
|---|---|---|
| `bg_mieszkanie.png` | 960x270 | 2 |
| `bg_klatka.png` | 948x270 | 2 (zszyte z korzytarz1/2) |
| `bg_sasiadka.png` | 960x270 | 2 |
| `bg_lazienka.png` | 480x270 | 1 |
| `bg_pralnia.png` | 960x270 | 2 |
| `bg_piwnica.png` | 960x270 | 2 |
| `bg_pokoj7.png` | 480x270 | 1 |

## Sprite'y postaci (`assets/sprites/`)
| Plik | Komórka | Klatki (w jednym wierszu) | Razem |
|---|---|---|---|
| `player.png` | 141x302 | idle 2, walk 6 (cykl dwóch kroków; postać w prawo, w lewo gra odbija); źródło: `images/animacja_3.png`. Gra skaluje do wysokości drzwi w danym pokoju (`player_height` w JSON, domyślnie ok. 95% wysokości drzwi) | 8 (1128x302) |
| `zjawa.png` (Zjawa) | 123x302 | 10 klatek unoszenia się (źródło: `images/zjawa_animacja.png`); gra skaluje do ok. 1,1 wysokości gracza | 10 (1230x336) |
| `images/zjawa_jumpscare.png` | 1672x941 | 1 (twarz na cały ekran w jumpscare) | 1 |

## Przedmioty (`assets/sprites/`, 16x16, 1 klatka)
`item_battery.png`, `item_key_cellar.png`, `item_key_7.png`, `item_fuse_a.png`, `item_fuse_b.png`, `item_fuse_c.png`, `item_note.png`, `item_lighter.png`

## Rekwizyty (`assets/sprites/`)
| Plik | Komórka | Klatki |
|---|---|---|
| `prop_door.png` | 66x112 | 8 (0 = zamknięte ... 7 = otwarte na oścież); używają go wszystkie drzwi |
| `prop_door_korytarz.png` | 72x132 | 8 (jak wyżej); tylko drzwi na korytarzu (klatka), z `drzwi_korytarz_animacja.png` |
| `prop_door7.png` (opcjonalnie) | 66x112 | 8 (jak wyżej); drzwi nr 7 mogą mieć własny wygląd (pole `sprite` w drzwiach w JSON) |
| `prop_szafa.png` | 100x130 (rozmiar w JSON) | 8 (0 = zamknięta ... 7 otwarta na oścież); szafy w mieszkaniu i u sąsiadki, animowane przy otwieraniu |
| `prop_wardrobe.png` (kryjówka) | 40x72 | 2 (zamknięta, ktoś w środku) |
| `prop_mirror.png` | 32x48 | 2 (odbicie gracza, odbicie bez gracza) |
| `prop_radio.png` | 24x16 | 2 (wyłączone, grające) |
| `prop_codelock.png` | 24x32 | 1 |
| `prop_fusebox.png` | 32x40 | 2 (otwarta, zamknięta) |
| `prop_wall.png` (pod graffiti) | 64x32 | 1 |
| `prop_calendar.png` | 16x24 | 1 |

Obiekty interaktywne z `data/rooms/*.json` (pole `sprite`; gdy go nie ma: `item_<przedmiot>` dla podnoszonych, `obj_<id>` dla reszty):

| Plik | Komórka | Klatki | Użycie |
|---|---|---|---|
| `prop_wardrobe.png` | 40x72 | 2 (zamknięta, otwarta / ktoś w środku) | szafy, skrzynie, kryjówki |
| `obj_okno.png` | 32x48 | 1 | okno w mieszkaniu |
| `obj_lozko.png` | 60x30 | 1 | łóżko w pokoju 7 |
| `prop_wall.png`, `prop_calendar.png`, `prop_mirror.png`, `prop_fusebox.png` | jak wyżej | wg tabeli | napis na ścianie, kalendarz, lustro, skrzynka bezpieczników |

Nowy obiekt = nowy wpis w JSON pokoju, a plik graficzny `obj_<id>.png` (rozmiar z pola `size`) podmieni prostokąt automatycznie.

Przesuwany przedmiot (zdarzenie niepokoju) używa tego samego sprite'a co oryginał, tylko w innym miejscu.

## UI (`assets/ui/`)
| Plik | Wymiar | Klatki |
|---|---|---|
| `hud_battery.png` | 24x10 (komórka) | 5 (pusta..pełna) |
| `note_paper.png` | 260x180 | 1 |
| `dialogue_box.png` | 440x60 | 1 |
| `prompt_e.png` | 12x12 | 1 |

Maska światła latarki (stożek, vignette) jest generowana w kodzie i nie wymaga pliku.

## Audio (`assets/audio/`, .ogg)
`step.ogg`, `door_open.ogg`, `door_locked.ogg`, `flashlight_click.ogg`, `radio_static.ogg`, `radio_voice.ogg`, `ambient_flat.ogg` (pętla), `ambient_cellar.ogg` (pętla), `heartbeat.ogg` (pętla), `steps_behind.ogg`, `mirror_hum.ogg`

## Fonty (`assets/fonts/`)
Jeden pikselowy font z polskimi znakami i cyrylicą, licencja OFL (np. Pixelify Sans albo Press Start 2P). Plik: `main.ttf`. Wszystkie napisy, także rosyjskie, renderujemy tym fontem.
