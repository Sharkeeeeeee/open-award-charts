# open-award-charts

**我的這趟機票，用哪一家的里程最省？開源的航空公司里程兌換表資料庫（每個數字都附來源），加上計算器和 MCP server，讓 AI 助理直接幫你比。**

[![CI](https://github.com/Sharkeeeeeee/open-award-charts/actions/workflows/ci.yml/badge.svg)](https://github.com/Sharkeeeeeee/open-award-charts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-informational)
![MCP](https://img.shields.io/badge/MCP-server-blueviolet)

[English](README.md) · 繁體中文

```
$ award-charts price TPE NRT --cabin business

TPE-NRT  1,355 mi (great-circle)  business, one way

 1. Alaska Airlines Atmos Rewards – Partner award chart
    from 15,000 points   [Asia Pacific, 0–1,500 mi]
 2. ANA Mileage Club – ANA International Flight Awards (ANA-operated)
    24,000 miles   [Zone 1 Japan – Zone 3 Asia 1]
 3. JAL Mileage Bank – JAL International Award Tickets
    from 24,000 miles   [Taipei – Tokyo (Narita), Osaka (Kansai), Nagoya (Chubu)]
 4. EVA Air Infinity MileageLands – EVA Air / UNI Air international award tickets
    25,000 miles   [Within Asia]
 ...
```

每家航空的兌換表長得都不一樣：有的看飛行距離、有的看區域、有的列城市、有的只給來回價、有的分淡旺季或分「充足／有限／候補」。手動比較要開十幾個分頁。這個專案把各家**公開**的兌換表整理成同一種 JSON 格式，每張表都標明來源網址和查詢日期，再加上計算器。

- **只用公開資料，不爬網站**：只收航空公司自己公布的兌換表，不抓訂位系統、不用付費 API。沒有公開表的計畫寧可不收，也不亂猜。
- **一個 schema 涵蓋各種表格**：距離級距、區域對區域、機場清單、來回／單程／整趟計價、淡旺季、座位充足程度。見 [`schema/program.schema.json`](src/open_award_charts/data/schema/program.schema.json)。
- **計算器**：算大圓距離、找出每家對應的級距或區域、處理來回票、由便宜排到貴，有現金票價時算出「每點值多少錢」。
- **MCP server**：直接問 Claude、Cursor 等 AI：「台北飛東京商務艙，用哪家里程最划算？」
- **選填即時空位**：填入你自己的 [seats.aero](https://seats.aero) 金鑰即可查詢。

> 本專案與任何航空公司或常客計畫無關。兌換表會變動，轉點數前請務必到航空公司官網確認。

## 目前收錄（v0.1，以台灣出發為主）

| 計畫 | 兌換表 | 計價方式 | 來源 |
| --- | --- | --- | --- |
| 阿拉斯加航空 Atmos Rewards | 合作夥伴（距離 × 區域） | 單程、「起」價 | [alaskaair.com](https://www.alaskaair.com/atmosrewards/content/use-points/award-charts) |
| 阿拉斯加航空 Atmos Rewards | 阿拉斯加／夏威夷航空（北美） | 單程、「起」價 | 同上 |
| 長榮航空 無限萬哩遊 | 長榮／立榮國際線 | 來回，單程為一半 | [evaair.com](https://www.evaair.com/en-global/infinity-mileagelands/mileage-award-program/mileage-redemption/award-ticket/eva-uni-air/) |
| 中華航空 華夏會員 | 華航／華信國際線，充足／有限／稀少候補三級（2026/9/16 起） | 來回，單程為一半 | [china-airlines.com](https://www.china-airlines.com/us/en/member/miles/redeem/reward-ticket.html)、[公告 PDF](https://cms-externalcontent-prod.s3.ap-northeast-1.amazonaws.com/ci/Member/Announcement/RT-zh.pdf) |
| 日本航空 JAL Mileage Bank | JAL 自營國際線（基本哩程、頭等分季） | 單程 | [jal.co.jp](https://www.jal.co.jp/en/jalmile/use/jal/inter/miles_limited.html) |
| 日本航空 JAL Mileage Bank | 寰宇一家（整趟總距離） | 整趟 | [jal.co.jp](https://www.jal.co.jp/en/jalmile/use/partner_air/oneworld/miles.html) |
| 全日空 ANA Mileage Club | ANA 自營國際線（淡／平／旺季） | 來回，單程為一半 | [ana.co.jp](https://www.ana.co.jp/en/ph/amc/international-flight-awards/) |
| 全日空 ANA Mileage Club | 星空聯盟夥伴（區域） | 來回 | [ana.co.jp](https://www.ana.co.jp/en/tw/amc/partner-flight-awards/) |
| 國泰航空 亞洲萬里通 | 國泰自營、單一寰宇一家夥伴 | 單程 | 二手來源，標記 `verified: false`（國泰官網已不公布此表） |

還沒收錄的原因：**聯合航空**、**達美航空**採動態計價，沒有公開表。**Aeroplan** 公布距離級距，但沒列出各區包含哪些國家。**美國航空 AAdvantage** 的夥伴表只放在互動元件裡。**長榮的星空聯盟表**是下載檔，尚未整理。歡迎協助，見 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 安裝

裝好 [uv](https://docs.astral.sh/uv/) 就不用再裝別的。

**命令列**

```sh
uvx --from git+https://github.com/Sharkeeeeeee/open-award-charts award-charts price TPE LAX --round-trip --cash 27000
```

**Claude Code**

```sh
claude mcp add award-charts -- uvx --from git+https://github.com/Sharkeeeeeee/open-award-charts open-award-charts-mcp
```

**Claude Desktop、Cursor、Windsurf**

```json
{
  "mcpServers": {
    "award-charts": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Sharkeeeeeee/open-award-charts", "open-award-charts-mcp"],
      "env": { "SEATS_AERO_API_KEY": "" }
    }
  }
}
```

## 使用方式

```sh
award-charts price TPE NRT --cabin 商務艙                  # 單程
award-charts price TPE LAX -r --cash 27000 --award-cash 4500   # 來回，算每點價值（新台幣）
award-charts price TPE SEA --via NRT                       # 含轉機
award-charts price TPE HND --carrier JL                    # 只看 JAL 自營航班的表
award-charts price KHH HKG --programs eva,china-airlines --json
award-charts programs
```

艙等可用 `economy`、`premium_economy`、`business`、`first`，也可用 `Y`/`W`/`J`/`F` 或 `經濟艙`、`豪華經濟艙`、`商務艙`、`頭等艙`。

MCP 工具：`compare_award_prices`（比價）、`route_info`（距離與所屬區域）、`list_programs`／`get_chart`（瀏覽資料與來源）、`lookup_airport`、`points_value`（每點價值）、`search_award_availability`（seats.aero 空位，需金鑰）。

## 計算方式

1. 距離用大圓距離（英哩），有轉機就逐段加總。航空公司常用票面哩程（TPM），通常稍長，所以離級距邊界 3% 以內會加上提醒。
2. 機場依序比對機場代碼、行政區（例如夏威夷）、國家，找出所屬區域。表格列由上往下比對，第一個符合的列生效，所以「台灣－亞洲(一)」這種特定列會排在「亞洲各航點」之前。
3. 單程表遇到來回會乘以二；來回表只有在航空公司明文規定時才折半算單程（長榮、華航、ANA 自營）；整趟計價表（JAL 寰宇一家）用總距離查表。
4. 有淡旺季或座位等級的表，會列出所有選項，並以最便宜的排第一。

不同計畫的點數價值不同，稅金和燃油附加費也差很多，有現金票價時請看 `value_per_point`。

## seats.aero（選用）

兌換表只告訴你價格，不告訴你有沒有位子。如果你訂閱了 [seats.aero](https://seats.aero) Pro，把金鑰設在 `SEATS_AERO_API_KEY`，`search_award_availability` 就會回傳快取的空位資料。seats.aero 金鑰僅限**非商業用途**，每天約 1,000 次。沒有金鑰時不會送出任何請求。

## 更新兌換表

兌換表一年會改幾次。更新只要發一個小的 JSON PR，附上來源網址和日期；CI 會檢查格式、來源，並跑計算器測試。詳見 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 授權

程式碼採 MIT 授權。兌換表數字是航空公司公布的事實，資料集逐一標明出處。
