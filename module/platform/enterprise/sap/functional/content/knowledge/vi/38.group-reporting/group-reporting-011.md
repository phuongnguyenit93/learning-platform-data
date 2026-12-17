# Thực hành truy một chỉ tiêu hợp nhất từ báo cáo cuối về số liệu thành viên và bút toán loại trừ

## 1. Mục tiêu và tình huống

Một báo cáo **SAP S/4HANA for Group Reporting** hiển thị chỉ tiêu *Phải thu khách hàng* của tập đoàn là **600 triệu VND**, trong khi phòng kế toán cộng báo cáo của các đơn vị thành viên lại được **900 triệu VND**. Chênh lệch **300 triệu VND** có thể là khoản phải thu/phải trả nội bộ đã được **loại trừ khi hợp nhất**. Để chứng minh con số 600 triệu đúng, chuyên viên SAP Functional phải truy theo một chuỗi có bằng chứng:

**Báo cáo tập đoàn → FS item / kỳ / version / consolidation group → số liệu từng consolidation unit → các posting levels → group journal entry loại trừ → khoản nội bộ nguồn ở các đơn vị thành viên.**

Bài thuộc chương **Báo cáo tập đoàn** của mô-đun **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ. Trọng tâm là **Group Reporting**, nhưng cần liên kết **FI-AR/FI-AP**, journal entry và giao dịch nguồn để xác minh khoản nội bộ thực sự tồn tại.

Sau bài học, người học có thể:

1. Cố định đúng **consolidation version, group, fiscal year/period, group currency, reporting view, hierarchy và FS item** của một ô báo cáo.
2. Phân rã chỉ tiêu từ báo cáo hợp nhất thành số liệu của các **consolidation units**, các bút toán chỉnh sửa/chuẩn hóa và **interunit eliminations**.
3. Sử dụng **Group Data Analysis**, **Display Group Journal Entries – With Reporting Logic**, **Data Monitor**, **Consolidation Monitor** và tài liệu nguồn theo đúng đối tượng.
4. Phân biệt số liệu **ACDOCA** của FI với số liệu **ACDOCU** của Group Reporting; hiểu phạm vi drill-through thực tế.
5. Tính lại một reconciliation bridge, kiểm tra **posting level 20** và dấu Nợ/Có để xác định khoản loại trừ đúng, thiếu, trùng hay sai đối tượng.

**Giới hạn:** hướng dẫn áp dụng cho SAP S/4HANA Group Reporting có Fiori apps tương ứng (on-premise/private edition/cloud tùy release). Tên app, khả năng drill, số posting level và new reporting logic có thể khác theo phiên bản, cấu hình và phân quyền. Mã group, unit, FS item, tài khoản, tài liệu và số tiền trong bài là **giả định đào tạo**; không phải số liệu công ty thực.

## 2. Kiến trúc dữ liệu và các điểm truy ngược

### 2.1. Báo cáo cuối không phải chỉ là tổng G/L

Báo cáo hợp nhất được dựng từ **financial statement items (FS items)** trong consolidation chart of accounts, dữ liệu báo cáo của đơn vị, các khoản điều chỉnh và loại trừ theo phạm vi nhóm.

```mermaid
flowchart TD
    REPORT["Báo cáo cuối: Group FS / Review Booklet"]
    NODE["FS item hoặc Reporting Item của chỉ tiêu"]
    GDA["Group Data Analysis: Group + Unit + Posting Level"]
    J["Display Group Journal Entries: nhóm tài liệu và line items"]
    FI["Universal Journal ACDOCA / FI accounting doc"]
    CU["Reported data / Group Journal ACDOCU"]
    E["Elimination journal level 20; partner unit"]
    DM["Data Monitor: release/collection/validation/CT"]
    CM["Consolidation Monitor: elimination/COI"]
    SRC["AR/AP invoice, payment, journal entry; partner mapping"]
    REPORT --> NODE --> GDA --> J
    J --> FI
    J --> CU
    J --> E
    FI --> SRC
    CU --> DM
    E --> CM
    E --> SRC
```

**Hai kho dữ liệu cần phân biệt:**

- **ACDOCA (Universal Journal, FI/CO):** bút toán đơn vị từ hệ thống kế toán tích hợp, ví dụ customer invoice hoặc supplier invoice. Khi Group Reporting đọc dữ liệu **real-time accounting** với **posting level trống** và document type phù hợp (ví dụ **0F**), một số tình huống hỗ trợ drill-through tới chứng từ FI gốc. Điều kiện và quyền xem tùy phiên bản.
- **ACDOCU (consolidation journal):** số liệu tập đoàn như báo cáo nhập từ bên ngoài, correction, standardization, bút toán loại trừ và consolidation entries. **Display Group Journal Entries** giúp xem tài liệu/line items nhưng không có nghĩa mọi line ACDOCU đều có một chứng từ FI gốc để nhảy tới.

**Đặc biệt:** ứng dụng có tab **Group Journal Entries** và **Merged Journal Entries** tùy release và feature/setting; tab merged không phải lúc nào cũng sẵn. Nếu số liệu được upload/import vào ACDOCU, phải truy **file import, nguồn dữ liệu bên ngoài, batch/job** chứ không tự suy ra số FI document.

### 2.2. Từ G/L account tới FS item

| Tầng | Định danh ví dụ | Trách nhiệm |
|---|---|---|
| Chứng từ FI | Invoice/Journal Entry tại company code `C100` | Ghi số liệu kế toán của pháp nhân. |
| Tài khoản G/L | `131100` – Trade Receivables (giả định) | Ghi phải thu trên sổ cái pháp nhân. |
| Consolidation unit | `U_A`, ánh xạ từ company code `C100` | Nguồn số liệu báo cáo của thành viên A. |
| FS item | `121100` – Trade Receivables (giả định) | Chỉ tiêu tài khoản hợp nhất sau mapping. |
| Consolidation group | `G100` | Xác định tập units và logic tập đoàn. |
| Posting level | `#`/blank, `00`, `10`, `20`… | Phân loại reported/adjusted/elimination/consolidation values. |
| Reporting item/hierarchy | Node `N_AR` (giả định) | Cộng một hoặc nhiều FS items trên báo cáo cuối. |

**Không lấy một G/L account làm đồng nghĩa với FS item.** Nhiều G/L accounts có thể map vào một FS item, hoặc một account được tách bởi các đặc tính khác theo mapping/assignment. Nếu ô báo cáo là **reporting item** do reporting rules tính từ nhiều FS items, phải đọc **công thức/tập FS items của reporting item trước** rồi mới drill; không thể kết luận từ một account duy nhất.

## 3. Chốt phạm vi báo cáo trước khi drill

Để truy ngược thành công, ghi đầy đủ các thông số của **chính ô chỉ tiêu**:

| Chiều | Giá trị bài tập | Kiểm tra |
|---|---|---|
| Consolidation version | `ACT` | Đúng version actual, không chọn plan. |
| Fiscal year / period | `2026 / 011` | Tại kỳ 11/2026, theo fiscal calendar nhóm. |
| Consolidation group | `G100` | Đúng nhóm báo cáo và ngày hiệu lực group structure. |
| Consolidation units | `U_A`, `U_B` | Cả hai thuộc `G100` trong kỳ chọn. |
| Group currency (GC) | VND | Cả hai đơn vị dùng VND trong ca, **không có chênh lệch tỷ giá**. |
| Measure | **GC Amount** | Không cộng nhầm transaction currency, local currency với group currency. |
| Reporting basis | Group consolidation view | Không cộng lẫn hierarchy nodes và leaves. |
| FS item | `121100` – Phải thu khách hàng | Báo cáo đang chọn đúng item/node. |
| Period mode | **Số dư cuối kỳ** | Với tài sản/nợ phải trả, không cộng số dư của 11 tháng như doanh thu trong kỳ. |
| Consolidation method | **Full consolidation**, A sở hữu B 100% (giả định) | Không cần phân bổ tỷ lệ quyền sở hữu cho khoản phải thu đối tác nội bộ trong ca này. |

**Khuyến cáo trong môi trường thực:** Group Reporting có **group view, hierarchy view và combined view**; khi report dùng **new reporting logic**, một phần giá trị loại trừ có thể hiển thị dưới **virtual elimination members** với hậu tố `_ELIM`. Chọn Group/Hierarchy phù hợp khi drill và tránh cộng **parent node + leaf node** vì sẽ đếm trùng.

Một báo cáo **YTD** có thể khác báo cáo **periodic**, nhất là **P&L**; khi đối chiếu tài khoản balance sheet, cần xác định **closing balance** hoặc net change rõ ràng. Đồng thời xác nhận **consolidation chart of accounts**, FS item hierarchy version, hierarchy key date và view/filter có đang hiệu lực không.

## 4. Các loại posting level khi phân rã chỉ tiêu

Posting level là cách nhóm các thành phần của con số hợp nhất; **không phải thứ tự lớp luôn phải cộng bằng tay**, vì hệ thống có thể áp dụng reporting logic, hierarchy và group changes. Trong bài tập, ta cố định các tập dữ liệu độc lập để cộng trực tiếp.

| Posting level (thông dụng) | Nguồn và ý nghĩa | Mục đích trong truy vết |
|---|---|---|
| **Blank / #** | Real-time accounting data từ Universal Journal, tùy phiên bản; document type `0F` thường liên quan. | Drill sang FI document nếu tính năng hỗ trợ. |
| **00** | Reported financial data nhập qua data collection/upload hoặc các cách thu thập khác. | Truy bản báo cáo của unit, file/job/APIs. |
| **01 / 0C** | Corrections to reported/accounting data theo thiết kế release. | Xem điều chỉnh so với dữ liệu gốc. |
| **10** | Standardizing entries: điều chỉnh chuẩn mực/kế toán tập đoàn. | Tìm phần khác biệt giữa reported và standardized. |
| **0T** | Rounding trong currency translation (khi có). | Kiểm tra khoản chênh do chuyển đổi/làm tròn. |
| **20** | **Two-sided interunit eliminations**, thường xử lý cặp consolidation unit và partner unit. | Xác minh tài khoản phải thu/phải trả nội bộ được triệt tiêu. |
| **30** | Consolidation-group-dependent entries, thường liên quan **consolidation of investments**. | Kiểm tra điều chỉnh ở cấp tập đoàn, nếu thuộc chỉ tiêu. |
| **02 / 12 / 22** | Adjustment gắn với **consolidation group changes** trong một số reporting logic. | Tránh bỏ qua thay đổi phạm vi hợp nhất/đơn vị trong năm. |

**Quy tắc thực hành:** khi truy một FS item, **luôn liệt kê các posting levels thật đang góp vào số đó**. Không giả định cứ là “loại trừ nội bộ” thì tất cả nằm ở level 20: một số điều chỉnh có thể được ghi ở level khác theo nội dung và loại tài liệu, chẳng hạn consolidation of investments phụ thuộc group thường ở level 30.

Đối với **posting level 20**, hãy xem **Consolidation Unit**, **Partner Unit**, **Consolidation Group/Elimination Dimension**, **Document Type**, **FS item**, **Subitem Category/Subitem** và **GC Amount**. Một bút toán loại trừ cân cả **bên phải thu và bên phải trả**; không chỉ xem dòng FS item phải thu mà bỏ qua dòng đối ứng.

## 5. Dữ kiện tình huống thực hành

### 5.1. Pháp nhân và nguồn số liệu

Tập đoàn `G100` có hai consolidation units hoạt động trọn kỳ 11/2026:

- **`U_A`:** công ty A tại company code `C100`. Dữ liệu FI được tích hợp vào Group Reporting. Tổng **phải thu khách hàng** theo FS item `121100` tại ngày 30/11/2026 là **500 triệu VND**, gồm **200 triệu** từ khách hàng ngoài tập đoàn và **300 triệu** từ công ty B (partner `U_B`).
- **`U_B`:** công ty B, company code `C200` hoặc nguồn báo cáo ngoài. Dữ liệu đã được thu thập vào group reporting. Phải thu khách hàng ngoài tập đoàn **400 triệu VND**. Đồng thời B ghi **phải trả nội bộ A 300 triệu VND** theo FS item giả định `211100`, partner `U_A`.
- Cả hai dùng VND và cùng kỳ, không có chênh lệch quy đổi, rounding, điều chỉnh chuẩn hóa, thay đổi phạm vi, minority interest, sai giá hoặc giao dịch nội bộ khác.
- **Bút toán loại trừ có sẵn:** loại khoản phải thu A với khoản phải trả B **300 triệu VND**. Bút toán này thuộc **posting level 20** và đã được post đúng vào Group Reporting.

**Giả định ký hiệu:** số FS item `121100`, `211100`, G/L `131100`, tài liệu và mã đối tác đều là dữ liệu huấn luyện. Chọn mã thực tế theo chart/hierarchy của tenant.

### 5.2. Bảng số liệu đầu vào

| Đơn vị / nguồn | FS item | Partner | GC Amount theo quy ước Debit dương / Credit âm (triệu VND) |
|---|---|---|---:|
| `U_A` – phải thu khách ngoài tập đoàn | `121100` | Trống hoặc external | **+200** |
| `U_A` – phải thu nội bộ B | `121100` | `U_B` | **+300** |
| **Tổng reported A** | **`121100`** | | **+500** |
| `U_B` – phải thu khách ngoài tập đoàn | `121100` | External | **+400** |
| `U_B` – phải trả nội bộ A | `211100` | `U_A` | **−300** |
| Loại trừ phải thu nội bộ A | `121100` | `U_B` | **−300** |
| Loại trừ phải trả nội bộ B | `211100` | `U_A` | **+300** |

**Quy ước dấu trong bảng này:** debit là dương, credit là âm. Báo cáo Group Reporting thực tế có thể hiển thị dấu theo **sign convention**, cấu hình financial statement item và measure. Khi đọc GC Amount trên Fiori, phải **đối chiếu quy ước dấu của báo cáo** trước khi dùng số âm/dương để phân tích. Dòng B payable −300 và elimination +300 là dòng đối ứng của cặp loại trừ.

### 5.3. Bút toán loại trừ có thể kiểm chứng

Bản chất loại trừ ở Group Reporting:

| Posting level | FS item | Debit (triệu VND) | Credit (triệu VND) | Ghi chú |
|---|---|---:|---:|---|
| **20** | `211100` – Intercompany AP | **300** | | Loại nghĩa vụ phải trả nội bộ B với A. |
| **20** | `121100` – Intercompany AR | | **300** | Loại khoản phải thu nội bộ A với B. |
| **Tổng** | | **300** | **300** | Bút toán cân Nợ/Có. |

**Chú ý:** ở hệ thống thật, chứng từ loại trừ được ghi theo cặp unit/partner và có thể được trình bày tại elimination member/virtual hierarchy node theo **new reporting logic**. Bảng minh họa **bản chất bút toán và ảnh hưởng lên FS item**, không khẳng định một line group journal luôn gắn duy nhất với unit B hoặc luôn có cùng document type trên mọi tenant.

### 5.4. Chỉ tiêu báo cáo cuối cần truy

Giả sử báo cáo tập đoàn tại Group View, version `ACT`, kỳ `2026/011`, FS item `121100` hiển thị:

| Thành phần | GC Amount (triệu VND) |
|---|---:|
| Reported/real-time data `U_A` | **+500** |
| Reported data `U_B` | **+400** |
| Standardizing/corrections cho FS item này | **0** |
| Interunit elimination level 20 | **−300** |
| Group-dependent adjustments khác | **0** |
| **Consolidated trade receivables** | **600** |

**Công thức tự đối chiếu:**

```text
Reported AR của tập đoàn = AR_A + AR_B = 500 + 400 = 900
Loại trừ khoản phải thu nội bộ A đối với B = -300
Consolidated AR = 900 - 300 = 600 (triệu VND)

Phân tích sau loại trừ:
  External AR của A = 200
  External AR của B = 400
  Tổng external AR  = 200 + 400 = 600 (triệu VND)

Kiểm tra bút toán loại trừ:
  Dr Intercompany AP = 300
  Cr Intercompany AR = 300
  Debit - Credit     = 0
```

Ở mục tiêu bài tập, **600** là số kiểm chứng; không lấy tổng **900** làm số group report vì bên trong có **300** phải thu nội bộ cần loại trừ. Nếu thấy **1.200**, có thể đã cộng đảo dấu elimination hoặc gộp hai chiều parent/leaf; nếu thấy **300**, có thể chỉ lấy một unit hoặc áp dụng elimination hai lần. Cần kiểm tra số liệu gốc và filter trước khi kết luận.

## 6. Thao tác 1 — từ ô báo cáo cuối tới FS item

### 6.1. Khởi đầu từ Group Financial Statements / Review Booklet

1. Vào báo cáo tập đoàn đang có **Phải thu khách hàng = 600 triệu VND**. Đọc **title, group, version, period, reporting item/FS item, currency, hierarchy, period mode và report filters**.
2. Nếu bắt đầu từ **Group Financial Statements – Review Booklet**, chọn ô số liệu và xem chức năng **Jump to Display Group Journal Entries** hoặc điều hướng liên quan theo release/authorizations.
3. Cẩn thận: một số trường hợp **context filters không truyền hết** khi jump, đặc biệt nếu ô báo cáo dùng **reporting item** hoặc selection phức tạp. Sau khi mở tài liệu, **đối chiếu filter thủ công** với báo cáo gốc.
4. Tìm FS item gốc được hierarchy/reporting rules dùng. Với bài này, node “Phải thu khách hàng” giả định map trực tiếp FS item `121100`; nếu report node có nhiều FS items, mở rộng và đối chiếu **từng FS item** rồi mới tổng hợp.

**Bằng chứng cần lưu:** screenshot/export ô report 600; report ID hoặc layout name; version `ACT`; period `2026/011`; group `G100`; measure GC Amount VND; mapping node → FS item `121100`.

### 6.2. Mở Group Data Analysis

1. Mở **Group Data Analysis** (ví dụ app ID `W0135` trên những release hỗ trợ) và xác nhận **Set Global Parameters** không đang giữ group/version/period khác.
2. Chọn **Version `ACT`**, **Group `G100`**, fiscal year `2026`, period `011`; chọn **Group View**; báo cáo theo group currency `VND`.
3. Filter FS item **`121100`**. Nếu báo cáo gốc là hierarchy node, chọn cùng hierarchy, mở node để xem leaf. Dùng measure **GC Amount** (Group Currency Amount); để tránh lẫn, hiển thị tên currency cùng cột.
4. Thêm các chiều **Consolidation Unit**, **Partner Unit** và **Posting Level** vào rows/columns, nếu app/release cho phép.
5. Bật breakdown theo **Document Type, Subitem Category, Subitem**, hoặc các chiều phân tích cần thiết. Nếu report đang áp dụng group hierarchy và loại trừ ở virtual member `_ELIM`, mở leaf tương ứng.
6. Export số liệu hoặc chụp screenshot; xác minh tổng **+600 triệu** khi filter chỉ bao gồm đúng FS item, đúng kỳ và phạm vi.

**Không cộng lại subtotal đã bao gồm children**. Một số view sử dụng hierarchy members và **consolidation unit eliminated** để thể hiện khoản loại trừ; tổng của group view phải được so với tổng Group View của báo cáo cuối, không cộng song song một subtotal của Group View với subtotal của Hierarchy View.

## 7. Thao tác 2 — tách theo consolidation unit và posting level

Bảng kỳ vọng khi dùng đồng nhất scope của bài:

| Nhóm dữ liệu ở Group Data Analysis | Unit/Elimination view | Posting level | GC Amount (triệu VND) |
|---|---|---|---:|
| Reported AR A | `U_A` | Blank/# hoặc `00` theo nguồn | +500 |
| Reported AR B | `U_B` | `00` (giả định data collection) | +400 |
| Adjustments/standardization | Các unit trong nhóm | `01`/`10`, nếu có | 0 |
| Interunit elimination | Unit pair A–B / virtual elimination member | **20** | **−300** |
| Other consolidation entries | Group-level nếu có | `30` | 0 |
| **Tổng FS item `121100`** | **`G100`** | Các posting levels hợp lệ | **+600** |

Giả định `U_A` có thể được đọc **real-time từ FI**, trong khi `U_B` dùng **Data Collection**. Trong nhiều tenant, dữ liệu từ FI được release sang Group Reporting bằng nhiệm vụ **Release Universal Journals** theo luồng cấu hình, hoặc kế hoạch sử dụng Group Reporting Preparation Ledger. Vì vậy **không cố quy về một posting level duy nhất khi chưa thấy số thực**.

Các phép kiểm chứng bắt buộc:

- **Reported**: số A là 500, số B là 400, tổng 900.
- **Standardization/Adjustment**: trong ca này giả định bằng 0; nếu thực tế có amount khác 0 phải cộng vào bridge và truy tài liệu của nó.
- **Elimination**: AR giảm ròng 300; kiểm tra line item của **posting level 20**, FS item, partner, group/hierarchy; không dùng tổng của cả FS item AR và AP để tính một chỉ tiêu AR.
- **Group journal balance**: đối ứng AP debit 300, AR credit 300. **Tổng bút toán cân zero** không có nghĩa AR metric bị loại trừ 0; riêng AR có amount âm 300.

**Nếu chỉ tìm thấy 500 + 400 mà không có −300**, chưa nên sửa report mapping. Ưu tiên kiểm tra **Consolidation Monitor**, trạng thái elimination task, partner-unit mapping và document posting level.

## 8. Thao tác 3 — từ posting level 20 tới bút toán loại trừ

### 8.1. Drill từ Group Data Analysis

1. Đặt con trỏ vào **GC Amount = −300** của FS item `121100` và posting level **20**, tại leaf unit/elimination member tương ứng.
2. Chọn **Navigate To → Display Group Journal Entries – With Reporting Logic** (ví dụ app ID `F3831` trên release hỗ trợ).
3. Xác nhận các filter đã truyền: version, group, fiscal year/period, FS item, posting level, consolidation unit/partner, hierarchy/group logic.
4. Mở **document number** và kiểm tra line items. Ghi **document type, document number/year, posting period, posting level 20, unit, partner, FS item, subitem, group currency amount và text/reference**.
5. Xem cùng bút toán có line **Nợ `211100` 300** và line **Có `121100` 300** theo quy ước chứng từ, hoặc các lines tương ứng ở các unit/partner mà hệ thống tạo.
6. Kiểm tra có **reversal** hoặc reposting document hay không; nếu có, tính **net** của cặp gốc–đảo, không cộng cả tài liệu đã bị đảo như còn hiệu lực.
7. Đối chiếu **Consolidation Monitor**: task liên quan tới **Interunit Elimination**, status hoàn tất, last run/log và period/selection; kiểm tra có task sửa lại hoặc chạy lặp ảnh hưởng dữ liệu không.

**Giới hạn drill:** SAP Help mô tả việc nhảy từ các measures TC/LC/GC/Quantity vào group journals; với **hierarchy node** tổng hợp, trong một số version hệ thống **không hỗ trợ drill trực tiếp** do hierarchy ID không thể phân giải. Khi đó mở rộng xuống **leaf** như `U_A`, `U_B` hoặc `..._ELIM` và thực hiện drill lại. Màn hình “No data” ở parent node chưa chứng minh khoản loại trừ không tồn tại.

### 8.2. Các trường tối thiểu của một bút toán loại trừ

| Trường | Ví dụ | Cách dùng |
|---|---|---|
| Document type | `2E` (mã giả định) | Kiểm tra thuộc posting level 20 trong cấu hình chứng từ. |
| Group journal | `9000000015` / `2026` (giả định) | Truy đúng document, tránh nhầm FI document. |
| Posting period / version | `011/2026` / `ACT` | Khớp report scope. |
| Consolidation unit / partner | `U_A` ↔ `U_B` | Đúng cặp intercompany. |
| FS item | `121100` và `211100` | Phải thu/phải trả có bút toán đối ứng. |
| Posting level | **20** | Two-sided elimination. |
| Amount in GC | AR **−300**, AP **+300** | Cân hai dòng theo sign convention. |
| Subitem / movement | Theo dữ liệu thật của tenant | Tránh bỏ sót breakdown category. |
| Reference / task / created by | Theo job/elimination rule | Nối với reconciliation/Consolidation Monitor. |

Số document type `2E` chỉ là ký hiệu huấn luyện, **không khẳng định SAP delivered content có document type đó**. Khi làm thực tế, dùng document type và mapping posting level trên tenant, kiểm tra đầu bút toán ở từng unit.

## 9. Thao tác 4 — truy ngược số liệu từng đơn vị

### 9.1. Đơn vị A: từ FI tới số reported +500

Trong ví dụ, A dùng SAP S/4HANA Accounting. Với record real-time thích hợp (chẳng hạn document type **0F**, posting level trống), chức năng **Display Group Journal Entries/Merged Journal Entries** có thể điều hướng tới FI document. Quy trình:

1. Tại `U_A`, lọc FS item `121100`, posted/reported group amount **+500**; mở breakdown partner để thấy **+300 partner `U_B`** và **+200 external**.
2. Lọc dòng có posting level phù hợp với real-time Accounting nếu được hỗ trợ; chọn **Navigate To** hoặc link original journal entry.
3. Trên chứng từ FI gốc, kiểm tra **company code `C100`, G/L `131100`, customer/business partner, transaction currency, local amount, document/reference, posting date, intercompany partner field** và cách map sang FS item.
4. Đối chiếu tổng source documents hoặc G/L lines theo cùng cut-off: **200 + 300 = 500**. Nếu một số item chưa có partner mặc dù là giao dịch nội bộ, xác minh **trading partner**, partner consolidation unit derivation và mapping.
5. Nếu A không đi qua real-time pathway mà được **release/collect** thành data records, cần truy **Data Monitor → Release Universal Journals** và log/job/group entries; có thể **không nhảy được một bước** từ ACDOCU tới FI document, cần tra reference phù hợp.

**Không sử dụng số G/L có cùng con số 500 nhưng khác fiscal period, posting date, FS mapping hoặc ledger** làm bằng chứng. Trong Group Reporting, có thể có adjustment ở cấp unit sau FI; dữ liệu reported cần được phân biệt với standardized.

### 9.2. Đơn vị B: từ reported +400 tới dữ liệu nguồn

Giả sử B báo cáo qua **Data Collection/Upload**, record hiện tại thuộc posting level **00**:

1. Chọn `U_B`, FS item `121100`, period/version và amount **+400**.
2. Mở **Display Group Journal Entries** lấy tài liệu trong ACDOCU (nếu có document record) và các **subitem/breakdown dimensions**.
3. Trong **Data Monitor**, kiểm tra task **Data Collection**, source package, file upload, job log, control status; đối chiếu FS item, GC Amount, LC Amount và các chiều master data.
4. Nếu input từ **Group Reporting Data Collection (GRDC)**, API hoặc external file, tìm **source document ID, file version, import job ID, upload timestamp và evidence**; không mong có FI document trong local ACDOCA của group system cho mỗi dòng.
5. Ghi rõ kết quả: **400 triệu của B** là reported/source value, chưa có loại trừ; phần **300 triệu AP nội bộ** của B là FS item khác, dùng để đối chiếu elimination chứ không cộng trực tiếp vào AR 400.

### 9.3. Dòng cần kiểm tra thêm ở B: phải trả nội bộ −300

Tại FS item `211100`, `U_B`, partner `U_A`:

- Xác minh **reported AP −300 triệu**, cùng document date/posting period phù hợp.
- Lần tới supplier invoice/intercompany settlement hoặc G/L journal theo nguồn B; đối chiếu **document reference, intercompany invoice ID, amount, currency, partner/trading partner và due date**.
- So khoản **AR +300 ở A** với **AP −300 ở B** theo intercompany matching. Nếu hai giá trị không bằng nhau do ngày, FX, phí hoặc cách hạch toán, phải xác định nguyên nhân và giải quyết theo **intercompany reconciliation policy** trước hoặc trong quá trình elimination.

## 10. Kiểm tra Data Monitor và Consolidation Monitor

### 10.1. Data Monitor — dữ liệu đã được chuẩn bị đến đâu?

Các nhiệm vụ có thể có theo delivered content/customizing:

| Nhóm nhiệm vụ | Mục tiêu | Nếu lỗi, dấu hiệu thường thấy |
|---|---|---|
| **Release Universal Journals** | Mang dữ liệu FI/Universal Journal tới ngữ cảnh group reporting nếu cấu hình dùng. | A chỉ có 450 thay vì 500 vì thiếu chứng từ chưa được release. |
| **Data Collection** | Nạp dữ liệu từ đơn vị nguồn ngoài, API, upload/GRDC. | B không có 400 hoặc nhập vào sai FS item. |
| **Line Item / Reported Data Validation** | Kiểm tra tính nhất quán, breakdown và master data. | Không hoàn tất data preparation hoặc thiếu partner/subitem. |
| **Manual Posting / Standardization** | Điều chỉnh chuẩn mực tập đoàn. | Có +/− ở posting level 10 nhưng bridge chỉ ghi reported 900. |
| **Currency Translation** | Chuyển LC sang GC theo method/rate. | Đơn vị được cộng ở LC rồi so với GC; CTA/rounding bị bỏ quên. |
| **Standardized Data Validation** | Xác nhận dữ liệu chuẩn hóa trước consolidation. | Elimination chạy từ dữ liệu chưa đủ/khác kỳ. |

**Không kết luận “Data Monitor xanh” là số hợp nhất đã đúng.** Elimination còn ở **Consolidation Monitor**; số liệu được điều chỉnh lại hoặc key date/group structure thay đổi cũng có thể làm số khác sau khi task đã chạy.

### 10.2. Consolidation Monitor — posting loại trừ đã chạy chưa?

Kiểm tra các nhiệm vụ theo cấu hình: **Interunit Eliminations**, **Consolidation of Investments**, các consolidation tasks liên quan và validation. Khi cần phân tích −300:

1. Chọn đúng **group `G100`, version `ACT`, period 011/2026** trong monitor.
2. Tìm **elimination task** xử lý intercompany balances cho FS items `121100` và `211100`; đối chiếu status, selection, run log, document type.
3. Kiểm tra rule đã nhận đúng **partner/unit pair U_A–U_B** và group structure tại kỳ. Nếu partner trống hoặc sai unit, thuật toán có thể không nhận được đúng cặp.
4. Truy **document `9000000015`** (nếu có theo bộ dữ liệu giả định), số lượng line items, total elimination và đối ứng.
5. Nếu có **rerun**, manual reversal hoặc correction, liệt kê toàn bộ documents ảnh hưởng đến FS item và tính **net effect** tại cùng kỳ.
6. Chỉ sau khi chứng minh nguyên nhân mới đề xuất sửa **master data mapping, reported data, partner assignment, elimination method** hoặc manual posting; không tạo bút toán tự do −300 để ép báo cáo bằng số kỳ vọng.

## 11. Bài thực hành người học

### 11.1. Dữ liệu đầu vào

Học viên nhận một ô báo cáo ở group `G100`, version `ACT`, 11/2026: **Trade Receivables = 600 triệu VND** trong group currency. Có số liệu:

- Reported AR của `U_A` = **500**, gồm external 200 và khoản phải thu `U_B` là 300.
- Reported AR của `U_B` = **400** (external).
- Reported AP nội bộ của `U_B` đối với `U_A` = **300** (Có AP; trong quy ước debit-positive là **−300**).
- Không có currency translation differences, manual standardization, adjustment hoặc group changes trong ca.
- Có một elimination entry posting level 20 gồm debit AP 300 và credit AR 300.

**Nhiệm vụ:**

1. Ghi bộ tiêu chí filter đủ để lấy đúng 600 từ Group Data Analysis.
2. Tính tổng reported AR trước loại trừ và after-elimination consolidated AR.
3. Giải thích vì sao **intercompany AP −300 của B** không làm AR trực tiếp giảm thêm 300 lần nữa.
4. Chỉ ra cần dùng loại posting level nào để thấy reported data, standardization và interunit elimination.
5. Ghi các trường phải kiểm tra khi drill vào journal entry level 20.
6. Truy A vào FI và B vào data collection, nêu bằng chứng tương ứng và trường hợp drill-through có thể bị hạn chế.
7. Liệt kê tình huống chênh 600: report hiện **900**, report hiện **300**, hoặc app báo **No data** khi jump từ hierarchy parent.

### 11.2. Tự đối chiếu đáp án

| Mục | Kết quả đúng |
|---|---|
| Scope | `ACT / 2026-011 / G100 / GC VND / FS item 121100 / Group View`, đúng hierarchy/period mode và group structure. |
| Reported AR | 500 + 400 = **900 triệu VND**. |
| Loại trừ AR | −300 triệu VND tại posting level **20**. |
| Consolidated AR | 900 − 300 = **600 triệu VND**. |
| Đối ứng loại trừ | Dr AP 300 và Cr AR 300; tổng debit bằng credit. |
| Khoản AP nội bộ | Là **line đối ứng** ở FS item `211100`, không trừ tiếp khỏi `121100` nếu AR elimination −300 đã ghi. |
| Truy A | FI source/ACDOCA khi đủ điều kiện real-time; nếu là data release, kiểm log nguồn và mapping. |
| Truy B | ACDOCU + Data Collection/upload/GRDC/API evidence; không nhất thiết có FI source document ở group tenant. |

**Giải thích các kết quả bất thường:**

- **900 triệu:** có thể chưa bao gồm posting level 20, elimination task lỗi/chưa chạy, report chọn **Reported** thay vì **Consolidated**, hoặc group filter khác.
- **300 triệu:** có thể chỉ lấy một unit/leaf, đảo dấu sai hoặc elimination bị đếm hai lần; kiểm tra breakdown thực tế trước khi kết luận.
- **No data tại parent node:** có release không hỗ trợ jump từ hierarchy parent/virtual aggregate; mở xuống leaf hoặc `_ELIM` rồi drill.
- **600 nhưng số unit không khớp:** có thể tồn adjustment level 10, rounding CT hoặc group change đang bù trừ nhau. Không xác nhận chỉ dựa vào tổng cuối.

## 12. Những lỗi chuyên môn thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách truy đúng |
|---|---|---|
| Report FS item khác số cộng từ G/L units | G/L→FS item mapping, group currency, posted vs reported/standardized, period mode | Đối chiếu từng FS item và posting level trong Group Data Analysis. |
| Report hợp nhất 900 dù pair AR/AP 300 tồn tại | Missing elimination task, partner unit mapping, wrong group, document reversal | Consolidation Monitor và group journal level 20, kiểm tra partner và net. |
| Elimination 300 nhưng ở report 0 | Report filter excluded PL20, hierarchy/group logic, reporting view khác hoặc item nằm dưới virtual elimination member | Mở từng leaf và kiểm tra posting level, consolidation group. |
| Journal level 20 cân Nợ/Có nhưng AR sai | Bút toán vào sai FS item hoặc sai partner; không đồng nhất sign convention | Xem line-level: FS item 121100 và 211100; recheck unit pair. |
| Có data ở ACDOCU nhưng không nhảy FI | Data imported/manual, không phải real-time accounting, thiếu quyền hoặc merged tab không khả dụng | Tìm Data Monitor/source record; kiểm tra điều kiện doc type 0F + blank PL cho FI drill. |
| A reported AR chỉ 450, G/L source 500 | UJ chưa release, filter period/source ledger, mapping/breakdown missing | Data Monitor release log, FI documents và FS item assignment. |
| B bị gấp đôi khi cộng group units | Cộng parent + child hoặc tham gia unit nhiều lần ở các view | Dùng cùng group view, không sum hierarchy subtotal với leaves. |
| Foreign unit reported LC 100, GC 90 | Chuyển đổi tiền tệ và currency translation differences | So LC, GC, rate, currency translation task, CTA/rounding. |
| Report hierarchy node thay đổi giá trị giữa kỳ | Version/time-dependent FS item hierarchy, reporting rules, group membership | Kiểm tra hierarchy validity, FS item settings và structure tại đúng kỳ. |
| Báo cáo và journal cùng scope nhưng không giống | Report uses reporting item rules, custom filters, authorization hoặc carryforward | So lại source FS items và filters sau jump; không giả định context transfer đầy đủ. |
| Bút toán loại trừ có trong kỳ nhưng không hiện | Posting date/period khác, reversed, wrong group, selected comparison period | Xem journal document, reversal/net, group assignment và period. |
| Số A và B cùng đúng nhưng intercompany không match | Partner missing, different currency, offset timing, rate, cross-posting | ICMR/matching detail; kiểm tra source invoice và partner/unit mapping. |

**Nguyên tắc:** tìm **chiều sai đầu tiên** khi đối chiếu từ báo cáo về journal: group/version → kỳ → FS item/reporting item → currency → unit → posting level → document → source. Sửa ở tầng đầu vào tương ứng, không tạo thêm một bút toán loại trừ chỉ để làm số cuối “đẹp”.

## 13. Checklist nghiệm thu và mẫu hồ sơ bằng chứng

### 13.1. Kết quả cần chụp hoặc xuất

| Lớp | Minh chứng PASS |
|---|---|
| Báo cáo cuối | Screenshot/export `Trade Receivables 600 triệu VND`, version/group/period, GC, hierarchy và report ID. |
| FS item | `121100` đúng mapping với node báo cáo; nếu reporting item thì ghi công thức FS items. |
| Group structure | `U_A` và `U_B` thuộc `G100` tại 11/2026, đúng method/validity. |
| Đơn vị A | Reported +500; trích line 200 external +300 partner B; nguồn FI hoặc release log phù hợp. |
| Đơn vị B | Reported +400; AP đối tác −300 ở FS item khác; nguồn data collection và evidence. |
| Posting levels | Breakdown A +500, B +400, adjustment 0, interunit elimination −300, group result +600. |
| Journal elimination | Document type/number/year/period, PL20, pair A–B, FS items 121100/211100, debit AP/credit AR 300. |
| Data Monitor | Nguồn A/B được release/collect, validation/currency translation theo scope đã hoàn tất. |
| Consolidation Monitor | Elimination task hoàn tất, log và document number khớp; không có reversal/duplicate chưa giải thích. |
| Reconciliation bridge | **500 + 400 − 300 = 600 triệu VND**, không bị double count. |
| Audit | Nguồn dữ liệu, người chạy, timestamp, approval, unresolved differences và owner. |

### 13.2. Mẫu worksheet để người học điền

```text
Nhận diện báo cáo
  Report/layout ID:             <mã thực>
  Version / Fiscal Year/Period: ACT / 2026 / 011
  Consolidation Group:          G100
  Consolidation View/Hierarchy: Group View, hierarchy <ID>
  Measure/Currency:             GC Amount / VND
  FS Item/Reporting Item:       121100 / <mapping>
  Consolidated Value:           600 triệu VND

Reported data tại cùng scope
  U_A (external AR):            +200
  U_A (intercompany AR to B):   +300
  U_A total AR:                 +500
  U_B (external AR):            +400
  Reported group AR:            +900

Adjustments và eliminations
  Standardization net:             0
  Currency translation/rounding:   0
  Interunit elimination PL20:   -300
  Group-dependent other:           0
  Consolidated group AR:        +600

Journal evidence
  Document / Type / PL:         <document> / <type> / 20
  Pair:                         U_A / U_B
  Dr AP FS 211100:              +300
  Cr AR FS 121100:              -300
  Reversal/duplicate:           <none / references>
  Monitor task/job:             <task id / log / time>
  Source A:                     <FI doc / release source>
  Source B:                     <data collection batch / source>

Reconciliation result
  Formula: 900 - 300 = 600
  Difference to report: 0
  Sign conventions confirmed:   <yes/no>
  Cut-off / owner / evidence:   <fields>
```

Trong dự án thực tế, lưu **report export**, **group data analysis breakdown**, **group journal entry PDF/Excel/export**, **monitor logs**, **FI docs/source upload files** và **reconciliation worksheet** theo chính sách lưu trữ, phân quyền và bảo mật công ty.

## 14. Kiểm soát nâng cao khi không ra đúng số

### 14.1. Khi có nhiều đồng tiền

Nếu đơn vị A báo cáo bằng VND, B bằng USD nhưng group report VND, số phải đưa vào reconciliation bridge là **GC Amount** sau **currency translation** theo method/rate, không cộng trực tiếp LC của A với LC của B. Cần xem:

- Consolidation version/currency translation method và effective exchange rates tại kỳ.
- FS item translation attributes: balance sheet closing rate, income statement average rate… tùy quy tắc, không mặc định tất cả dùng cùng tỷ giá.
- Translation difference/CTA, rounding postings, document types/posting levels liên quan.
- Differences giữa data amount LC, amount GC và current-period vs YTD.

Trong ca học chính, cả hai là VND, nên **FX effects = 0** theo giả định; số 300 loại trừ không cần quy đổi.

### 14.2. Khi có thay đổi phạm vi hợp nhất

Một consolidation unit có thể gia nhập hoặc rời group giữa năm. Khi đó, phải kiểm tra **consolidation method, ownership, first consolidation, divestiture date** và posting levels liên quan **group changes** (ví dụ 02/12/22 trong một số reporting logics). Không cộng toàn bộ 12 tháng của unit như thể nó luôn thuộc nhóm.

Các **posting level 30** liên quan consolidation of investments có thể tác động báo cáo BS/P&L, nhưng đối với ca phải thu A–B đơn giản chỉ có **posting level 20**. Nếu report group khác group chọn khi elimination chạy, phải kiểm tra **group dependence** và hierarchy structure trước khi tái chạy task.

### 14.3. Khi báo cáo có reporting rules phức tạp

Với báo cáo dòng tiền hoặc statement of changes in equity, **reporting item** có thể được tính bởi **rule-based analysis**, ánh xạ nhiều FS items, movements hoặc các điều kiện. Việc drill từ một ô tổng có thể không mang đầy đủ filter sang group journals. Phải ghi:

1. Reporting item/FS item hierarchy node và **formula/mapping**.
2. Data sources và dimensions trong rule: FS item, subitem, posting level, group/entity, period.
3. Số từng **leaf** của node rồi **reconcile net**; không giả định một consolidated reporting amount tương ứng trực tiếp với một bút toán group journal.

Với báo cáo nhóm theo *profit center, segment, consolidation unit hierarchy*, loại trừ có thể hiển thị dưới **virtual elimination members**; mở leaf đó và đối chiếu cùng loại view. Nếu drill từ parent node cho **No data**, kiểm tra hạn chế kỹ thuật và đi bằng leaf-level; không post thêm journal để “làm hiện dữ liệu”.

## 15. Câu hỏi ôn tập

1. Vì sao **500 + 400 = 900** nhưng số phải thu hợp nhất của `G100` là **600**?
2. Tại sao không lấy bút toán **Nợ AP 300** để giảm tiếp FS item AR một lần nữa?
3. Sự khác nhau giữa **posting level 00**, **10**, **20**, **30** và **posting level trống** là gì?
4. Khi drill từ báo cáo cuối không thấy journal, các chiều/filter nào cần khớp trước khi quy kết thiếu dữ liệu?
5. Vì sao một dòng ACDOCU không nhất thiết có original FI journal trong ACDOCA để nhảy tới?
6. Bút toán interunit elimination PL20 ghi đủ **debit = credit** nhưng chỉ tiêu AR vẫn sai. Nên kiểm tra FS item, partner unit hay reporting view trước?
7. Nếu cả A và B có LC khác nhau, dùng measure nào để tính tổng 600 trong group report?
8. Số group report đúng 600 nhưng báo cáo chuẩn hóa của units có tổng 910; vì sao cần xem posting level 10/điều chỉnh và elimination net?
9. Khi SAP báo **No data** lúc jump từ hierarchy parent nhưng leaf `_ELIM` có −300, có cần tạo lại bút toán không?
10. Điều kiện nào để có thể drill từ group data sang FI source và khi nào phải truy data collection/upload log?

**Gợi ý:** (1) loại khoản AR nội bộ 300 ở level 20; (2) AP là line đối ứng khác FS item; (3) reported, standardized, pairwise elimination, group-dependent, realtime; (4) version, group, period, currency, FS item, view, posting level và hierarchy; (5) upload/group journal có dữ liệu tổng hợp không có FI origin; (6) cần xem cả ba, bắt đầu bằng FS item/partner và sign; (7) GC Amount; (8) các loại adjustment ảnh hưởng bridge; (9) không, mở leaf để drill; (10) real-time document phù hợp và quyền; nếu import thì đi qua nguồn/file/job.

## 16. Tài liệu tham khảo SAP

Các liên kết giúp kiểm chứng khái niệm và chức năng. Chọn đúng **release và deployment model** của tenant vì **group reporting logic, app IDs, posting levels và drill-through** có thể khác:

- [SAP Help – Group Data Analysis (báo cáo hợp nhất, chọn group và hierarchy)](https://help.sap.com/docs/r/90c07e91c7a64f328be3fd6b48955b13/latest/en-US/b00975f83e1c46df9b15f98de88078d5.html?locale=en-US&state=PRODUCTION&version=2608.500).
- [SAP Help – Drilling Through to Group Journals](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7451dc59155f48aeaf53d60019938645.html).
- [SAP Help – Display Group Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/90c07e91c7a64f328be3fd6b48955b13/36eeced62c0241188c63bf760e00240f.html).
- [SAP Help – Display Group Journal Entries – With Reporting Logic](https://help.sap.com/docs/SAP_S4HANA_CLOUD/90c07e91c7a64f328be3fd6b48955b13/81579362a492466e98cc60a033221c70.html).
- [SAP Help – New Reporting Logic (group/hierarchy/combined views)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/86b7e4024e4b4264891ce4d377ca075c.html).
- [SAP Help – Data Monitor (release/data collection/validation/translation)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7f023b8f3d00435b8973c5ba49b46e9f.html).
- [SAP Help – Consolidation (Data Monitor và Consolidation Monitor)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/3813c5d3256046bf9a7348607a72761b.html).
- [SAP Help – Define FS Items (mapping/hierarchy attributes)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4c1fb1e180894848b415365aa8779b4d.html).
- [SAP Help – Manage Group Structure – Unit View](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/bb6e2212b60441d09d893e9a71ceaf7f.html).
- [SAP Help – Navigate from Group Financial Statements – Review Booklet](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/a13b9b4161e34633b4af09fea37c8980.html).
- [SAP Learning – Describing the Consolidation Process in Group Reporting](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/describing-the-consolidation-process-in-group-reporting_bf5a971f-3b17-4c5a-a863-ad8c9f1541b4).
