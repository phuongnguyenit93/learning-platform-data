# Ánh xạ tài khoản sổ cái vào chỉ tiêu báo cáo tập đoàn và chiều phân tích cần thiết

## 1. Bài toán nghiệp vụ và mục tiêu

Các công ty thành viên thường lập sổ kế toán theo **tài khoản G/L** của mình, trong khi tập đoàn cần một bộ chỉ tiêu tài chính thống nhất để hợp nhất và phân tích. Một số công ty có hệ thống tài khoản giống nhau, công ty khác có tài khoản hoặc cách chi tiết hóa khác nhau. Bởi vậy không thể mặc định **mã G/L của công ty = mã chỉ tiêu báo cáo tập đoàn**.

Trong **SAP S/4HANA for Group Reporting**, chỉ tiêu báo cáo tập đoàn thường được mô hình hóa bằng **financial statement item (FS item)**. Quy trình tiếp nhận số liệu kế toán hoặc dữ liệu được thu thập sẽ xác định FS item thích hợp, đồng thời giữ các chiều cần thiết như **consolidation unit, partner unit, subitem, profit center, segment, loại tiền, kỳ và phiên bản hợp nhất**. Các FS item tiếp tục được tổ chức theo **reporting hierarchy** để lên báo cáo; sau đó dữ liệu có thể trải qua đối chiếu nội bộ, chuyển đổi tiền tệ và bút toán hợp nhất.

Đây là bài trong chương **Báo cáo tập đoàn** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ SAP trong tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là thiết kế và kiểm chứng **cầu nối từ kế toán pháp nhân sang chỉ tiêu tập đoàn**, có khả năng truy ngược đến chứng từ nguồn.

Sau khi học, người học có thể:

1. Phân biệt **G/L account**, **FS item**, **reporting hierarchy** và **đối tượng hợp nhất**.
2. Lập bảng mapping từ chart of accounts của công ty thành viên sang bộ FS item chung, có phạm vi và thời gian hiệu lực rõ ràng.
3. Quy định chiều bắt buộc cho báo cáo, biến động tài sản và đối chiếu liên công ty.
4. Kiểm chứng tổng nguồn FI với dữ liệu được release/thu thập cho Group Reporting theo **đúng đơn vị, kỳ, tiền tệ, phiên bản và mức xử lý**.
5. Phát hiện trường hợp **tổng bằng nhau nhưng phân loại sai**, thiếu partner unit, đảo dấu, mất breakdown hoặc chuyển sai kỳ.

> Bài dùng mã công ty, FS item, tài khoản và tiền tệ **giả định**. Tên ứng dụng, nhiệm vụ trong data monitor, cơ chế source mapping và các trường bổ sung thay đổi theo phiên bản SAP, phương án triển khai và cấu hình của doanh nghiệp.

## 2. Kiến trúc dữ liệu: nguồn FI, chỉ tiêu FS và cấp báo cáo

### 2.1. Ba lớp không được đánh đồng

| Lớp dữ liệu | Đối tượng | Nhiệm vụ | Ví dụ |
|---|---|---|---|
| **Sổ cái pháp nhân** | G/L account, company code, fiscal year, ledger, journal entry line | Ghi nhận nghiệp vụ theo hệ thống tài khoản và chính sách kế toán của từng công ty | G/L 131100 – phải thu nội bộ tại C100 |
| **Dữ liệu Group Reporting** | Consolidation unit, FS item, kỳ/phiên bản, loại tiền, partner và các chiều chi tiết | Chuẩn hóa số liệu và thực hiện tác vụ hợp nhất theo mô hình tập đoàn | FS 122000 – phải thu liên công ty, partner CU_B |
| **Trình bày báo cáo** | FS item hierarchy, báo cáo B/S, P&L, các lát cắt phân tích | Nhóm và hiển thị FS item theo cấu trúc báo cáo | Nhánh “Tài sản ngắn hạn → Phải thu nội bộ” |

**FS item là chỉ tiêu phục vụ mô hình hợp nhất**, không nhất thiết là một G/L riêng. Nhiều G/L cùng bản chất có thể được map vào một FS item; ngược lại, một G/L chứa nhiều bản chất kế toán có thể phải được **tách hoặc tái phân loại có căn cứ** trước khi báo cáo. Chỉ đổi tên một G/L trên hierarchy không tự giải quyết được dữ liệu thiếu.

**Financial Statement Version (FSV)** trong báo cáo tài chính FI và **FS item hierarchy** của Group Reporting cũng không phải cùng một cấu hình, dù đều hỗ trợ trình bày báo cáo. Việc một tài khoản xuất hiện đúng trong FSV không chứng minh nó đã có mapping hợp lệ sang FS item.

### 2.2. Luồng tổng quát

~~~mermaid
flowchart TD
    A["FI / Universal Journal hoặc dữ liệu nguồn khác"] --> B["Đối chiếu scope, ledger, company và kỳ"]
    B --> C["Map G/L sang FS item và chuẩn hóa chiều"]
    C --> D["Release hoặc Data Collection vào Group Reporting"]
    D --> E["Kiểm tra dữ liệu trong Data Monitor"]
    E --> F["Chuyển đổi tiền tệ, chuẩn hóa và đối chiếu liên công ty"]
    F --> G["Bút toán hợp nhất theo quy tắc và Consolidation Monitor"]
    G --> H["Báo cáo theo FS item hierarchy / các chiều phân tích"]
    H --> I["Drill-down và truy ngược chứng từ nguồn"]
~~~

Tên và thứ tự tác vụ cụ thể phụ thuộc thiết kế **consolidation version**, phạm vi dữ liệu, integrated group reporting hay data collection. Không phải dữ liệu nào cũng được map trực tiếp từ ACDOCA, và không phải mọi thao tác đều diễn ra trong cùng một màn hình.

### 2.3. Khóa dữ liệu mà người kiểm thử phải nắm

Một dòng đã vào Group Reporting có thể được phân tích theo:

~~~text
Consolidation Version
+ Fiscal Year / Period
+ Consolidation Unit
+ FS Item
+ Subitem / Subitem Category (khi được yêu cầu)
+ Partner Unit (đối với khoản mục liên công ty)
+ Profit Center, Segment, Functional Area hoặc custom dimensions (nếu cấu hình)
+ Currency Type / Currency
+ Posting Level / Audit Trail / Data Source phù hợp
~~~

Đây là **mô hình khóa kiểm thử khái niệm**, không phải danh sách khóa kỹ thuật bất biến của một bảng SAP. Nhiều chiều có thể không được cấu hình hoặc không bắt buộc ở mọi FS item. Nếu thiếu partner unit tại khoản phải thu nội bộ, chỉ tiêu tổng có thể còn đúng nhưng hệ thống không đủ dữ kiện để đối chiếu và loại trừ đối ứng.

## 3. Phân tích dữ liệu G/L trước khi ánh xạ

### 3.1. Đừng bắt đầu từ danh sách tài khoản một cách cô lập

Một G/L có thể được dùng khác nhau tùy công ty, nghiệp vụ và thời điểm. Trước khi map, xác minh:

| Thông tin nguồn | Điều phải kiểm | Hậu quả khi bỏ qua |
|---|---|---|
| Chart of accounts và company code | G/L thuộc chart nào, company nào, có dùng cùng mã nhưng khác ý nghĩa không? | Map nhầm khoản mục giữa các pháp nhân |
| G/L account type/nhóm tài khoản | B/S hay P&L, chi phí/doanh thu/tài sản/nợ phải trả | Đưa chi phí vào tài sản, làm sai B/S và P&L |
| Account master và tên nội dung | Bản chất kế toán, field status, reconciliation account nếu có | Suy luận từ mã hoặc tên không đầy đủ |
| Ledger và accounting principle | Số liệu lấy từ 0L hay ledger khác, có adjustment ledger hoặc dữ liệu song song không? | Cộng trùng hoặc thiếu số liệu |
| Company code và fiscal period | Phạm vi pháp nhân, ngày ghi sổ, năm tài chính, kỳ đặc biệt | Map đúng tài khoản nhưng lấy nhầm kỳ |
| Document / local / group currency | Cột số tiền nào dùng cho bước đối chiếu? | Trộn số USD, VND, EUR |
| Profit center, segment, functional area | Những chiều đang có trên nguồn FI hay phải dẫn xuất/thu thập? | Không thể tạo báo cáo theo đơn vị quản trị |
| Trading partner / counterparty | Có đủ thông tin đối tượng liên công ty và mapping sang consolidation unit? | Không thể match cặp phải thu/phải trả nội bộ |
| Nguồn chứng từ | Journal entry, SD billing, goods movement, settlement, FI manual posting | Không truy ngược được nguyên nhân |

Trong SAP S/4HANA, dữ liệu FI/CO có thể đến từ **Universal Journal (ACDOCA)** cùng các tham chiếu nguồn. Nên lấy bằng ứng dụng/báo cáo được hỗ trợ và hiểu bộ lọc, thay vì kết luận chỉ từ một bảng. Hệ thống ECC hoặc Group Reporting nhận upload từ đơn vị ngoài SAP có cơ chế thu thập khác.

### 3.2. Phân loại tài khoản theo bản chất báo cáo

| Nhóm G/L nguồn | FS item mục tiêu thường cần | Chiều đặc biệt cần cân nhắc |
|---|---|---|
| Tiền mặt, tiền gửi | Cash / Cash equivalents | Đơn vị, tiền tệ, phân loại theo chính sách |
| Phải thu khách hàng ngoài tập đoàn | Trade receivables – external | Khách hàng, aging nếu báo cáo yêu cầu, segment |
| Phải thu công ty trong tập đoàn | Intercompany receivables | **Partner unit**, loại giao dịch và khả năng đối chiếu |
| Hàng tồn kho | Inventory | Nhóm vật tư, profit center hoặc chiều phân tích khác khi cần |
| Tài sản cố định | PPE / Intangibles | **Movement/subitem** nếu cần báo cáo tăng giảm |
| Phải trả nhà cung cấp ngoài tập đoàn | Trade payables – external | Kỳ hạn hoặc nhóm đối tượng theo yêu cầu |
| Phải trả nội bộ | Intercompany payables | **Partner unit**, loại quan hệ nội bộ |
| Vốn, lợi nhuận giữ lại | Equity / Retained earnings | Movement/subitem, loại biến động vốn nếu áp dụng |
| Doanh thu | Revenue | Profit center, segment, functional area tùy yêu cầu |
| Giá vốn, chi phí | COGS, selling/admin expenses | Functional area hoặc cost center-derived dimensions nếu cần |

Không phải mọi tài khoản thuộc cùng nhóm phải dùng một FS item duy nhất. Ví dụ khoản phải thu thương mại và khoản cho vay nội bộ có thể cần **hai chỉ tiêu** và logic loại trừ khác nhau, dù cả hai đều có partner unit.

## 4. Thiết kế ánh xạ G/L → FS item

### 4.1. Quy tắc ở cấp account và quy tắc phát sinh ở cấp line item

Một bảng mapping tốt cần trả lời cả **tài khoản nào đi vào chỉ tiêu nào** và **các chiều nào đi kèm**. Tối thiểu phải ghi:

| Trường cấu hình/thiết kế | Ví dụ nội dung |
|---|---|
| Source system, chart of accounts | SAP system A, operational COA_VN |
| Company code hoặc phạm vi đơn vị | C100, C200; hoặc danh sách pháp nhân được duyệt |
| Source G/L account | 131100 |
| Target FS item | 122000 – Intercompany receivables |
| FS item type và nhánh báo cáo | Balance sheet – Assets |
| Quy tắc dấu | Nợ (+), Có (−) trong bảng kiểm thử; báo cáo có thể hiển thị khác |
| Consolidation unit | C100 → CU_A qua mapping tổ chức |
| Partner unit | Trading partner → consolidation unit, bắt buộc cho loại khoản mục này trong ví dụ |
| Subitem/movement | Nếu FS item yêu cầu breakdown, chỉ định nguồn hoặc cách phân bổ |
| Profit center/segment | Giữ từ nguồn, dẫn xuất hợp lệ hoặc báo ngoại lệ |
| Ledger, currency, version, period | Xác định scope số liệu để tránh cộng sai |
| Hiệu lực và trạng thái | Valid-from/to; DRAFT, APPROVED, EXPIRED theo quy trình |
| Người phê duyệt và bằng chứng | Group Accounting, FI functional, test/transport reference |

Nếu hai pháp nhân dùng **hai chart of accounts khác nhau**, mapping có thể là **nhiều G/L nguồn → cùng FS item**. Nếu cùng mã 331000 nhưng ở một công ty là phải trả bên ngoài, ở công ty khác là phải trả liên công ty, phải xét **ngữ cảnh COA và nghĩa tài khoản**; không đặt một rule toàn cục chỉ theo chuỗi mã.

### 4.2. Mapping không thay thế dữ liệu phân tích

Ví dụ: G/L 131100 đã được map sang FS item **122000 – phải thu nội bộ**. Một dòng phải thu 40 triệu từ CU_A đối với CU_B cần có:

~~~text
Consolidation Unit : CU_A
FS Item            : 122000 (IC receivables)
Amount             : +40 (triệu VND)
Partner Unit       : CU_B
Fiscal Period      : 2026/11
Version            : V_ACT (mã minh họa)
~~~

Nếu chỉ có FS item và amount mà **không có partner unit**, báo cáo tổng phải thu nội bộ vẫn có thể hiện **40**, nhưng quy tắc đối chiếu cặp CU_A ↔ CU_B không biết đối tượng đối ứng. Cần xác minh nguồn trading partner, mapping business partner ↔ consolidation unit, dữ liệu master hoặc cách nhập bổ sung theo thiết kế. **Không tự suy partner unit từ company code hiện tại**.

Một G/L chứa cả phải thu ngoài tập đoàn lẫn phải thu nội bộ có thể cần:

1. Bổ sung trường đối tác/mapping theo từng dòng nếu quy tắc FS-item determination hỗ trợ điều kiện đó.
2. Tách G/L nghiệp vụ hoặc dùng quy trình phân loại lại có phê duyệt.
3. Thu thập dữ liệu bổ sung từ bên ngoài khi nguồn FI thiếu và thiết kế cho phép.

**Không mặc định một quy tắc G/L → FS item một-một có thể chia chính xác một G/L “hỗn hợp” thành nhiều FS item** nếu nguồn không có thuộc tính phân biệt.

### 4.3. FS item master data, breakdown category và hierarchy

FS item không chỉ có mã và tên; tùy mô hình dữ liệu, có thể có **loại chỉ tiêu (B/S, P&L, statistical, v.v.), breakdown category, thuộc tính liên quan đến elimination, validation, reporting hierarchy**.

- **Breakdown category** giúp xác định những chiều phân rã nào cần/được phép có trên FS item. Ví dụ FS item phải thu nội bộ có thể yêu cầu **partner unit**; FS item tài sản cố định có thể cần **subitem/movement** cho bảng tăng giảm. Cấu hình thực tế phải kiểm trên master data và rule áp dụng.
- **FS item hierarchy** nhóm các FS item thành mục báo cáo như Tài sản ngắn hạn, Nợ phải trả, Doanh thu, Giá vốn. Nó **không sinh tự động dữ liệu partner hoặc movement còn thiếu**.
- **Subitem/subitem category** hỗ trợ phân tích luồng biến động hoặc phân rã số dư theo yêu cầu mô hình; không dùng một subitem “Others” cho tất cả để vượt validation.
- Một số chỉ tiêu dùng cho **bút toán hợp nhất, tính toán hoặc số dư dẫn xuất**, không nên map trực tiếp từ bất kỳ G/L nào nếu thiết kế quy định chúng được hệ thống tạo sau.

## 5. Những chiều phân tích cần được giữ qua chuỗi dữ liệu

| Chiều | Nguồn xác định điển hình | Tình huống cần dùng | Kiểm thử quan trọng |
|---|---|---|---|
| **Consolidation unit** | Mapping company code/pháp nhân hoặc đơn vị từ hệ ngoài | Mọi dữ liệu thuộc phạm vi hợp nhất | Đúng đơn vị, không lặp source, đúng hiệu lực |
| **Consolidation group** | Cấu trúc sở hữu và phạm vi group theo kỳ/phiên bản | Lập báo cáo cho từng tập hợp đơn vị | Không lấy dữ liệu công ty ngoài phạm vi |
| **FS item** | Rule mapping G/L hoặc dữ liệu thu thập hợp lệ | Mọi chỉ tiêu B/S và P&L | Không unmapped, không nhầm P&L với B/S |
| **Partner unit** | Trading partner, business partner/master và mapping | Intercompany receivables/payables, sales/purchases, loans | Hai chiều đối ứng có cùng partner và số liên quan |
| **Subitem / movement** | Account assignment, asset movement, posting logic, mapping bổ sung | PPE, equity, cash flow và schedule | Tổng movements khớp closing balance theo rule |
| **Profit center** | FI/CO line, material, sales, order/derivation | Phân tích lợi nhuận từng mảng | Không rơi vào “blank” khi báo cáo yêu cầu |
| **Segment** | Accounting line/derivation được duyệt | Thuyết minh segment/reporting segment | Không tùy tiện ghép segment với company code |
| **Functional area** | Functional expense determination khi có | P&L theo chức năng | COGS/Selling/Admin đúng phân loại |
| **Currency type/currency** | Local, group, transaction currency và currency translation | Báo cáo multi-currency | Cùng đơn vị tiền, ngày và conversion logic |
| **Fiscal year/period/version** | Kỳ FI và kỳ consolidation, phiên bản dữ liệu | So actual, budget hoặc consolidation scenario | Không trộn thời gian/phiên bản |
| **Posting level/audit trail** | Phân loại nguồn và bút toán tập đoàn | Phân biệt số liệu nguồn và điều chỉnh/elimination | Không cộng lại cùng một adjustment hoặc release |

Trong một mô hình Group Reporting, một số chiều có thể là **đặc tính chuẩn**, số khác được thêm hoặc dẫn xuất theo thiết kế. Tên trường có thể thay đổi. Điểm kiểm nghiệm thu là **giữ đủ chiều được yêu cầu bởi nghiệp vụ và breakdown category**, đồng thời có cách truy ngược kết quả của rule.

## 6. Ví dụ đầy đủ: hai công ty cùng nhóm, đối chiếu số dư và partner

### 6.1. Bộ dữ liệu giả định

Tập đoàn **GRP_01** có hai consolidation unit:

- Company code **C100** → **CU_A**.
- Company code **C200** → **CU_B**.

Hai công ty dùng cùng chart of accounts trong ví dụ, cùng **VND**, kỳ **11/2026**, version minh họa **V_ACT**, số tiền trong các bảng tính bằng **triệu VND**. Các dòng là **số dư và số phát sinh ròng đã chuẩn hóa để cân đối** theo quy ước kiểm tra: **Nợ dương (+), Có âm (−)**. Để tập trung vào mapping và partner, ví dụ **không có quy đổi ngoại tệ, chênh lệch chính sách, giao dịch bán hàng nội bộ trong kỳ, phần lợi ích cổ đông thiểu số hoặc bút toán hợp nhất khác**. Các khoản liên công ty là số dư còn mở, có đối ứng xác nhận.

| G/L nguồn (mã giả định) | Tên tài khoản | FS item đích (mã giả định) | CU_A | CU_B |
|---|---|---|---:|---:|
| 111000 | Tiền và tương đương tiền | **111000 – Cash** | +300 | +180 |
| 131000 | Phải thu khách hàng ngoài tập đoàn | **121000 – External AR** | +90 | +70 |
| 131100 | Phải thu liên công ty | **122000 – Intercompany AR** | +40 | +10 |
| 156000 | Hàng tồn kho | **131000 – Inventory** | +180 | +120 |
| 211000 | Tài sản cố định | **151000 – PPE** | +200 | +80 |
| 331000 | Phải trả nhà cung cấp ngoài tập đoàn | **211000 – External AP** | −100 | −60 |
| 331100 | Phải trả liên công ty | **212000 – Intercompany AP** | −10 | −40 |
| 411000 | Vốn/lợi nhuận giữ lại đầu kỳ trong ví dụ | **311000 – Equity** | −640 | −310 |
| 511000 | Doanh thu bên ngoài | **411000 – External Revenue** | −220 | −150 |
| 632000 | Giá vốn hàng bán | **511000 – COGS** | +100 | +75 |
| 642000 | Chi phí quản lý | **611000 – Admin expense** | +60 | +25 |
| **Tổng số dư đã chuẩn hóa** | | | **0** | **0** |

**Kiểm tra cân bằng trên nguồn:**

~~~text
CU_A:
  Assets              = 300 + 90 + 40 + 180 + 200 = 810
  Liabilities         = -100 - 10                   = -110
  Equity              = -640
  Revenue             = -220
  Cost & expense      = 100 + 60                   = +160
  Check               = 810 - 110 - 640 - 220 + 160 = 0

CU_B:
  Assets              = 180 + 70 + 10 + 120 + 80   = 460
  Liabilities         = -60 - 40                    = -100
  Equity              = -310
  Revenue             = -150
  Cost & expense      = 75 + 25                    = +100
  Check               = 460 - 100 - 310 - 150 + 100 = 0
~~~

Quy ước dấu trên là **quy ước kiểm tra ví dụ**. Ở một báo cáo hiển thị theo dấu tự nhiên (nợ phải trả/doanh thu là số dương), hệ thống có thể đảo dấu để trình bày. Không tự sửa dấu dữ liệu nguồn khi chưa hiểu quy tắc display/sign của báo cáo.

### 6.2. Tổng hợp FS item trước bút toán hợp nhất

| FS item | CU_A | CU_B | Tổng trước điều chỉnh |
|---|---:|---:|---:|
| 111000 Cash | +300 | +180 | **+480** |
| 121000 External AR | +90 | +70 | **+160** |
| 122000 Intercompany AR | +40 | +10 | **+50** |
| 131000 Inventory | +180 | +120 | **+300** |
| 151000 PPE | +200 | +80 | **+280** |
| 211000 External AP | −100 | −60 | **−160** |
| 212000 Intercompany AP | −10 | −40 | **−50** |
| 311000 Equity | −640 | −310 | **−950** |
| 411000 External Revenue | −220 | −150 | **−370** |
| 511000 COGS | +100 | +75 | **+175** |
| 611000 Admin expense | +60 | +25 | **+85** |
| **Tổng** | **0** | **0** | **0** |

Các tổng sau mapping phải khớp tổng nguồn **cùng scope và cùng currency**. Tuy nhiên, **tổng bằng 0 không tự bảo đảm từng FS item đúng**: chuyển nhầm 40 triệu từ Intercompany AR sang External AR vẫn giữ tổng bằng 0 nhưng làm sai báo cáo và loại trừ nội bộ.

### 6.3. Giữ partner unit để đối chiếu liên công ty

Với FS item 122000 và 212000, thiết kế ví dụ yêu cầu partner unit:

| Đơn vị ghi sổ | FS item | Partner unit | Số dư triệu VND | Đối ứng cần tìm |
|---|---|---|---:|---|
| CU_A | 122000 Intercompany AR | CU_B | +40 | CU_B / 212000 / CU_A: −40 |
| CU_B | 212000 Intercompany AP | CU_A | −40 | CU_A / 122000 / CU_B: +40 |
| CU_B | 122000 Intercompany AR | CU_A | +10 | CU_A / 212000 / CU_B: −10 |
| CU_A | 212000 Intercompany AP | CU_B | −10 | CU_B / 122000 / CU_A: +10 |

Hai cặp đối ứng có số tuyệt đối tương ứng **40** và **10 triệu VND**, chênh lệch đối chiếu bằng **0** trong ví dụ. Trước elimination, tổng IC receivables = +50 và IC payables = −50.

Nếu quy tắc loại trừ **các số dư nội bộ** đã được phê duyệt và áp dụng, bút toán hợp nhất về mặt số học có thể là:

~~~text
Nợ FS 212000 – Intercompany AP   +50 triệu VND
    Có FS 122000 – Intercompany AR  -50 triệu VND
~~~

Sau điều chỉnh:

- Intercompany AR: **+50 − 50 = 0**.
- Intercompany AP: **−50 + 50 = 0**.
- Tổng **external AR vẫn +160**; **external AP vẫn −160**.
- Các FS item còn lại giữ nguyên trong ví dụ; **tổng trial balance sau điều chỉnh vẫn bằng 0**.

Giải thích báo cáo theo quy ước dấu của ví dụ: tài sản trước loại trừ **1.270**, sau loại trừ **1.220** triệu VND; nợ phải trả có độ lớn trước loại trừ **210**, sau loại trừ **160** triệu VND. **Tài sản thuần = 1.060 triệu VND**, không đổi. Doanh thu bên ngoài **370**, giá vốn và chi phí **260**, lợi nhuận ví dụ **110 triệu VND**. Cộng hai công ty là đủ **trong phạm vi ví dụ** vì không có giao dịch nội bộ cần loại trừ doanh thu/lãi hoặc những adjustment khác.

**Quan trọng:** bút toán trên là **minh họa logic của consolidation**, không phải hướng dẫn tự hạch toán bằng FI G/L của từng công ty. Trong Group Reporting, các adjustment có posting level, data source và chiều riêng; việc ghi, tính và tái chạy phải theo quy trình consolidation được cấu hình.

### 6.4. Kiểm lỗi mapping mà vẫn “cân” tổng

Giả sử nhân viên vô tình map **G/L 331100 – phải trả liên công ty** vào **FS item 211000 – External AP** thay vì 212000:

- Tổng trial balance theo CU_A và CU_B vẫn **0**.
- FS 212000 biến thành **0**, còn FS 211000 có tổng **−210** thay vì **−160**.
- FS 122000 vẫn **+50**; partner trên payable bị mất khỏi nhóm đối chiếu.
- Nếu validation chỉ kiểm tài khoản cân đối, lỗi có thể lọt qua. **Validation theo FS item và IC partner pair** sẽ phát hiện khoản phải thu không có đối ứng đúng.

Hướng xử lý là sửa **mapping nguồn đã được phê duyệt**, kiểm tra dữ liệu cần release lại hoặc chỉnh số liệu được thu thập theo quy trình, rồi tái đối chiếu. Không tạo bút toán elimination cưỡng bức **+50** để che việc phân loại FS sai.

## 7. Những vấn đề mapping thường gặp khi báo cáo có nhiều chiều

### 7.1. Một G/L dùng chung cho nhiều bản chất

Ví dụ G/L 131900 chứa **20 triệu phải thu bên ngoài** và **30 triệu phải thu từ công ty cùng nhóm**. Nếu map toàn bộ vào External AR, số IC biến mất; nếu map toàn bộ vào IC AR, số phải thu bên ngoài bị phân loại sai.

Phương án nghiệp vụ có thể là:

- Phân tách account ở FI cho các giao dịch tương lai.
- Sử dụng **thuộc tính giao dịch/counterparty** để xác định FS item nếu cơ chế mapping được cấu hình hỗ trợ.
- Dùng bước phân loại lại hoặc adjustment được duyệt, có chi tiết nguồn và khả năng tái lập.

Điều kiện để chọn cách xử lý: tài liệu thiết kế, hệ thống nguồn có đủ trường, kế hoạch thay đổi chart of accounts và yêu cầu kiểm toán. **Không mặc định tài khoản tổng hợp là đủ để xác định IC hay external.**

### 7.2. Nhiều G/L vào một FS item

C100 có G/L **111001 – tiền tại quỹ**, **111002 – ngân hàng thanh toán**, C200 có G/L **110100 – cash account**. Nếu cùng bản chất báo cáo theo chính sách tập đoàn, chúng có thể cùng map vào **FS 111000 Cash**.

Phải vẫn giữ được drill-down về account nguồn, company, ledger và chứng từ. Nếu một G/L được map hai lần vào cùng target do trùng rule, số Cash có thể bị tăng gấp đôi; kiểm **quy tắc ưu tiên, phạm vi và uniqueness**.

### 7.3. Cần movement/subitem cho tài sản và vốn

Giả sử FS 151000 PPE cuối kỳ = **280 triệu**. Để lập báo cáo biến động tài sản, chỉ biết số cuối kỳ là chưa đủ. Bảng movement có thể cần:

| Movement minh họa | Số triệu VND |
|---|---:|
| Số đầu kỳ | 250 |
| Mua/sửa chữa vốn hóa | +60 |
| Thanh lý/giảm tài sản | −20 |
| Khấu hao và biến động khác trong phạm vi ví dụ | −10 |
| **Số cuối kỳ** | **280** |

Tổng kiểm: **250 + 60 − 20 − 10 = 280**. Các movement này phải có nguồn và quy tắc đúng: asset accounting, movement type, subitem hoặc manual data collection nếu hệ thống yêu cầu. **Không tự phân rã 280 theo tỷ lệ ước đoán** để vượt kiểm tra breakdown category.

### 7.4. Profit center/segment bị rỗng

Một FS item Revenue có số tổng đúng nhưng thiếu **profit center** trên các dòng nhập tay sẽ làm báo cáo phân tích theo đơn vị lợi nhuận không đầy đủ. Kiểm:

1. Source FI line có profit center/segment không?
2. Dữ liệu được dẫn xuất từ material, sales order, cost center hoặc substitution rule nào?
3. Rule release/group reporting có giữ hoặc chuyển đổi đúng trường không?
4. FS item báo cáo có cần phân tích theo chiều này ở nguồn hay chỉ ở báo cáo phân bổ sau?

Nếu nguồn không có chiều hợp lệ, đánh dấu exception và áp dụng quy tắc phân bổ **được phê duyệt**; không tự dùng profit center mặc định để làm báo cáo hết ô trống.

## 8. Tiền tệ, kỳ, phiên bản và nguồn bút toán hợp nhất

### 8.1. Không so hai loại tiền như một số tổng

Khi CU_A lập sổ bằng VND và CU_B lập sổ bằng EUR, phải xác định:

- **Local currency** của từng consolidation unit và số liệu nguồn.
- **Group currency** của version/group và quy tắc currency translation.
- Loại tỷ giá, tỷ giá, ngày/kỳ, quy tắc với **balance sheet vs P&L**, quy tắc vốn lịch sử nếu áp dụng.
- **Currency translation differences** và nơi ghi nhận theo cấu hình.
- Các nguồn adjustment trước/sau quy đổi, currency của bút toán và cách hiển thị báo cáo.

Một tỷ số **1 EUR = 27.000 VND** chỉ là dữ liệu minh họa, không đủ để tự tính mọi FS item bằng phép nhân duy nhất: một số hạng mục có thể dùng phương pháp tỷ giá khác theo thiết kế consolidation. Đối chiếu nguồn với source LC trước; sau đó kiểm GC và các khoản translation adjustment riêng.

### 8.2. Kỳ dữ liệu nguồn và kỳ hợp nhất

Khi dữ liệu FI được release cho **tháng 11/2026**, cần ghi:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| FI posting date/fiscal period | Các journal entry thuộc đúng kỳ và ledger được release chưa? |
| Consolidation version/period | Có đưa số vào version và kỳ đã chốt không? |
| Source data status | Còn parked/held, reversal hoặc posting muộn chưa được release không? |
| B/S carryforward và P&L | Có tính đúng opening/closing hoặc year-to-date/periodic theo mô hình dữ liệu không? |
| Posting level/audit trail | Dòng dữ liệu nguồn, điều chỉnh local và bút toán group có bị cộng trùng khi so không? |
| Re-run/overwrite logic | Release lại có thay thế/cộng dữ liệu hay xử lý delta? Cần xác minh trước khi chạy. |

**Không so số FI ở “tháng 11” với một Group Reporting report có bao gồm elimination, currency translation và journal adjustment mà kết luận lệch do mapping.** Trước tiên so tại **cùng mức xử lý nguồn**; các chênh lệch sau điều chỉnh phải được giải thích riêng theo posting level và data source.

### 8.3. Phân biệt số liệu nguồn với số liệu hợp nhất

Một đối chiếu nên có ít nhất ba số:

~~~text
1. Local / source balance theo FI hoặc data collection
2. Released / reported data ở Group Reporting trước consolidation adjustments
3. Consolidated balance sau translation, eliminations và adjustments
~~~

Giữa **1 → 2**, kiểm mapping và phạm vi lấy dữ liệu. Giữa **2 → 3**, kiểm quy tắc hợp nhất, currency translation, eliminations, các bút toán điều chỉnh và tình trạng tasks. **Đừng dùng kết quả sau elimination làm đối tượng kiểm trực tiếp cho mapping G/L ban đầu.**

## 9. Quy trình kiểm chứng trong SAP Group Reporting

### Bước 1 — Khóa phạm vi

Ghi **company code, consolidation unit, consolidation group, consolidation version, fiscal year/period, ledger, currency type, source system và ngày cut-off**. Xác nhận chart of accounts của từng đơn vị, trạng thái scope hợp nhất và dữ liệu cần báo cáo.

### Bước 2 — Kiểm master FS item và mapping

Xem FS item được thiết kế cho B/S/P&L, hierarchy phù hợp, breakdown category, yêu cầu partner/subitem. Kiểm rule **G/L → FS item** theo chart/company/hiệu lực, mapping consolidation unit từ company code và các điều kiện suy diễn khác. Tên ứng dụng tham khảo của SAP có thể là nhóm **Manage Financial Statement Items**, **Map FS Items with G/L Accounts** hoặc chức năng tương đương theo release; cần tìm đúng ứng dụng có trong hệ thống.

### Bước 3 — Chuẩn bị dữ liệu nguồn

Trích xuất trial balance hoặc dữ liệu journal phù hợp **cùng ledger, company code, year/period và currency**. Kiểm các G/L không có FS item, tài khoản dormant có phát sinh, G/L dùng sai bản chất, dữ liệu reversal, late posting và account assignment. Giữ số chứng từ/line reference khi cần drill-down.

### Bước 4 — Release hoặc thu thập dữ liệu

Tùy mô hình, dùng data monitor task để release Universal Journal, tải dữ liệu từ bên ngoài hoặc thu thập bổ sung. Ghi log task, version, period, source, status và thông báo lỗi. Xác nhận cách hệ thống xử lý **re-run**, để không nhân đôi dữ liệu khi release lại.

### Bước 5 — Đối chiếu tại cấp FS item

Tính tổng theo **CU × FS item × period × currency × source/posting level** trước adjustment. Đối chiếu tổng với nguồn FI rồi drill xuống G/L và journal item khi lệch. Kiểm quy tắc dấu, B/S/P&L, mapping theo company code, account group và hiệu lực.

### Bước 6 — Kiểm breakdown và partner

Với FS item có yêu cầu, kiểm partner unit, subitem/movement, profit center/segment hoặc custom field. Đối với IC balances, so từng cặp **CU_A → CU_B** và **CU_B → CU_A**, không chỉ kiểm tổng group; phân tích khác tiền, chưa đối soát, thiếu partner hoặc khác kỳ.

### Bước 7 — Chạy và so kết quả hợp nhất

Theo thứ tự tác vụ được thiết kế trong data/consolidation monitors, kiểm currency translation, các validation và consolidation adjustments. Phân tích chênh lệch ở từng tầng; xác nhận các khoản elimination không được ghi vào nguồn FI ngoài mục đích. Lưu các nguồn tạo FS item sau điều chỉnh.

### Bước 8 — Phê duyệt, khóa và hậu kiểm

Lưu **mapping version, bản trích số, test case, điều chỉnh, exception log, owner và chữ ký phê duyệt**. Khi sửa mapping đã ảnh hưởng kỳ đóng, đánh giá phạm vi kỳ phải release lại, restatement hoặc điều chỉnh theo chính sách. Không trực tiếp thay dữ liệu Group Reporting đã chốt bằng thao tác ngoài quy trình.

## 10. Lỗi phổ biến và cách truy nguyên

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| FS item bị thiếu lượng so với FI | G/L chưa map hoặc rule không có hiệu lực | G/L list, mapping theo COA/company, message khi release |
| Trial balance cân nhưng Revenue sai | G/L chi phí/doanh thu map nhầm FS item hoặc dấu hiển thị sai | Xem FS item type, hierarchy, từng G/L source |
| Tổng tài sản đúng nhưng AR/IC AR lệch | Gộp external và internal, thiếu partner data | FS 121000/122000, G/L 131000/131100, line-level partner |
| IC AR có +50 nhưng IC AP = 0 | AP nội bộ map sai thành external hoặc chưa release | G/L 331100, FS 211000/212000, dữ liệu CU và kỳ |
| Cùng FS item nhưng bị nhân đôi | Hai rule cùng match hoặc release/collect trùng | Rule priority, source ID, re-run logs, data source/posting level |
| Báo cáo theo profit center có nhiều ô trống | Nguồn thiếu field, dẫn xuất không chạy, cấu hình không giữ chiều | Journal lines, mapping, breakdown rule, custom characteristic |
| PPE closing đúng nhưng movement schedule sai | Thiếu subitem hoặc mapping movement sai | Asset movement, subitem category, rollforward reconciliation |
| Local sum khớp, group sum khác | Currency translation hoặc chọn sai currency type | Exchange rate, translation method, CTA/adjustment, version |
| Lệch số ở một kỳ | Posting period, version, special period hoặc late posting | Fiscal year/period, cut-off, data monitor task |
| Sau elimination báo cáo thiếu giá trị | Đang so source với consolidated balance | Posting level, eliminations, group journal adjustments |
| Không có số ở một đơn vị | Consolidation unit chưa vào scope hoặc mapping company sai | Group structure, CU–company relation, effective period |
| Validation báo thiếu partner | FS item yêu cầu breakdown nhưng source không điền | Trading partner, mapping sang CU, fallback và exception |

### Phân biệt lỗi mapping và lỗi loại trừ

Trong ví dụ mục 6:

- Nếu **G/L 331100 → FS 211000**: đây là lỗi **mapping FS**, cần sửa cách phân loại đầu vào rồi đối soát lại. Không nên “chữa” bằng elimination.
- Nếu **G/L 331100 → FS 212000** đúng nhưng partner của CU_B rỗng: đây là lỗi **breakdown/partner derivation**.
- Nếu cả FS và partner đúng, số A/R +40 và A/P −40 khớp nhưng sau consolidation vẫn còn số IC: kiểm **tác vụ và rule elimination**, posting level, rule scope và status.
- Nếu các nguồn C100/C200 có đồng tiền khác và +40/−40 được tính ở các đồng tiền khác nhau: trước hết làm rõ **transaction currency và group currency**, không cộng hai con số như cùng đơn vị.

## 11. Kiểm thử tối thiểu trước nghiệm thu

| Test ID | Dữ kiện/kiểm tra | Kết quả mong đợi |
|---|---|---|
| MAP-01 | Một G/L cash hợp lệ | Đúng FS Cash, đúng CU/period/currency |
| MAP-02 | Hai G/L cash khác nhau cùng bản chất | Cộng về một FS item và không nhân đôi |
| MAP-03 | G/L chưa được map | Bị phát hiện ở log/validation; không âm thầm mất số |
| MAP-04 | Hai company dùng cùng mã G/L nhưng nghĩa khác | Rule theo COA/company phân loại đúng |
| MAP-05 | G/L external AR và IC AR | Vào hai FS item khác nhau |
| DIM-01 | Dòng IC có partner unit hợp lệ | Giữ partner trong dữ liệu released, đối ứng match |
| DIM-02 | Dòng IC thiếu partner | Có ngoại lệ/validation theo breakdown requirement |
| DIM-03 | PPE có movement | Tổng subitem/movement khớp closing balance |
| DIM-04 | Revenue theo profit center/segment | Cùng tổng nhưng breakdown có đủ dữ liệu |
| FIN-01 | Một đơn vị dùng tiền khác group currency | LC/GC có tỷ giá, currency type và translation giải thích được |
| FIN-02 | Chạy lại release cùng phạm vi | Không nhân đôi dữ liệu; kiểm đúng cơ chế re-run |
| FIN-03 | Trước và sau elimination | Chênh lệch do adjustment có posting level/rule rõ |
| FIN-04 | Chọn sai kỳ hoặc version | Phát hiện hoặc loại khỏi phạm vi đối soát |
| FIN-05 | Reversal và posting muộn | Không tính trùng và có thể tái dựng số nguồn đúng cut-off |

Mỗi test cần ghi **source account/company/document reference, mapping version, FS item, kỳ, loại tiền, expected vs actual, breakdown, log và người duyệt**. Nếu con số khớp nhưng chưa kiểm được partner hoặc nguồn giá trị, không đánh dấu PASS toàn bộ.

## 12. Bài tập tự kiểm tra

Giữ nguyên **bộ dữ liệu giả định tại mục 6**, đơn vị triệu VND và dấu Nợ (+), Có (−). Chuyên viên nhận bản Group Reporting có các thay đổi sau:

1. **G/L 331100** của cả CU_A và CU_B được map vào **FS 211000 External AP**, các tài khoản còn lại giữ nguyên.
2. Dòng **G/L 131100 của CU_A**, số **+40**, có FS 122000 đúng nhưng **partner unit trống**. Dòng +10 của CU_B còn partner CU_A.
3. Dữ liệu nguồn và số dư từng company vẫn giữ như bảng 6.1; không có bút toán mới, không có chuyển đổi tiền tệ.

**Yêu cầu:**

1. Tính tổng **FS 211000, FS 212000 và FS 122000** trước khi sửa mapping.
2. Giải thích vì sao trial balance của CU_A và CU_B vẫn cân dù báo cáo group sai.
3. Với cặp IC **CU_A AR +40 ↔ CU_B AP −40**, cần sửa những trường/rule nào để hệ thống có thể đối chiếu đúng?
4. Sau khi sửa mapping và partner như thiết kế mục 6, tính tổng **IC AR/IC AP** trước và sau bút toán elimination minh họa.
5. Nêu ít nhất năm điều kiện bổ sung phải đối chiếu trước khi kết luận dữ liệu sẵn sàng lập báo cáo hợp nhất.

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Khi G/L 331100 bị map sai: **FS 211000 External AP = −100 − 60 − 10 − 40 = −210**, **FS 212000 Intercompany AP = 0**, **FS 122000 Intercompany AR = +40 + 10 = +50** triệu VND.
2. Mapping chỉ làm **đổi phân loại chỉ tiêu**, không làm đổi số Nợ/Có nguồn. CU_A và CU_B vẫn có tổng bằng **0**; đó là lý do cần thêm validation theo FS item và partner, ngoài kiểm tra cân đối.
3. Sửa mapping **331100 → FS 212000** đúng phạm vi COA/company/hiệu lực; đưa **partner CU_B** cho dòng CU_A / 122000 / +40, xác minh CU_B / 212000 / −40 có partner CU_A; đảm bảo master breakdown category yêu cầu partner và quy tắc derivation có bằng chứng.
4. Sau sửa, tổng trước elimination là **IC AR +50**, **IC AP −50**. Adjustment minh họa **credit IC AR −50**, **debit IC AP +50** sẽ đưa **cả hai về 0**, không thay đổi external AP −160.
5. Cần kiểm ít nhất: consolidation unit/group scope, consolidation version, fiscal period, ledger, source currency/group currency, source-to-FS mapping coverage, partner unit, subitem/movement nếu có, profit center/segment nếu yêu cầu, status release, posting level, reversal/adjustment và đối chiếu chứng từ.

</details>

## 13. Checklist nghiệm thu bản đồ G/L – FS item

| Kiểm soát | Điều kiện PASS | Bằng chứng |
|---|---|---|
| Scope pháp nhân | Company code ↔ consolidation unit và membership theo kỳ đúng | Organization/Group structure và danh sách CU |
| G/L coverage | Mọi tài khoản có phát sinh cần báo cáo có rule hợp lệ | Exception report unmapped G/L |
| FS item master | Loại chỉ tiêu, hierarchy, breakdown category phù hợp | Thiết kế FS item và snapshot master data |
| Mapping đơn trị | Không có rule chồng lắp làm nhân đôi/truy cập sai target | Mapping list theo COA/company/validity |
| B/S và P&L | Số và dấu được phân loại đúng, chi phí/doanh thu đúng chiều | Trial balance và bảng đối chiếu FS |
| Consolidation unit | Mỗi dòng được gán đúng CU | Source company, CU mapping |
| Intercompany | FS item IC có partner phù hợp, so được hai phía | Partner reconciliation, document references |
| Breakdown | Subitem/movement, profit center/segment đủ theo yêu cầu | Breakdown report/validation |
| Currency | Source LC và GC được giải thích cùng tỷ giá/rule | Currency translation logs |
| Period/version | Cùng kỳ và version, không thiếu posting muộn | FI extract và data monitor |
| Posting level | Phân biệt nguồn, manual adjustments, eliminations | Consolidation journal/data source |
| Reconciliation | Tổng nguồn = released data tại cùng cấp xử lý; group result giải thích được | Bảng bridge FI → FS → Consolidated |
| Drill-down | Có thể truy từ số FS về G/L và nguồn chứng từ hợp lệ | Reference ID, journal line, báo cáo |
| Approval | Rule có owner, version, kiểm thử và phê duyệt | Decision log, test evidence, transport record |

## 14. Kết luận và tài liệu tham khảo

Ánh xạ G/L vào FS item là **bước chuẩn hóa ý nghĩa kế toán giữa các công ty**, còn dữ liệu **consolidation unit, partner unit, subitem, profit center, segment, currency, period và posting level** quyết định hệ thống có đủ chi tiết để đối chiếu và lập báo cáo tập đoàn hay không. Quy tắc tốt phải tái lập được từ **G/L nguồn → FS item → breakdown → số released → adjustment → báo cáo**, có thể giải thích khi tổng bằng mà phân loại sai.

Tra cứu **SAP Help Portal** tại https://help.sap.com theo phiên bản SAP S/4HANA đang sử dụng, đặc biệt các chủ đề: *SAP S/4HANA for Group Reporting*, *Financial Statement Items*, *FS Item Mapping with G/L Accounts*, *Breakdown Categories and Subitems*, *Consolidation Units and Groups*, *Data Monitor*, *Release of Universal Journals*, *Currency Translation*, *Intercompany Reconciliation and Matching*, *Consolidation Monitor*, *Group Journal Entries* và *Reporting Hierarchies*. Các mã FS item, tên task/app, trình tự release và đặc tính phân tích phải được xác minh với **consolidation version, chart of accounts, master data và cấu hình thực tế của từng hệ thống**.
