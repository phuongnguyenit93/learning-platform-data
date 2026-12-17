# Kiểm tra trạng thái các bước thu thập dữ liệu và hợp nhất trước khi phát hành báo cáo

> **Chương:** Báo cáo tập đoàn  
> **Phạm vi học phần:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Đối tượng:** Kế toán hợp nhất, kế toán công ty thành viên, SAP Functional FI/CO và Group Reporting, kiểm toán nội bộ, người phụ trách đóng kỳ và phát hành báo cáo.  
> **Giới hạn:** Bài mô tả quy trình **SAP S/4HANA Group Reporting (FIN-CS)**. Không nhầm với **Real-Time Consolidation (FIN-RTC)**, SAP BPC hay quy trình tùy biến riêng. Tên app, task ID, điều kiện khóa và thao tác có thể khác theo edition, release và cấu hình.

## 1. Kết quả học tập và câu hỏi kiểm soát trọng tâm

Sau bài này, người học có thể:

1. Giải thích mục đích khác nhau của **Data Monitor** và **Consolidation Monitor**; xác định đúng consolidation unit, consolidation group, version, fiscal year/period và group currency đang kiểm tra.
2. Nhận diện **task chưa chạy, đang chạy, lỗi, đã xử lý nhưng chưa khóa và đã khóa (blocked)**; đọc log của từng lần chạy thay vì dựa duy nhất vào màu tổng hợp trên giao diện.
3. Kiểm tra dữ liệu nguồn từ **Universal Journal (ACDOCA)** hoặc nguồn ngoài được chuyển/nhập vào **consolidation journal (ACDOCU)**, rồi kiểm tra các bước chuẩn bị: mapping, validation, net income, manual adjustment, currency translation, intercompany reconciliation.
4. Kiểm tra kết quả **elimination**, **consolidation of investments (COI)**, group-level validation và xử lý dữ liệu thay đổi sau khi một task đã bị khóa.
5. Lập **bằng chứng chốt kỳ và phê duyệt phát hành** dựa trên cả trạng thái hệ thống, dữ liệu thực tế và phê duyệt nghiệp vụ.

**Nguyên tắc điều hành:** Task hiển thị “đã chạy thành công” chưa chắc đã hoàn tất đóng kỳ. Tại Group Reporting, cần hiểu khác biệt giữa **thực thi thành công**, **đã được khóa theo trình tự**, **kiểm soát dữ liệu đạt** và **được phê duyệt báo cáo**. Trạng thái hệ thống hỗ trợ kiểm soát trình tự; trách nhiệm giải trình số liệu vẫn thuộc người sở hữu báo cáo.

## 2. Ranh giới giữa thu thập dữ liệu, hợp nhất và phát hành

### 2.1. Các thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa trong Group Reporting | Điều phải kiểm tra |
|---|---|---|
| **Consolidation unit (CU)** | Đơn vị cung cấp số liệu; thường gắn một pháp nhân hoặc phạm vi công ty được xác định | CU active đúng kỳ, công ty/đơn vị nguồn, currency, phương thức thu thập |
| **Consolidation group** | Cấu trúc các CU cần đưa vào báo cáo hợp nhất | Phạm vi các CU, ngày hiệu lực, nhóm con, phương pháp và tỷ lệ hợp nhất |
| **Version** | Phiên bản số liệu xử lý hợp nhất | Actual/budget/adjusted theo thiết kế, tránh so nhầm versions |
| **Fiscal year/period** | Kỳ báo cáo và kỳ xử lý hợp nhất | Cùng calendar và cut-off; kiểm tra cuối năm/carryforward |
| **FS item** | Financial statement item ánh xạ tài khoản vào cấu trúc báo cáo tập đoàn | G/L → FS item, thuộc tính/sign/subassignment |
| **Trading partner / partner CU** | Khóa nhận diện đối tác nội bộ tập đoàn | Có đủ trên số dư/giao dịch IC cần đối chiếu |
| **ACDOCA** | Universal Journal, dữ liệu bút toán kế toán nguồn trong SAP S/4HANA | Source ledger, company code, account, period, posting, các trường cần map |
| **ACDOCU** | Consolidation journal lưu reported data và group postings | Đúng version, CU, group, FS item, document type, posting level |
| **Data Monitor** | Màn hình giám sát **thu thập và chuẩn bị số liệu** theo CU | Từng task, lỗi dữ liệu, log và trạng thái block |
| **Consolidation Monitor** | Màn hình giám sát **hợp nhất và validation** theo group | Elimination, COI, group validation, blocked status |
| **Task Job / Task Log** | Bằng chứng cho lần chạy, thông điệp và đối tượng xử lý | Thời điểm, người/job, mode, kết quả, lỗi và số liệu đầu ra |
| **Posting level (PL)** | Phân lớp số liệu reported/adjustment/elimination | Không gộp reported balances với consolidation adjustments như cùng một bút toán FI |

**Lưu ý:** Một **company code** không nhất thiết luôn trùng một-một với một **consolidation unit**. Mô hình derivation theo company code và profit center hoặc cấu trúc group có thể được thiết kế khác. Không suy đoán đầy đủ scope chỉ từ danh sách company codes ở FI.

### 2.2. Luồng kiểm soát đầu cuối

~~~mermaid
flowchart TD
    A["Xác định phạm vi đóng kỳ<br/>Group + version + year/period + CU"] --> B["Kế toán đơn vị hoàn tất source close<br/>Kiểm tra trial balance và cut-off"]
    B --> C["Data Monitor<br/>Release ACDOCA / upload / GRDC"]
    C --> D["Data preparation<br/>FS mapping, net income, validation,<br/>manual adjustments, currency translation"]
    D --> E["IC matching và reconciliation<br/>Giải quyết chênh lệch partner"]
    E --> F{"Các task Data Monitor<br/>đã đạt và block?"}
    F -- "Chưa" --> G["Đọc logs, sửa source hoặc mapping,<br/>chạy lại theo quy tắc unblock"]
    G --> C
    F -- "Đã đạt" --> H["Consolidation Monitor<br/>Eliminations, COI, reclassifications"]
    H --> I["Validation ở cấp tập đoàn<br/>Đối chiếu B/S, P&L, IC, ownership"]
    I --> J{"Kết quả hợp nhất<br/>và trạng thái đã khóa?"}
    J -- "Không" --> K["Mở khóa có kiểm soát, điều chỉnh,<br/>chạy lại downstream"]
    K --> H
    J -- "Có" --> L["Review, ký xác nhận, snapshot báo cáo"]
    L --> M["Phát hành báo cáo có kiểm soát<br/>Version + kỳ + group + currency"]
~~~

Thứ tự thực tế có thể có **pre-run** của elimination hoặc currency translation trong lúc kế toán đơn vị chưa khóa hoàn toàn. **Pre-run chỉ phục vụ đánh giá sơ bộ**; phải xác định thời điểm khóa dữ liệu và chạy kết quả cuối cùng sau khi dữ liệu đầu vào được chốt.

### 2.3. Trách nhiệm giữa các bộ phận

| Vai trò | Trách nhiệm chính trước phát hành |
|---|---|
| **Local Finance / CU preparer** | Chốt số FI, kiểm soát cut-off, cung cấp trial balance/source, xử lý sai mapping hoặc partner |
| **Group Reporting operator** | Chạy Data Monitor/Consolidation Monitor, kiểm tra logs, giải quyết errors, ghi lại status và kết quả |
| **Intercompany controller** | Đối chiếu giao dịch hai chiều, tìm thiếu invoice/accrual, xác nhận chênh lệch cho phép |
| **Group Accountant / Consolidation specialist** | Kiểm tra translation, journal adjustments, elimination, COI, group FS |
| **FI/CO Functional** | Truy vết từ FI source sang consolidation, xác minh mapping và chênh lệch giữa phân hệ |
| **Master Data / Technical Integration** | CU/FS item/partner mapping, upload/API/job, xử lý lỗi cấu hình/chuyển dữ liệu |
| **Group Controller / Approver** | Duyệt ngoại lệ, sign-off kỳ, cho phép phát hành bản báo cáo cuối |

## 3. Preflight trước khi xem màu trạng thái trong Monitor

**Bước 1 — Chốt bộ tham số dùng chung.** Ghi rõ **group, version, fiscal year/period, group currency, consolidation chart of accounts, hierarchy/key date** và ngày/giờ cut-off. Chỉ so hai màn hình khi cùng một bộ tham số.

**Bước 2 — Xác định scope.** Liệt kê đầy đủ CU có hiệu lực trong kỳ, CU hợp nhất toàn phần, liên kết, CU mới mua/bán, group changes, đơn vị phải nộp dữ liệu và những task **not relevant** có lý do. Không tính CU không có trong scope là “nộp thiếu”.

**Bước 3 — Phân loại nguồn dữ liệu theo CU.**

- CU tích hợp SAP: kiểm tra **Transfer from Universal Journal**, company code/ledger liên quan, tài khoản G/L → FS item, dữ liệu trading partner, các trường subassignment quan trọng.
- CU ngoài SAP: kiểm tra phương án **Flexible Upload**, **Group Reporting Data Collection (GRDC)** hoặc API, mapping từ trial balance nguồn, file version, source currency và bằng chứng upload/reconciliation.
- CU có manual adjustment: kiểm tra posting level, document type, lý do và phê duyệt; tránh lấy manual posting để che lỗi dữ liệu FI chưa sửa.

**Bước 4 — Xác định lịch và trạng thái của kỳ.** Kỳ phải được mở theo quy trình để thực thi task thích hợp. Nếu đơn vị vẫn có thể post FI sau khi đã release dữ liệu, cần ghi rõ chính sách **late posting**, lịch chạy release lần cuối, điều kiện rerun downstream và quyền phê duyệt thay đổi.

**Bước 5 — Kiểm tra quyền và job.** Operator có quyền xem/run/block/unblock task đúng scope; background job đang scheduled/running/failed phải được phân biệt với task result. Một task còn pending do job chưa chạy là nguyên nhân khác với một task đã chạy và báo lỗi dữ liệu.

## 4. Data Monitor: kiểm tra thu thập và chuẩn bị dữ liệu

Data Monitor hiển thị các task theo **consolidation unit**, dùng để chuyển dữ liệu nguồn thành reported/standardized data có thể hợp nhất. Ở phiên bản SAP Help cho **SAP S/4HANA Group Reporting 2025 FPS01**, một số task ID của nội dung Best Practices là:

| Task ID tham chiếu | Tên task theo SAP Help | Điều kiện và bằng chứng cần xem |
|---|---|---|
| **1010** | Balance Carryforward | Áp dụng khi cần chuyển số dư đầu năm; số đầu kỳ và hệ quả kỳ mới khớp |
| **1015** | Release Universal Journals | Dữ liệu từ ACDOCA sang ACDOCU cho CU tích hợp; mapping, delta, log phát hành |
| **1020** | Data Collection | Dữ liệu ngoài SAP/upload/GRDC; số bản ghi, trạng thái load và số dư nguồn |
| **1050** | Line Item Validations | Kiểm tra thuộc tính dòng, partner, FS item/subassignment và lỗi theo rule |
| **1030** | Calculate Net Income | Tính/chuyển kết quả kinh doanh theo logic báo cáo tập đoàn |
| **1080** | Reported Data Validation | Kiểm tra tổng hợp reported balances và rule tập đoàn |
| **1095** | Manual Posting (PL10) | Journal chuẩn hóa/điều chỉnh ở lớp phù hợp, đủ reference và approval |
| **1100** | Currency Translation | Chuyển local currency sang group currency theo phương pháp, rate và kỳ |
| **1130** | Preparation for Consolidation Group Changes | Hỗ trợ trường hợp thay đổi cấu trúc nhóm cần xử lý |
| **1180** | Standardized Data Validation | Kiểm tra chuẩn hóa sau các bước điều chỉnh và dịch tiền tệ |

**Task ID là ví dụ từ tài liệu Best Practices, không phải bộ ID bất biến** của mọi hệ thống. Có thể thiếu/đổi trình tự hoặc thêm custom task theo cấu hình. Chỉ kiểm các task **relevant** với CU, group và kỳ; một số task phục vụ năm tài chính mới không bắt buộc thực hiện lại ở mọi kỳ tháng.

### 4.1. Kiểm tra Release Universal Journals

Quy trình tích hợp đọc các dòng FI phù hợp từ **ACDOCA**, xác định consolidation unit, FS item, trading partner, subitem và trường cần thiết, rồi ghi dữ liệu vào **ACDOCU**. Đây là cầu nối dữ liệu; **việc FI đã post chứng từ chưa bảo đảm chứng từ đã được release để hợp nhất**.

Đối với từng CU SAP cần thực hiện:

1. Đối chiếu tổng nguồn trên FI theo company code/ledger/period/currency và phương pháp trích dữ liệu được duyệt.
2. Xem CU đã bật **Transfer from Universal Journal** phù hợp và task 1015 có trong monitor chưa.
3. Kiểm tra **G/L to FS item mapping** đủ và đúng; một tài khoản chưa map có thể gây lỗi validation hoặc khiến số liệu không đi đúng báo cáo.
4. So thời điểm **lần release cuối** với thời điểm **FI document cuối**; nếu có late posting sau lần release, xác định cần release lại.
5. Đọc log về document count, lỗi subassignment, posting period, currency, partner missing và value differences; truy đến document nguồn.
6. Kiểm tra kết quả ở ACDOCU/report theo FS item và CU; tránh tự cộng trùng source figures với consolidation entries ở posting levels khác.

Release có cơ chế tiếp nhận thay đổi/delta phù hợp; **không tự cộng số của mỗi lần release như các lần tải độc lập**. Re-run cần kiểm tra tài liệu job, scope và số thay đổi thực tế.

### 4.2. Kiểm tra Data Collection từ nguồn ngoài

Đối với CU ngoài SAP, tải số liệu bằng **Flexible Upload, GRDC hoặc API** theo kiến trúc thực tế. Tối thiểu phải lưu:

- **Nguồn**: tên file, checksum/version nếu quy trình có, người gửi, kỳ và ngày chốt trial balance.
- **Mapping**: mã tài khoản nguồn → FS item, entity → CU, partner codes, movement/subitem, currency.
- **Kết quả load**: số dòng nguồn/nhận/loại, số tiền theo debit-credit hoặc closing balance, danh sách lỗi.
- **Dấu vết kiểm tra**: reconciliation tổng nguồn và tổng đã vào ACDOCU, lý do các dòng không hợp nhất.

Ví dụ, file upload 1.200 triệu VND từ đơn vị ngoài SAP không được coi là đã thu thập đủ chỉ vì job “Success”, nếu một dòng G/L trị giá 100 triệu bị loại do **FS item không hợp lệ**. Số tổng đã vào phải được so với **giá trị được kỳ vọng** và log từng dòng.

### 4.3. Kiểm tra Data Preparation và validation

| Nhóm việc | Mục đích | Câu hỏi kiểm thử |
|---|---|---|
| **Net Income Calculation** | Căn chỉnh kết quả kinh doanh với cấu trúc balance sheet/P&L tập đoàn | Sau task, tổng B/S và P&L theo rule đã duyệt khớp không? |
| **Line Item/Reported Validation** | Kiểm tra thuộc tính và cân đối nguồn | Có rule lỗi nghiêm trọng, account chưa map, thiếu partner, debit-credit mismatch? |
| **Manual Group Journal Entries** | Chuẩn hóa/chỉnh số theo chuẩn tập đoàn | Có chứng từ, posting level, reviewer và lý do; không ghi trùng FI? |
| **Currency Translation** | Dịch local currency sang group currency | Rate type, kỳ, FS item method, translation difference/CTA có đúng? |
| **Standardized Data Validation** | Kiểm soát số sau chuẩn hóa | Data sau correction vẫn đạt rules hay đã xuất hiện chênh lệch mới? |
| **Intercompany Matching & Reconciliation (ICMR)** | So số dư/giao dịch hai phía trước elimination | Đơn vị/partner đúng, chênh lệch trong ngưỡng phê duyệt, không che lỗi source? |

**Currency translation** không đơn thuần là nhân mọi FS item với một tỷ giá tại cuối kỳ. Bảng cân đối, P&L, vốn chủ, historical rates và chênh lệch chuyển đổi có thể dùng các phương pháp khác theo kế toán tập đoàn; một số posting cần rates/historical information riêng. Cần xem **currency translation method + exchange rate data + FS item properties**, sau đó đối chiếu translation log và báo cáo.

**Intercompany matching** và **elimination** khác nhau: matching tìm và giải thích chênh lệch; elimination ghi bút toán loại trừ nội bộ tại mức tập đoàn. “IC reconciliation = 0” không bảo đảm elimination đã được chạy.

## 5. Trạng thái task: chạy thành công khác hoàn tất/đã block

### 5.1. Trạng thái dùng trong điều hành

Tên hiển thị hoặc biểu tượng có thể khác theo release/giao diện. Cần diễn giải theo **ý nghĩa** sau:

| Tình trạng kiểm soát | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| **Open / Not Started** | Task chưa được hoàn tất theo quy trình | Xác nhận có cần chạy, nguồn đã sẵn sàng chưa |
| **Scheduled / Running** | Job đã lên lịch hoặc đang xử lý | Xem job progress và chờ kết quả cuối; không sign-off khi chưa xong |
| **Error / Failed** | Task chạy nhưng có lỗi hoặc validation thất bại | Đọc Task Logs, xử lý nguyên nhân, rerun |
| **Executed successfully, not blocked** | Đã có kết quả chạy, nhưng chưa khóa quy trình | Kiểm tra dữ liệu và predecessor; block khi được phép |
| **Blocked / Locked by process** | Task đã được người dùng/quy trình khóa sau khi đạt điều kiện | Dữ liệu ở lớp đó được kiểm soát; chỉ unlock có lý do |
| **Not relevant** | Task không áp dụng theo scope/cấu hình đã xác nhận | Ghi rõ lý do, không coi mặc định là lỗi |
| **Overridden / Forced status** | Có thao tác ghi đè trạng thái bởi quyền hoặc cấu hình | Kiểm tra phê duyệt và audit trail; không coi là bằng chứng rule đạt |

Trong một số màn hình chuẩn, **overall status xanh/complete đòi hỏi các task relevant đã bị block**, không chỉ từng lần chạy trả về success. SAP cho phép một số task như **Data Collection** hoặc **Manual Posting** được block dù không có bước run trực tiếp; phải dựa trên **bằng chứng dữ liệu đã thu thập/điều chỉnh**. Thao tác **Block** ở đây là **chốt/khóa tiến trình**, không đồng nghĩa task bị lỗi.

### 5.2. Rerun, unblock và tác động dây chuyền

SAP quản lý thứ tự phụ thuộc giữa các task. Một task **đã blocked thường phải được unblocked trước khi chạy lại**. Khi mở khóa task ở trước, **downstream tasks có thể đồng thời bị mở khóa**, vì số liệu của chúng phụ thuộc đầu vào cũ.

Ví dụ: Sau khi chốt release tháng 11, kế toán ghi thêm một invoice tại công ty thành viên. Nếu cần đưa chứng từ vào báo cáo tháng 11, nhóm hợp nhất phải thực hiện quy trình được duyệt:

1. Xác định **FI document, thời điểm ghi nhận, số tiền, FS item và kỳ ảnh hưởng**.
2. Ghi yêu cầu thay đổi và xin người có quyền phê duyệt mở lại phần đã khóa.
3. **Unblock** các task liên quan theo dependency; đưa dữ liệu mới vào qua release lại.
4. Chạy lại validation, net income/translation, IC matching, elimination, COI và group validation **nếu bị ảnh hưởng**; không chỉ rerun release rồi giữ nguyên báo cáo đã ký.
5. Xác nhận **tất cả task relevant được block lại** và báo cáo đã cập nhật cùng version/cut-off; lưu lịch sử và người chấp thuận.

**Nguyên tắc:** Rerun chỉ có giá trị khi ghi nhận rõ **delta của dữ liệu, các task bị invalidated, log của lần chạy mới và chấp thuận phát hành lại**. Không thực hiện thao tác **Reset status** hàng loạt chỉ để làm biểu tượng chuyển màu xanh.

### 5.3. Đóng kỳ không tự thay cho quy trình duyệt báo cáo

Data Monitor và Consolidation Monitor cho biết mức độ hoàn tất các task và kiểm soát logic. Dù đều xanh/blocked, trước phát hành vẫn phải xác nhận:

- Phạm vi CU/group, ownership và thời điểm có hiệu lực không bị thiếu;
- Các khoản trọng yếu đã reconciliation đến FI source và group reports;
- Manual journal có người duyệt, không để open issues không được miễn trừ;
- Chênh lệch IC/translation/COI đã xử lý hoặc có **documented exception** được phê duyệt;
- Tài liệu báo cáo đúng version, kỳ, currency, ledger/method và cut-off;
- Có **business sign-off** của group controller và cơ chế freeze/export theo chính sách.

## 6. Consolidation Monitor: kiểm tra hợp nhất cấp group

Sau khi thu thập và chuẩn bị dữ liệu, **Consolidation Monitor** thực hiện các task hợp nhất ở **consolidation group**. Có thể chạy từng task hoặc các nhóm task/full consolidation tùy tính năng/release. Kết quả automatic tasks phải kiểm trong **Task Logs/Task Jobs**; không kết luận số liệu đã đúng chỉ vì người vận hành nhấn “Run”.

| Nhóm consolidation task | Yêu cầu đầu vào | Đầu ra cần đối chiếu |
|---|---|---|
| **Intercompany receivables/payables elimination** | Partner CU, AR/AP nội bộ đối ứng, số dư dịch group currency | Bút toán loại trừ đúng hai bên và chênh lệch theo rule |
| **Intercompany revenue/expense elimination** | Bán/mua hoặc doanh thu/chi phí nội bộ tương ứng | Giảm revenue và expense nội bộ, giữ doanh thu bên ngoài |
| **Unrealized profit in inventory/fixed assets** nếu áp dụng | Nội bộ bán hàng chưa tiêu thụ/khấu hao tài sản, cost/profit | Giá trị và điều chỉnh kỳ sau đúng phương pháp |
| **Reclassifications / other automatic postings** | Rule, FS item, posting level, method | Các group journal đúng amount và receiver |
| **Group share data / ownership** | Group structure, tỷ lệ trực tiếp/gián tiếp, effective date | Tỷ lệ và phương pháp hợp nhất chính xác kỳ hiện hành |
| **Consolidation of Investments (COI)** | Equity/investment balances, ownership, acquisition/disposal history | Elimination investment–equity, goodwill/NCI theo phương pháp đã duyệt |
| **Group-level Validation** | Toàn bộ reported + adjustments + eliminations | Quy tắc bảng cân đối, P&L, IC, ownership và movement được thỏa |

Một doanh nghiệp có thể không dùng mọi task, chẳng hạn **COI hoặc unrealized profit** phụ thuộc cấu trúc sở hữu và nghiệp vụ phát sinh; phải xác nhận cấu hình và chính sách để quyết định **N/A**. Ngược lại, một task bị ẩn do lọc nhầm group hoặc thiếu quyền không được tự coi là N/A.

### 6.1. Khi nào được chạy pre-run?

Theo tài liệu SAP Help, có thể chạy hợp nhất sơ bộ để thấy số loại trừ trước khi Data Monitor hoàn toàn khóa. Tuy nhiên, trước khi **update run/block chính thức ở Consolidation Monitor**, SAP khuyến nghị **block các Data Monitor tasks** tương ứng. Chạy pre-run mà không đánh dấu rõ ràng có nguy cơ khiến người đọc dùng nhầm số dự kiến làm số phát hành.

### 6.2. Kiểm soát COI và phương pháp hợp nhất

COI dựa trên **group shares, consolidation method, ownership dates, capital/equity/investment values**, có thể có non-controlling interests (NCI), goodwill hoặc xử lý step acquisition/disposal. **Không dùng quy tắc đơn giản “tỷ lệ sở hữu lớn hơn 50% thì luôn hợp nhất toàn phần” như thay thế đánh giá quyền kiểm soát theo chuẩn mực và cấu hình**. Kế toán tập đoàn phải duyệt group structure, tỷ lệ và phương pháp trước khi chốt COI.

Kiểm tra cùng kỳ khi có mua/bán công ty con hoặc tỷ lệ sở hữu đổi: không lấy ownership matrix kỳ trước, không chạy lại COI thiếu dữ liệu acquisition/disposal, và phải so bút toán group journals theo posting level để tránh đếm hai lần.

## 7. Tình huống xuyên hệ thống: một kỳ chốt bị thiếu dữ liệu

### 7.1. Dữ kiện giả lập của bài

Tập đoàn giả lập **GRP-100** cần phát hành báo cáo **tháng 11/2026**; số liệu theo **version ACT**, group currency **VND**. Ba consolidation units nằm trong phạm vi toàn phần ở kỳ đang xét:

| Consolidation unit | Nguồn dữ liệu | Trạng thái thu thập lúc kiểm tra đầu tiên | Điểm cần chú ý |
|---|---|---|---|
| **CU-A** | SAP S/4HANA FI → Group Reporting qua Release Universal Journals | Release, validation và currency-related tasks relevant đã chạy/blocked | Có phải thu nội bộ CU-B **550 triệu VND** |
| **CU-B** | SAP S/4HANA FI → Group Reporting qua Release Universal Journals | Release đã **blocked** nhưng có bút toán FI mới sau lần release cuối | Nợ phải trả nội bộ trên ACDOCU chỉ **520 triệu VND** |
| **CU-C** | Hệ thống ngoài SAP → Flexible Upload | Upload **Error** do một G/L nguồn 100 triệu chưa map FS item | Trial balance gốc: tổng Nợ **1.200 triệu**, tổng Có **1.200 triệu** |

Tất cả tên group/CU, số tiền và trạng thái ở đây **chỉ là mô phỏng** để làm bài tập. Không suy ra đây là cấu hình hay số liệu của một doanh nghiệp thật. Không có tình huống PRACTICE_CONTEXT riêng được giao.

**Thông tin bổ sung về CU-A và CU-B:** CU-A cung cấp dịch vụ nội bộ cho CU-B trị giá **550 triệu VND**, giả định không có thuế/điều chỉnh khác trong mô hình này; toàn bộ dịch vụ được CU-B tiêu dùng trong tháng, không có tồn kho hoặc lợi nhuận chưa thực hiện. CU-A đã báo nhận **phải thu IC 550 triệu** và **doanh thu IC 550 triệu**. CU-B có **phải trả IC 520 triệu** và **chi phí IC 520 triệu** ở ACDOCU, nhưng kế toán CU-B đã post thêm **bút toán chi phí/phải trả 30 triệu** trong FI sau thời điểm Group Reporting release gần nhất. Tại FI của CU-B hiện có **550 triệu**; tại ACDOCU vẫn là **520 triệu**.

**Thông tin CU-C:** Trial balance nguồn có tổng debit 1.200 và credit 1.200 triệu VND. Một account debit **100 triệu VND** không có FS item mapping. Giả sử các dòng còn lại được nhận vào vùng xử lý: báo cáo sau import thiếu 100 triệu debit; upload/validation phải được đánh dấu lỗi theo rule của bài.

### 7.2. Tại thời điểm đầu, vì sao chưa được phát hành?

| Điểm kiểm soát | Expected trước phát hành | Hiện trạng T0 | Kết luận |
|---|---|---|---|
| Số CU trong scope có dữ liệu hợp lệ | **3/3** | CU-C lỗi import/validation | **FAIL** |
| Release CU-B phản ánh FI tại cut-off cuối | Có bút toán 30 triệu sau lần release | ACDOCU thiếu 30 triệu | **FAIL** |
| Đối chiếu phải thu/phải trả IC A–B | 550 = 550 triệu | 550 ≠ 520 triệu | **FAIL**, lệch **30 triệu** |
| Data Monitor tasks relevant ở mọi CU | Đã giải lỗi và blocked | CU-C còn Error | **FAIL** |
| Consolidation Monitor | Kết quả elimination và group validation đạt; blocked | Chỉ có thể xem pre-run/đang chờ dữ liệu | **Chưa đủ điều kiện** |
| Business sign-off | Có reviewer chấp thuận final results | Chưa có vì dữ liệu chưa đủ | **FAIL** |

**Quy tắc đánh giá:** Chỉ cần **một đơn vị trọng yếu chưa có dữ liệu được xác nhận** hoặc một **validation trọng yếu vẫn lỗi** là không thể coi báo cáo đã sẵn sàng theo tiêu chí UAT của bài; ngay cả khi một phần monitor xanh.

### 7.3. Xử lý CU-B: FI đã có dữ liệu nhưng Group Reporting vẫn thiếu

1. Lấy số **FI document 30 triệu** của CU-B, xác nhận đúng tháng 11/2026, đúng account và **partner CU-A**, trạng thái posted (không parked/reversed).
2. So **last release timestamp** của CU-B với posting timestamp của chứng từ; xác định bút toán ở FI sau release.
3. Theo phân quyền/approval, **unblock task Release Universal Journals** và các task downstream bị ảnh hưởng. Không sửa số trực tiếp ở ACDOCU để che chênh lệch.
4. Chạy release/delta theo công cụ hiện có, sau đó xem log: có đưa dữ liệu 30 triệu mới vào **ACDOCU** đúng FS item và partner không?
5. So dữ liệu CU-B sau release: **520 + 30 = 550 triệu VND** phải trả IC và chi phí IC. Đây là phép cộng **diễn giải thay đổi cuối cùng**, không phải hướng dẫn cộng thủ công dữ liệu của hai lần release để tránh ghi trùng.
6. Chạy lại line-item validation, reported-data validation, calculation/translation và các bước khác mà dependency bị ảnh hưởng; chỉ **block lại** khi đạt.

### 7.4. Xử lý CU-C: upload có log lỗi mapping

1. Xác định số account nguồn bị thiếu mapping, số tiền **100 triệu VND**, dấu Nợ, FS item hợp lệ được nhóm kế toán xác nhận.
2. Hoàn thiện mapping theo cơ chế cấu hình đúng version/period và kiểm tra master data; không gán vào một FS item bất kỳ chỉ để qua validation.
3. Tải lại dữ liệu theo **chế độ cập nhật/replace/overwrite phù hợp giao diện**, kiểm soát tránh cộng dồn bản cũ. Kiểm tra log số dòng và trạng thái từng record.
4. Đối chiếu nguồn với ACDOCU: **debit 1.200 triệu; credit 1.200 triệu**, chênh **0 triệu** trên tập dữ liệu giả định, sau khi loại đúng những FS items không thuộc phạm vi báo cáo nếu được phê duyệt.
5. Chạy lại net income/validation/translation và các task downstream relevant; lưu upload file ID, mapping version, logs và block task khi đạt.

**Điểm nhận diện lỗi:** Upload job hiện “Completed” có thể chỉ phản ánh job đã kết thúc; phải đọc **message severity và dữ liệu chấp nhận/từ chối**. Không suy đoán file nhập xong vì một con số tổng ở báo cáo trông hợp lý.

### 7.5. Kiểm tra matching và elimination sau khi các đơn vị đã chốt

Sau xử lý, CU-A và CU-B đều báo **550 triệu VND**:

| Chỉ tiêu (triệu VND) | CU-A | CU-B | Chênh lệch cần theo dõi |
|---|---:|---:|---:|
| Phải thu IC từ CU-B | 550 | — | |
| Phải trả IC cho CU-A | — | 550 | **550 − 550 = 0** |
| Doanh thu IC bán dịch vụ | 550 | — | |
| Chi phí IC mua dịch vụ | — | 550 | **550 − 550 = 0** |

**Bút toán elimination minh họa trên lớp Group Reporting** (số tiền tính bằng triệu VND):

- Loại trừ công nợ: **Nợ phải trả nội bộ 550 / Có phải thu nội bộ 550**.
- Loại trừ doanh thu và chi phí nội bộ: **Nợ doanh thu nội bộ 550 / Có chi phí nội bộ 550**.

Hai bút toán minh họa đều **cân bằng Nợ = Có** và loại các quan hệ nội bộ giả định đã đối ứng hoàn toàn. **Không ghi bút toán elimination này trong FI sổ riêng của CU-A hoặc CU-B** nếu đó là nghiệp vụ Group Reporting; nó phải được tạo ở consolidation journal đúng posting level, group, document type và rule. Nếu một phần dịch vụ nằm trong tài sản/tồn kho, hoặc có thuế, ngoại tệ, chưa thực hiện/khác chính sách kế toán, cần thêm các điều chỉnh tương ứng; ví dụ trên cố ý bỏ qua các trường hợp đó.

Sau chạy automatic eliminations, yêu cầu **group-level validation bằng 0 chênh lệch trọng yếu** theo bộ rule của bài. Mọi số được so tại **cùng version ACT, kỳ 11/2026 và group GRP-100**. Sau đó mới xem tình trạng blocked và business sign-off.

### 7.6. Kết quả cuối cần đạt

| Điều kiện chốt | Kết quả yêu cầu trong bài |
|---|---|
| CU coverage | **3/3** CU đủ dữ liệu và relevant Data Monitor tasks đã khóa |
| CU-B FI → ACDOCU | **550 triệu**, bao gồm late posting 30 triệu |
| CU-C trial balance | **Debit 1.200 = Credit 1.200 triệu**, không còn lỗi mapping |
| IC matching CU-A/CU-B | **550 = 550 triệu**, chênh **0 triệu** |
| Elimination | Công nợ và revenue/expense nội bộ được loại đúng **550 triệu** mỗi quan hệ theo ví dụ |
| Group validation | Không còn lỗi **critical**; xử lý hoặc duyệt mọi warning theo policy |
| Monitor status | Relevant tasks trong Data Monitor và Consolidation Monitor **blocked/closed đúng trình tự** |
| Business approval | Có người review/approve, version/cut-off và bản báo cáo cố định để phát hành |

**Không cộng các giá trị của CU-C vào con số 550 triệu IC** để kết luận hợp nhất tăng/giảm bao nhiêu: CU-C là dữ liệu trial balance độc lập; các chỉ tiêu/FS item cụ thể của CU-C chưa được đưa ra để tính hợp nhất toàn bộ. Bài tập chỉ cho phép kết luận **trạng thái chốt kỳ và các đối chiếu có dữ liệu đầy đủ**.

## 8. Các phép đối chiếu số liệu vượt ra ngoài màu task

### 8.1. Dữ liệu đơn vị và số liệu tập đoàn

| Phép đối chiếu | Hai đầu kiểm tra | Nguyên nhân sai lệch thường gặp |
|---|---|---|
| **Local FI → reported data** | ACDOCA/trial balance → ACDOCU reported posting level | Release thiếu late postings, FS item mapping sai, ledger/period khác |
| **Upload ngoài SAP → reported data** | File/GRDC source → ACDOCU | File sai version, load trùng, thiếu FS mapping, sai debit/credit sign |
| **Reported → standardized** | Reported balance → manual/automatic adjustments | Journal thiếu owner, post trùng, sai posting level, sign đảo |
| **Local currency → group currency** | LC amount + translation method/rates → GC amount | Sai tỷ giá, thiếu historical rate, khác translation key/date |
| **Intercompany** | A-to-B AR/revenue → B-to-A AP/expense | Thiếu partner, cut-off khác, invoice chưa post, currency mismatch |
| **Ownership/COI** | Ownership/equity/investment source → COI journal | Sai effective date, method, group shares, acquisition movements |
| **Group FS consistency** | Closing balance sheet/P&L/cash flow và group validation | Elimination chưa chạy, số FI thay đổi sau block, mapping báo cáo sai |
| **Final report snapshot** | Report package → group/version/period/currency/last job | Xuất nhầm group, version, currency, date hoặc bản pre-run |

Một số giao dịch trong ACDOCA được dẫn qua mapping hoặc transformed trước khi vào ACDOCU, vì vậy **không luôn mong chờ tổng từng G/L bằng đúng một FS item**. Cần làm rõ account mapping, sign convention, breakdown type, movement/subitem và posting levels.

### 8.2. Kiểm tra currency translation bằng một mini-case độc lập

Một CU ở nước ngoài báo **doanh thu kỳ 10.000 USD**, giả sử policy chọn **tỷ giá bình quân 25.000 VND/USD** cho FS item doanh thu. Trong phép tính minh họa:

- Báo cáo group currency của chỉ tiêu doanh thu = **10.000 × 25.000 = 250.000.000 VND**.
- Nếu một khoản **phải thu cuối kỳ 2.000 USD** và rule của FS item đó yêu cầu tỷ giá cuối kỳ **25.300 VND/USD**, số minh họa = **2.000 × 25.300 = 50.600.000 VND**.
- Không lấy **250.000.000 + 50.600.000 VND** làm tổng doanh thu/tài sản: đây là **hai FS items độc lập thuộc hai nhóm báo cáo**, chưa đủ dữ liệu balance sheet để xây một bảng hợp nhất.
- Hệ thống có thể phát sinh **currency translation difference/CTA** theo phương pháp áp dụng. Không tự tính/ghi bút toán CTA chỉ từ hai dòng ví dụ.

Nếu translation task báo success nhưng lại dùng **closing rate 25.300** cho doanh thu khi policy đã chốt average rate 25.000, kết quả là **253.000.000 VND**, lệch **+3.000.000 VND** so mức kỳ vọng 250 triệu. Đây là **lỗi nội dung hoặc cấu hình**, dù job không bị lỗi kỹ thuật.

### 8.3. Kiểm tra status với thực tế dữ liệu sau correction

Khi báo cáo Group Data Analysis vẫn khác bảng ký duyệt:

1. So **cùng group/version/fiscal period/group currency** và filters.
2. Kiểm tra task đang bị **blocked** từ trước hay đã được **unblocked/rerun** sau latest FI posting/upload.
3. Truy liệu qua **CU + FS item + partner + subitem + posting level + document type**.
4. Kiểm tra **group journals/elimination** tại posting levels khác reported data.
5. Đối chiếu report formula, FS hierarchy, consolidation group changes, balance carryforward và selection của reporting app.

Tránh kết luận hệ thống sai chỉ vì so một báo cáo **reported data** với một báo cáo **consolidated data**; hai báo cáo có thể khác một cách hợp lý do eliminations, reclassifications và COI.

## 9. Ma trận điều kiện phát hành và xử lý ngoại lệ

Để quyết định **GO/NO-GO**, tổ chức nên định nghĩa rõ **control gate** cho phiên bản và kỳ báo cáo. Ví dụ tham chiếu:

| Gate | Điều kiện thông qua | Bằng chứng cần lưu | Owner xác nhận |
|---|---|---|---|
| **G01 — Scope** | Danh sách CU/hierarchy, method, ownership hiệu lực đã duyệt | Snapshot group structure và các thay đổi kỳ | Group Accounting |
| **G02 — Local close** | Các CU đã nộp/truyền báo cáo nguồn đạt cut-off | FI close sign-off, trial balances, source timestamp | Local Finance |
| **G03 — Data acquisition** | Mọi CU thuộc scope có reported data, không thiếu source quan trọng | Release/upload logs, reconciliation by CU | Group Reporting Operator |
| **G04 — Data preparation** | Relevant validation/translation/standardizing tasks đạt và **blocked** | Data Monitor status, error logs rỗng hoặc được xử lý | Group Accountant |
| **G05 — Intercompany** | Partner mapping, mismatch analysis và khác biệt trọng yếu được giải quyết | IC matching reports, reconciliation memo | IC Controller |
| **G06 — Consolidation** | Elimination, COI, reclassifications đúng và blocked | Task Logs, group journal entries, COI details | Consolidation Specialist |
| **G07 — Group validation** | Không còn lỗi critical; warning nằm trong policy được duyệt | Group validation log, exception register | Group Controller |
| **G08 — Report pack** | B/S, P&L, cash flow/note disclosures nhất quán với cùng snapshot | Report IDs, filters, total checks, export hash/version | Reporting Lead |
| **G09 — Approval** | Phê duyệt đúng quyền, không còn thay đổi chưa đánh giá | Sign-off record, approver/date/cut-off, issue list | Group CFO / Delegate |
| **G10 — Release** | Bản cuối được phát hành đúng group, kỳ, currency và quy trình | Final export, publication log/distribution approvals | Authorized Publisher |

Tổ chức có thể cấu hình custom task hoặc kết hợp hệ thống quản lý đóng kỳ để yêu cầu **sign-off**; SAP có khả năng **custom tasks** cho Data/Consolidation Monitor theo phương án triển khai. Một số bước business approval ngoài monitor vẫn cần log độc lập, không mặc định mọi doanh nghiệp đã tích hợp workflow duyệt sẵn.

### Quy tắc ngoại lệ

Một warning nhỏ có thể được cho qua **nếu chính sách đã xác định ngưỡng trọng yếu**, có số tiền, giải thích, ảnh hưởng, người chịu trách nhiệm và người duyệt. **Critical validation error, nguồn CU thiếu, scope sai hoặc loại trừ IC chưa được phân tích** không được tự chuyển thành “warning chấp nhận” bằng cách đổi status. Nếu mở khóa/hủy report snapshot sau sign-off, phải thực hiện quy trình phê duyệt thay đổi và phát hành lại.

## 10. Quy trình thao tác tham chiếu trên SAP Fiori

Tên màn hình sau là **tham chiếu chức năng**, không bảo đảm tất cả đều có trên một release hoặc một role:

| Bước | App / nơi kiểm tra | Hành động và chứng cứ |
|---|---|---|
| 1 | **Set Global Parameters** hoặc bộ lọc ngữ cảnh tương ứng | Chọn version, year/period, CU/group, currency phù hợp |
| 2 | **Data Monitor** | Nhìn task/status từng CU; chỉ mở period/execute task theo quyền |
| 3 | **Task Logs / Task Jobs** | Kiểm tra từng run ID, messages, số dòng và thời gian |
| 4 | **Release Universal Journals** trong Data Monitor / background scheduling | So FI source với kết quả ACDOCU và deltas |
| 5 | **Flexible Upload / GRDC / APIs** theo thiết kế | Đối chiếu source/extracted data, row counts và FS item |
| 6 | **Line Item/Reported Data Validation** | Giải quyết lỗi mapping, partner, balance, log |
| 7 | **Currency Translation / Manual Group Journal Entries** | Chọn phương pháp, nhập/duyệt adjustments và kiểm tra kết quả |
| 8 | **ICMR** và các báo cáo IC được triển khai | Xác nhận khác biệt IC trước loại trừ |
| 9 | **Consolidation Monitor** | Chạy elimination, COI, validation theo group; xem posting/log |
| 10 | **Group Data Analysis / reporting apps / SAC** | So số B/S/P&L và notes; lưu filter và snapshot |
| 11 | **Sign-off / Closing workflow** theo doanh nghiệp | Phê duyệt và khóa báo cáo cuối đúng version/cut-off |

**Không bấm Unblock/Reset/Run in Update khi chưa xác định phạm vi ảnh hưởng.** Tài liệu SAP cho phép **Update Run**, **Test/Simulation/Pre-run** và chạy nền tùy task; một lần chạy test không nhất thiết tạo ra cùng dữ liệu chính thức như update. Ghi loại run vào chứng cứ nghiệm thu.

## 11. Chẩn đoán các lỗi thường gặp

### 11.1. Data Monitor task báo Success nhưng báo cáo thiếu FI document

Kiểm tra **last release timestamp** so posting time; FI document có đúng ledger/period/company code và còn hiệu lực không; G/L mapped đúng FS item chưa; partner/subassignment có hợp lệ không. Nếu tài liệu FI được post sau release, phải xử lý theo **delta + rerun** và downstream dependencies.

### 11.2. Upload từ công ty ngoài SAP có status “Completed” nhưng trial balance lệch

Kiểm tra file version, currency, account mapping, dấu Nợ/Có, skipped rows, rejection detail và chế độ replace/append. Đọc **import log và tổng trong ACDOCU**; không chỉ nhìn số dòng “processed” của job.

### 11.3. Một số ô Data Monitor không chuyển xanh dù task run hết

Theo SAP Help, relevant tasks thường cần được **block** và các predecessor cũng ở trạng thái phù hợp. Kiểm tra task nào chưa bị block, validation còn error không, task nào được phép block mà không chạy. Không đổi cấu hình để giấu task relevant.

### 11.4. IC có chênh lệch dù hai công ty đều báo đã khóa kỳ

Kiểm tra partner CU, đối ứng AR/AP, doanh thu/chi phí, foreign currency, amount/date, unmatched invoices, manual accruals và dữ liệu đưa vào Group Reporting có cùng thời điểm không. Bản FI source có thể khác số ACDOCU nếu vừa có late posting.

### 11.5. Currency Translation xanh nhưng số VND khác mức kế toán mong đợi

So translation method, FS item classification, average/closing/historical rate và effective date, currency unit scaling, group currency/version. Kiểm tra adjustment entries và CTA. Job success chỉ xác nhận thuật toán chạy theo cấu hình, **không khẳng định cấu hình đã đúng chính sách**.

### 11.6. Elimination đã chạy nhưng group balance vẫn có công nợ nội bộ

Kiểm tra trading partner và FS items của hai phía, dữ liệu group currency, elimination method/rule, posting levels và consolidation group scope. Xem task log có thực sự tạo group journal entry cho đúng partner không; không dùng status run để thay báo cáo elimination detail.

### 11.7. COI sai sau mua thêm cổ phần công ty con

Đối chiếu group ownership và effective date, share data, investment/equity balances, non-controlling interests, acquisition movements, consolidation method và task group changes. Nếu ownership/capital đã đổi sau khi task blocked, cần đánh giá unblock/rerun cả COI và validation.

### 11.8. Báo cáo đã sign-off nhưng số thay đổi khi mở lại

Kiểm tra có late FI posting, release mới, upload overwrite, manual group journal, rerun translation/elimination hoặc đổi report filter/group hierarchy không. Khôi phục dấu vết từ **snapshot IDs, run logs và change approvals**; không phát hành “bản mới” dưới cùng nhãn version/cut-off mà không có lịch sử.

## 12. Bộ ca kiểm thử tích hợp (UAT)

| ID | Given — đầu vào | When — hành động | Then — tiêu chí và bằng chứng |
|---|---|---|---|
| **GR-CL-01** | GRP-100, ACT, kỳ 11/2026 có 3 CU | Mở Global Parameters/Data Monitor | Scope **3 CU** đúng, không thiếu/nhầm group |
| **GR-CL-02** | CU-A tích hợp Universal Journal | Chạy Release Universal Journals | ACDOCA→ACDOCU đúng FS item, partner, amount và period |
| **GR-CL-03** | CU-B source có late FI posting **30 triệu** | So source vs last release | Phát hiện ACDOCU thiếu **30 triệu**, không sign-off |
| **GR-CL-04** | CU-B task release đã blocked | Yêu cầu update có approval | Unblock và downstream dependencies được xử lý đúng |
| **GR-CL-05** | CU-B nguồn sau điều chỉnh = **550 triệu** | Re-release và chạy lại validation | Group data CU-B tăng **520→550**, không cộng trùng |
| **GR-CL-06** | CU-C file debit/credit đều **1.200 triệu**; chưa map account 100 triệu | Upload | Lỗi mapping hiện trong log; không báo Ready |
| **GR-CL-07** | Mapping của CU-C đã được duyệt và sửa | Rerun upload đúng chế độ | ACDOCU debit=credit **1.200 triệu**, không duplicate |
| **GR-CL-08** | Có lỗi line-item validation thiếu partner | Chạy validation | Task Error; log xác định document và trường bị thiếu |
| **GR-CL-09** | Đã sửa mapping/partner nhưng task downstream blocked | Rerun các task relevant | Trạng thái được cập nhật đúng dependency, không giữ kết quả cũ |
| **GR-CL-10** | CU-A AR IC 550, CU-B AP IC 520 | Chạy matching | Mismatch **30 triệu**, không tự loại trừ như đã khớp |
| **GR-CL-11** | CU-A/CU-B cùng 550 sau correction | Chạy matching và elimination | Difference **0**, group entries loại trừ AR/AP **550** |
| **GR-CL-12** | IC revenue/expense 550 mỗi phía | Chạy loại trừ | Group reporting loại doanh thu/chi phí nội bộ đúng 550 |
| **GR-CL-13** | CU có FS item doanh thu USD 10.000; tỷ giá bình quân 25.000 | Chạy translation | Kết quả theo policy **250 triệu VND**; không dùng closing rate sai |
| **GR-CL-14** | Có CU mới với ownership hiệu lực trong kỳ | Chạy group/COI tasks | Phương pháp/ownership trong kỳ, NCI và kết quả có thể truy vết |
| **GR-CL-15** | Một task còn error hoặc chưa blocked | Thử chốt giai đoạn/final sign-off | **NO-GO**, log rõ task và người xử lý |
| **GR-CL-16** | Relevant tasks của Data Monitor blocked, group tasks còn mở | Chạy Consolidation Monitor | Không báo Ready cho đến khi elimination/validation và block hoàn tất |
| **GR-CL-17** | Group validation có warning nhưng không có approval | Yêu cầu phát hành | **NO-GO** theo tiêu chí UAT; phải đánh giá materiality/approve |
| **GR-CL-18** | Tất cả gates G01–G09 đạt | Export report package | Report đúng GRP-100/ACT/11-2026/VND, có sign-off và hash/version |
| **GR-CL-19** | Có source FI thay đổi sau sign-off | Thực hiện change control | Unblock/rerun đúng downstream, xác định phải tái duyệt/báo cáo lại |
| **GR-CL-20** | Một task không áp dụng theo scope | Review N/A và task config | Có giải thích và bằng chứng; không coi task ẩn do filter là N/A |

**Bộ chứng cứ của mỗi ca:** group, CU, version, year/period, currency, reporting date; tên/task ID; scheduled/job/run ID, mode update/test; start/end time; status trước/sau; error messages; source/released totals; FS items và partner; posting level/document references; reviewer, ngày duyệt và lý do thay đổi. Chứng cứ phải gắn với **lần chạy cuối thực sự tạo số dùng để phát hành**.

## 13. Bài tập tự kiểm tra

### Phần A — Nhận định trạng thái

Đánh giá **GO/NO-GO** cho từng tình huống độc lập, nêu điều kiện và công việc cần làm:

1. CU-A release/validation đều successful nhưng task validation chưa blocked.
2. CU-B release đã blocked nhưng kế toán vừa post thêm 30 triệu vào FI sau release.
3. CU-C đã upload file thành công theo job nhưng log có 1 dòng G/L chưa map 100 triệu.
4. Các CU đều green, nhưng Consolidation Monitor còn elimination chưa chạy.
5. Mọi task đều blocked, nhưng report pack được xuất từ version **PLAN** thay cho **ACT**.
6. Một custom task sign-off vẫn open vì group controller chưa duyệt.

### Phần B — Tính toán và truy vết

Với dữ kiện mục 7 và 8:

1. Độ lệch phải thu/phải trả nội bộ A–B lúc T0 là bao nhiêu?
2. Sau khi CU-B phát hành lại dữ liệu 30 triệu vào ACDOCU, phải trả nội bộ sẽ bằng bao nhiêu? Có cần cộng tiếp 30 triệu khi chạy elimination không?
3. Hai bút toán elimination minh họa để loại trừ công nợ và doanh thu/chi phí nội bộ 550 triệu là gì? Chúng thuộc FI sổ riêng hay Group Reporting?
4. CU-C trial balance debit 1.200 và credit 1.200 triệu; một dòng debit 100 triệu bị lỗi mapping. Nếu các dòng khác đều được nhận, số debit/credit đã nhận là bao nhiêu? Vì sao không thể phát hành?
5. Một FS item doanh thu 10.000 USD phải dùng tỷ giá 25.000; nếu dùng nhầm 25.300 thì sai bao nhiêu VND?
6. Đã fix dữ liệu ở Data Monitor nhưng chưa rerun elimination và group-level validation. Có thể dùng report pre-run làm final không?

<details>
<summary><strong>Đáp án và diễn giải</strong></summary>

**Phần A**

1. **NO-GO** trong kiểm soát status của bài: success chưa bảo đảm task relevant bị block. Kiểm tra predecessor, rule và **block** khi đủ điều kiện.
2. **NO-GO** vì ACDOCU chưa bao gồm FI document mới. Xin unblock, release delta, rerun các task phụ thuộc và block lại.
3. **NO-GO** vì nguồn chưa map đủ; xác định dòng 100 triệu, sửa mapping được duyệt, import lại không trùng và đối chiếu.
4. **NO-GO** vì group-level elimination/validation chưa hoàn tất; Data Monitor green không thay Consolidation Monitor.
5. **NO-GO** vì sai version; phải xuất theo ACT cùng kỳ và filters được duyệt.
6. **NO-GO** đến khi sign-off đúng thẩm quyền được phê duyệt, dù các automatic tasks đều xanh.

**Phần B**

1. **550 − 520 = 30 triệu VND**.
2. **520 + 30 = 550 triệu VND** sau lần release delta xử lý đúng. Không cộng lần nữa ở elimination; task release xử lý các thay đổi và phải kiểm soát tránh duplicate.
3. **Nợ phải trả IC 550 / Có phải thu IC 550** và **Nợ doanh thu IC 550 / Có chi phí IC 550** ở lớp **Group Reporting/ACDOCU**, không sửa trực tiếp FI sổ riêng chỉ để hợp nhất.
4. Nếu 100 triệu nằm bên Nợ và bị loại, số nhận **Nợ 1.100 triệu, Có 1.200 triệu**, chênh 100 triệu; kết quả không đạt dữ liệu nguồn 1.200/1.200 và phải có log giải thích.
5. Đúng: **250.000.000 VND**. Sai: **253.000.000 VND**. Lệch **+3.000.000 VND**.
6. **Không.** Pre-run dùng để nhận diện vấn đề. Cần chạy chính thức các task bị ảnh hưởng, xem logs, group validation và khóa rồi mới chốt report.

</details>

## 14. Checklist điều hành trước khi phát hành báo cáo

Người có trách nhiệm **phát hành báo cáo hợp nhất** chỉ ký xác nhận khi toàn bộ các mục sau đã được kiểm:

- [ ] Đã chốt **consolidation group, units, version, period/year, hierarchy, effective date, method và group currency** theo bản phê duyệt.
- [ ] Từng CU đã hoàn thành local close hoặc nộp trial balance có sign-off; dữ liệu nhận vào ACDOCU khớp nguồn theo policy.
- [ ] Tất cả release từ ACDOCA và upload từ nguồn ngoài có log rõ ràng, không còn lỗi mapping, partner, rejected records hoặc double load chưa xử lý.
- [ ] Net income, line-item/reported validation, manual postings, currency translation và standardized validation **đạt và blocked** khi relevant.
- [ ] IC matching đã được đối chiếu theo partner, currency và cut-off; khác biệt trọng yếu được sửa hoặc có phê duyệt ngoại lệ phù hợp.
- [ ] Consolidation Monitor đã xử lý elimination, COI và các automatic/group postings cần thiết; kết quả và status group đạt.
- [ ] Group-level validation không có lỗi critical, mọi warning trọng yếu có giải trình và owner.
- [ ] Không có FI late posting, upload mới hoặc group structure change sau **last successful release/consolidation** mà chưa được đánh giá.
- [ ] Report B/S, P&L, cash flow/notes và reconciliation packs được trích từ **cùng snapshot/version**, không trộn pre-run và final.
- [ ] Có log **unblock/re-run/re-block** cho mọi thay đổi sau lần chốt đầu, kèm người cho phép và lý do.
- [ ] Người soát xét và cấp phê duyệt đã ký, bản phát hành có **report ID/version, thời điểm xuất, group, kỳ, currency, nguồn và danh sách nơi nhận** theo chính sách tổ chức.

**Điểm dừng bắt buộc:** Nếu task trạng thái Error/Open, dữ liệu chưa đủ, group validation lỗi, số IC chưa được giải trình, hoặc thiếu sign-off, kết luận kiểm thử là **NO-GO** cho bản báo cáo cuối. Không thay status bằng thao tác thủ công để hợp thức hóa bộ số thiếu dữ liệu.

## 15. Phân biệt các lỗi nhận thức phổ biến

- **“FI close xong nghĩa là Group Reporting xong.”** Sai: FI trên ACDOCA còn phải được release/đối chiếu ở ACDOCU cùng group version.
- **“Mọi dòng xanh trên Data Monitor nghĩa là đã phát hành được.”** Sai: vẫn cần Consolidation Monitor, group validation và business approval.
- **“Task blocked là bị lỗi.”** Sai trong ngữ cảnh monitor: blocked thường là đã **khóa** task theo trình tự sau kiểm tra; error có trạng thái/thông điệp riêng.
- **“Run Successful chắc chắn đúng kế toán.”** Sai: job có thể dùng mapping, rate hoặc scope sai mà vẫn chạy về mặt kỹ thuật.
- **“Upload thành công là số tiền vào đủ.”** Sai: kiểm tra row rejection, dấu, đơn vị tiền, FS mapping và tổng được chấp nhận.
- **“Matching IC xong là elimination đã ghi.”** Sai: matching phát hiện sai khác; elimination là bước hợp nhất có rule và posting riêng.
- **“Đã blocked thì source không thay đổi được nữa.”** Sai: kế toán nguồn hoặc cấu trúc master có thể đổi ngoài phạm vi monitor; cần giám sát late postings và quy trình rerun.
- **“Chỉ cần so group total cuối kỳ.”** Chưa đủ: thiếu một CU có thể bị bù bằng lỗi đơn vị khác; kiểm chứng phải đến CU, FS item, partner và posting level.

## 16. Tài liệu SAP tham khảo

Các liên kết dưới đây dẫn tới **SAP Help** và **SAP Learning** cho Group Reporting; khi sử dụng, chọn tài liệu đúng release/edition và cách tổ chức đã triển khai:

1. [SAP Help — Data Monitor, Group Reporting (S/4HANA on-premise 2025 FPS01)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7f023b8f3d00435b8973c5ba49b46e9f.html): danh sách task Best Practices, block/unblock, trạng thái hoàn tất và dependency.
2. [SAP Help — Consolidation Monitor, Group Reporting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/4cd20a30dd35426a9a15e3e91d61acc4.html): hợp nhất theo group, khuyến nghị chốt Data Monitor trước final consolidation.
3. [SAP Help — Consolidation Monitor (New Version), Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/44c527d5f1914a31ae886e5fd4634c68.html): Fiori app F7271, full consolidation và Task Jobs/Logs.
4. [SAP Learning — Understanding the Key Concepts in Group Reporting](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/understanding-the-key-concepts-in-group-reporting_a5cd79f2-75e8-4f08-ac5d-d7c34ff7894f): data collection/monitor và consolidation monitor theo các cấp.
5. [SAP Learning — Describing the Consolidation Process in Group Reporting](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/describing-the-consolidation-process-in-group-reporting_bf5a971f-3b17-4c5a-a863-ad8c9f1541b4): data acquisition → preparation → reconciliation → consolidation → validation → reporting.
6. [SAP Learning — Integrating Data from SAP S/4HANA](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/integrating-data-from-sap-s-4hana_c45f7968-9bba-4a5e-93bb-4c049d9634d3): ACDOCA → ACDOCU, delta release, FS item mapping và xử lý missing trading partner.
7. [SAP Learning — Acquiring Data](https://learning.sap.com/courses/explaining-basic-concepts-group-reporting/acquiring-data_f21381de-f52d-4154-9ff0-8a5a289bbf30): Universal Journal, upload nguồn ngoài, GRDC, data mapping và status sau nhập.
8. [SAP Learning — Explaining the Consolidation Process Steps](https://learning.sap.com/courses/outlining-consolidation-with-group-reporting/explaining-the-consolidation-process-steps_a541a961-9770-4d51-8c9f-8831f2a5bd08): intercompany elimination và consolidation of investments.
9. [SAP Help — Custom Tasks in Data and Consolidation Monitor](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/3696f025d2b54f61a083286d5ad7cf5b.html): khả năng cấu hình custom task/sign-off theo nhu cầu doanh nghiệp.
10. [SAP Learning — Reporting Solutions for Group Reporting](https://learning.sap.com/courses/applying-business-processes-in-enterprise-performance-management/describing-the-available-reporting-solutions-for-group-reporting_a2393434-f33f-4d54-adc6-a357e0e79905): báo cáo và phân tích sau khi hoàn tất hợp nhất.

> **Lưu ý triển khai:** Không mặc định mọi task ID, màn hình, màu trạng thái hay tổ hợp posting level đều giống nhau giữa SAP S/4HANA Cloud Public Edition, Private Edition và on-premise. Chỉ dùng ví dụ trên làm hướng dẫn nghiệp vụ và UAT; **kết quả phát hành thật phải dựa trên cấu hình hiện hành, log hệ thống, số liệu kế toán đã chốt và phê duyệt nội bộ**.
