# LegoSorter (Sortownik)

Rozpoznawanie klocków LEGO na biurku — **PC Windows + kamera USB** (Faza 0).  
Bez mechaniki i bez serw. Ten sam kod pójdzie później na Raspberry Pi, a serwa przez **Arduino Leonardo** (PWM) — dopiero w fazie z drukiem.

## Wymagania

- **Python 3.11+**
- Kamera USB (UVC)
- Biały papier A4 + lampka biurkowa

## Instalacja (Windows)

W PowerShell / cmd, w katalogu repo (`D:\git\LegoSorter`):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Stanowisko

1. Podłącz kamerę USB.
2. Połóż biały papier, klocek na środku kadru.
3. Kamera ~15–25 cm nad papierem, stałe światło lampki.
4. Na start unikaj klocków białych / transparentnych.

## Uruchomienie

```bat
python -m sortownik --desk
```

| Klawisz | Działanie |
|---|---|
| Spacja | zapisz zdjęcie do `captures/` |
| `a` | auto-zapis przy stabilnym klocku |
| `q` | wyjście |

Podgląd w terminalu: `kolor=…  kształt=…`

### Test bez kamery (mock)

```bat
python -m sortownik --desk --mock --once --scenario blue_square
```

Inne scenariusze: `red_rect`, `yellow_round`, `green_small`.

## Konfiguracja (`config.yaml`)

Domyślnie pod Fazę 0 (PC + USB):

```yaml
desk_mode: true
camera:
  backend: opencv
  opencv_index: 0
```

- Zła kamera → ustaw `opencv_index: 1` (albo `2`).
- Tryb klasyfikacji: `mode: shape` albo `mode: color` (aliasy: `shape_groups`, `color_only`).
- Serwo wyłączone (`servo.disabled: true`) — mock serwa jest w kodzie na później.
- **Arduino Leonardo** + osobne zasilanie serw: dopiero gdy będzie mechanika (nie potrzebne na biurku).

## Co dalej

| Faza | Sprzęt | Soft |
|---|---|---|
| **0 — teraz** | PC + USB | `python -m sortownik --desk` |
| **1** | Raspberry Pi 5 + Cam 3 | ten sam `--desk`, `camera.backend: picamera2` |
| **2** | druk + serwo + Leonardo | `desk_mode: false`, sterowanie PWM przez Arduino |

## Struktura

```
LegoSorter/
  README.md
  requirements.txt
  config.yaml
  sortownik/          # pakiet Python
  captures/           # zdjęcia datasetu (gitignored)
```
