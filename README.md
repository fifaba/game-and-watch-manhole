# Game & Watch: MANHOLE — Python / tkinter 復刻版 · Remake

[![Play in browser](https://img.shields.io/badge/%E2%96%B6%20play-browser-2ea44f.svg)](https://fifaba.github.io/game-and-watch-manhole/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3.x-3776AB.svg)](https://www.python.org/)
[![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#%E5%9F%B7%E8%A1%8C--run-it)

> 用 Python 內建 `tkinter` 與標準庫合成音效，重製 1981 年任天堂 Game & Watch《MANHOLE》的「火柴人過兩座小橋」。
> A remake of Nintendo's 1981 Game & Watch *MANHOLE* — stick figures crossing two bridges — built with nothing but Python's built-in `tkinter` and standard-library audio synthesis.

---

## ▶ 立即玩 · Play now

| 方式 · How | 連結 · Link | 需要 · Needs |
| :--- | :--- | :--- |
| **瀏覽器版（推薦，手機可玩）**<br>*Browser build (recommended, mobile OK)* | **[fifaba.github.io/game-and-watch-manhole](https://fifaba.github.io/game-and-watch-manhole/)** | 什麼都不用裝 · nothing to install |
| Windows 執行檔 · Windows `.exe` | [Releases](https://github.com/fifaba/game-and-watch-manhole/releases/latest) · 下載 `manhole.exe` 雙擊 | Windows 10/11 |
| 跑原始碼 · From source | `py manhole.py` | Python 3 |

![Gameplay](docs/demo.gif)

<sub>15 秒實際遊戲錄影（GAME A、LV 3、25 分）· 15-second capture of real gameplay.</sub>

---

## 這是什麼 · What this is

**中文**　這是一個單檔 Python 小遊戲：螢幕上（灰綠 LCD 樣式）有上下兩座橋，每座橋各有左右兩個缺口；玩家手上只有一塊橋板（manhole cover），一次只能蓋住一個缺口。火柴人從四個方向走上橋，在踩到缺口前把橋板蓋上去就得分，蓋不到就掉下去，累積三次失誤即遊戲結束。整個畫面、字型、按鍵與音效都在模仿 1981 年掌機的質感。

> **English**　A single-file Python game. On a grey-green LCD-style screen sit two bridges, each with a left and a right gap. You control one manhole cover that can cover exactly one gap at a time. Stick figures walk onto the bridges from four directions; cover the gap before they step into it to score, or they fall — three misses and the game ends. The casing, LCD palette, buttons and beeps all mimic the 1981 handheld.

## 畫面 · Screenshot

![Game & Watch MANHOLE remake running on Windows](docs/screenshot.png)

> 實際執行 `python manhole.py` 的畫面（Windows 11、Python 3、`GAME A` 模式，分數 0002、已失誤 1 次）。橋板正蓋著下橋左缺口，上橋右段有一名火柴人。· Real capture of `python manhole.py` on Windows 11 — `GAME A`, score 0002, one miss; the plank covers the lower-left gap while a walker crosses the upper-right segment.

## 三個版本 · Three builds

| 版本 · Build | 檔案 · File | 說明 · Notes |
| :--- | :--- | :--- |
| 桌面版 · Desktop | `manhole.py` | 參考實作，`tkinter` + `winsound`，含 5 種合成音效。· The reference implementation. |
| 網頁版 · Web | [`docs/index.html`](docs/index.html) | 單檔 HTML5 Canvas，**邏輯與 Python 版一一對應**（同一組座標、45 ms/tick、相同難度公式），只重寫渲染層；WebAudio 方波音效、觸控、`localStorage` 存高分。· Single-file Canvas port: same coordinates, same 45 ms tick, same difficulty formulas — only the renderer is new. |
| Windows `.exe` | `manhole.exe`（Releases） | PyInstaller 打包的單檔視窗程式，給沒有 Python 的人。· One-file windowed build for people without Python. |

網頁版額外支援：手機點四個紅鍵過橋、`M` 靜音、刷新後仍保留最高分。· The web build also supports touch (tap the four red keys), `M` to mute, and keeps the high score across reloads.

## 玩法 · How it plays

**中文**　每組火柴人 1～3 人隨機，從上橋或下橋的左端或右端出發（共四種走法）。火柴人踩到缺口前，缺口必須已被橋板蓋住；同一時刻缺口旁最多只會有一名火柴人，相鄰兩人抵達缺口的間隔依難度控制在 0.2～1.0 秒，因此「永遠來得及救」，輸在判斷而不是手速。每救到一個人得 1 分，每 10 分升一級；`GAME B` 模式起始難度直接 +2 級。

> **English**　Each wave is 1–3 stick figures, spawning from one of four entry points (upper bridge left/right, lower bridge left/right). A gap must already be covered when a walker steps in. The scheduler guarantees at most one walker near any gap at a time, and keeps arrival spacing between 0.2 s and 1.0 s depending on difficulty — so the game is always winnable, and you lose on judgement, not reflexes. 1 point per walker saved, level up every 10 points; `GAME B` starts at difficulty +2.

## 操作 · Controls

| 按鍵 / 操作 · Key | 功能 · Function |
| :--- | :--- |
| `←` `→` `↑` `↓` | 橋板沿軌跡移動到相鄰缺口（畫面不畫軌跡線）· Move the cover along a trajectory to the neighbouring gap (no guide line is drawn) |
| `Insert` / `Delete` | 直接定位左上 `UL` / 左下 `LL` · Jump straight to upper-left / lower-left |
| `PgUp` / `PgDn` | 直接定位右上 `UR` / 右下 `LR` · Jump straight to upper-right / lower-right |
| 滑鼠點紅色圓鍵 · Click a red button | 直接定位到該缺口 · Jump straight to that gap |
| `Space` | 暫停 / 繼續；遊戲結束後重新開始 · Pause / resume; restart after game over |
| 點 `GAME A` / `GAME B` · Click `GAME A` / `GAME B` | 切換標準 / 進階加速模式並重開 · Switch standard / advanced mode and restart |

> 設計上一口氣給了兩套控制：方向鍵是「相對移動」（像掌機的十字鍵），`Insert`/`Delete`/`PgUp`/`PgDn` 是「絕對定位」（像直接按四個角）。比賽或手忙時用絕對定位，練習軌跡感時用方向鍵。
> Two control schemes coexist: arrow keys are *relative* moves (like the original d-pad), while `Insert`/`Delete`/`PgUp`/`PgDn` are *absolute* jumps to a corner. Use absolute when panicking, relative when practising.

## 執行 · Run it

需要 Python 3（官方 Windows / macOS 安裝已內建 `tkinter`；Linux 需 `sudo apt install python3-tk`）。
Requires Python 3. Official Windows/macOS installers bundle `tkinter`; on Linux install `python3-tk`.

```bash
python manhole.py          # Windows: py manhole.py
```

無第三方依賴，無需 `pip install`。No third-party dependencies, no `pip install`.

## 功能特色 · Features

- **缺口安全排程 · Gap-safe scheduler**：缺口旁同時最多 1 人；抵達間隔 0.2～1.0 秒，難度越高越緊。
- **隨機組隊 · Random waves**：每組 1～3 人，四種上橋方向隨機。
- **雙套控制 · Dual control**：軌跡方向鍵 + 絕對定位鍵 + 滑鼠點擊。
- **無縫升級 · Seamless levelling**：升級不彈窗、不中斷（v10 起）。
- **五種合成音效 · Five synthesised SFX**：行走、蓋板成功、跌落、過關、結束；全部由 `wave` 模組即時合成方波，不附音檔。
- **純標準庫 · Stdlib only**：`tkinter` + `wave` + `threading`，跨 Windows / macOS / Linux。
- **邏輯與畫面分離 · Logic/UI split**：`ManholeGameLogic` 不碰 tkinter，可單獨餵 tick 做測試。

## 專案結構 · Repository layout

```
.
├── manhole.py            # 最終版遊戲（= 原 fireboy10.py）· Final game (formerly fireboy10.py)
├── docs/
│   ├── index.html        # 網頁版（GitHub Pages 首頁）· Web build, served by Pages
│   ├── demo.gif          # 15 秒遊戲錄影 · 15-second gameplay GIF
│   ├── screenshot.png    # 桌面版截圖 · Desktop screenshot
│   ├── GAME_DESIGN.md    # 系統拆解：座標、狀態機、難度曲線 · System breakdown
│   └── CHANGELOG.md      # 版本沿革 v7 → v10 · Version history
├── tools/
│   └── capture_gif.py    # 自動遊玩 + 錄製 demo.gif · Auto-play & record the GIF
├── tests/
│   └── test_logic.py     # 無畫面邏輯測試（3 項）· Headless logic tests
├── versions/             # v7–v10 原始快照 · Original snapshots
├── LICENSE               # MIT 授權 · MIT licence
└── README.md
```

跑測試 · Run the tests：`python tests/test_logic.py`（無需 pytest／不需開視窗 · no pytest, no window）

## 難度與計分 · Difficulty & scoring

| 參數 · Parameter | 公式 / 數值 · Formula / value |
| :--- | :--- |
| 邏輯幀率 · Logic tick | 45 ms／tick（約 22.2 ticks/s） |
| 升級 · Level up | 每 10 分 1 級 · every 10 points |
| 進階模式 · Mode B | 基礎等級 `level + 2` |
| 缺口間隔 · Gap interval | `clamp(1.0 − (lv−1) × 0.14, 0.2, 1.0)` 秒 |
| 行走速度 · Walk speed | `min(3.8 + (lv−1) × 0.38, 7.2)` px/tick |
| 場上人數上限 · Max walkers | `min(3 + (lv−1) // 2, 7)` |
| 容錯 · Misses allowed | 3 次；跌落定格 18 ticks（約 0.81 秒） |

## 音效 · Sound

五段音效皆由 `SoundEngine` 用方波 + 線性包絡即時合成（22 050 Hz、16-bit 單聲道），寫入暫存 `.wav` 後交給系統播放器：Windows 用 `winsound`，macOS 用 `afplay`，Linux 依序找 `aplay` / `paplay` / `ffplay`；全都沒有就退回 `root.bell()`。

> All five sounds are synthesised on the fly as square waves with a linear envelope (22 050 Hz, 16-bit mono), written to temp `.wav` files and handed to the platform player: `winsound` on Windows, `afplay` on macOS, then `aplay` / `paplay` / `ffplay` on Linux, falling back to `root.bell()`.

## 版本沿革 · Version history

| 版本 · Ver | 重點 · Highlights |
| :--- | :--- |
| v7 (`fireboy7.py`) | 四鍵直達四個缺口；單橋隨機出人；升級彈窗會中斷遊戲 |
| v8 (`fireboy8.py`) | 方向鍵改為「軌跡移動」；升級彈窗仍在 |
| v9 (`fireboy9.py`) | 加入四向過橋 + 雙套控制（軌跡 + `Ins/Del/PgUp/PgDn`） |
| **v10 (`fireboy10.py` → `manhole.py`)** | **移除升級彈窗，全程不中斷；最終定版** |

細節見 [`docs/CHANGELOG.md`](docs/CHANGELOG.md) · See the changelog for the exact deltas.

## 已知限制 · Known limitations

- 需要桌面圖形環境，不能在無頭伺服器上跑。· Needs a desktop; no headless mode.
- 高分只存在記憶體，關掉就沒了。· High score is in-memory only.
- Linux 沒有 `aplay`/`paplay`/`ffplay` 時音效會退化為系統鈴聲。· On Linux without a player, sound degrades to the system bell.
- 目前只有輕量邏輯測試（`tests/test_logic.py`，3 項），沒有 UI 層自動化。· Only lightweight logic tests exist; the UI layer is untested.

## 致敬與授權 · Credits & license

**中文**　《MANHOLE》(1981) 與 Game & Watch 為任天堂（Nintendo）之商標與作品，本專案是非商業的學習／致敬實作，與任天堂無任何關聯。**程式碼以 [MIT License](LICENSE) 釋出**，可自由使用、修改、再散布；但授權僅涵蓋本倉庫的原始碼，不含任天堂的名稱、美術與商標——商業使用前請先更名換皮。

> **English**　*MANHOLE* (1981) and Game & Watch are Nintendo trademarks and works. This is a non-commercial study/fan tribute with no affiliation to Nintendo. **The code is released under the [MIT License](LICENSE)** — free to use, modify and redistribute; the licence covers this repository's source code only, not Nintendo's names, artwork or trademarks. Re-skin and rename before any commercial use.
