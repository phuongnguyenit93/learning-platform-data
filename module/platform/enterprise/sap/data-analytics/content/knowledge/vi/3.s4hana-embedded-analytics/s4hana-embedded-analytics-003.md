# Kiểm tra nguồn dữ liệu và phạm vi số liệu của báo cáo chuẩn

> Một báo cáo chuẩn chỉ có thể được đối chiếu khi biết nó lấy dữ liệu nào, tính ở cấp nào và người đang chạy được phép thấy phạm vi nào. Tổng tiền bằng nhau là một bằng chứng cần, nhưng chưa chứng minh đúng nguồn, đủ chứng từ, đúng kỳ hay đúng quyền.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập hồ sơ nối ứng dụng chuẩn với query, nguồn cung cấp dữ liệu và tài liệu đúng edition/release.
- Phân biệt tập dữ liệu nguồn với tập thực sự đi vào một ô số sau tham số, bộ lọc, công thức và quyền.
- Thiết kế đối chiếu theo khóa chứng từ, công ty, kỳ và loại tiền mà không nhầm dòng tổng hợp với dòng hạch toán.
- Giải thích một chênh lệch do phạm vi, một tổng đúng do các sai lệch bù nhau và một kết quả thay đổi do dữ liệu đến sau bản chốt.
- Bàn giao bằng chứng đủ để người khác chạy lại và biết phần nào chưa được xác minh trên hệ thống.

## 1. “Chuẩn SAP” không đồng nghĩa “đúng mọi yêu cầu”

Một báo cáo được SAP cung cấp vẫn phục vụ một mục đích xác định. Hai ứng dụng cùng có chữ “Journal Entry”, hai query có nhiều trường giống nhau hoặc hai màn hình đều hiển thị một tài khoản không nhất thiết chọn cùng tập dữ liệu.

Cần tách ba câu hỏi:

| Câu hỏi | Bằng chứng phù hợp | Điều chưa được chứng minh |
|---|---|---|
| Đây có đúng ứng dụng dự kiến không? | App ID, edition/release, mục đích và tài liệu của đúng phiên bản | Các ô số đã khớp nghiệp vụ của đơn vị |
| Đây có đúng nguồn phục vụ báo cáo không? | Liên kết app → query/service → provider, trường và công thức được kiểm tra | Mọi dữ liệu của provider đều lọt vào kết quả |
| Kết quả của lần chạy có đúng phạm vi không? | Tham số thực tế, bộ lọc, quyền, mốc dữ liệu, đối chiếu khóa và số tiền | Một lần chạy khác, người khác hay phiên bản khác cũng đúng |

Ví dụ, yêu cầu “doanh thu tháng 11” phải chỉ rõ là doanh số theo ngày hóa đơn hay phát sinh kế toán trên tài khoản doanh thu theo ngày hạch toán. Không chọn một trong hai rồi sửa dấu hoặc đổi tên cột để coi như cùng chỉ tiêu.

**Sản phẩm cần bàn giao trong bài** là hồ sơ kiểm tra nguồn/phạm vi cho một báo cáo chuẩn: danh tính kỹ thuật, hợp đồng chọn dữ liệu, bộ kiểm thử nhỏ, bảng đối chiếu và kết luận có giới hạn. Đây không phải yêu cầu sửa báo cáo chuẩn, cấp thêm quyền, truy cập trực tiếp cơ sở dữ liệu hoặc xây query mới.

## 2. Tìm nguồn thực tế theo đúng đường tiêu thụ

### 2.1. Bắt đầu ở ứng dụng, không đoán từ tên bảng

Ghi lại tối thiểu:

1. Hệ thống hoặc tenant logic và môi trường kiểm thử.
2. Edition, release và phiên bản ứng dụng; phân biệt app cũ với app thay thế.
3. App ID và tên đang hiển thị, không chỉ tên tile do người dùng tự đặt.
4. Query, service hoặc loại nguồn thực tế nếu công cụ và quyền cho phép quan sát.
5. Provider, trường số tiền và chiều phân tích có liên quan.
6. Các mở rộng của khách hàng, biến thể ứng dụng hoặc cột tính thêm ảnh hưởng tới kết quả.

Không mặc định rằng mọi báo cáo Fiori đều là một analytical query CDS. Có ứng dụng danh sách, multidimensional report, KPI hoặc nội dung nhúng qua cơ chế khác. Cần xác định loại ứng dụng rồi mới dùng công cụ phù hợp.

[Query Browser](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/working-with-the-query-browser_e4946dd7-873e-42c8-a07a-59520a672545) giúp tìm và chạy analytical query mà người dùng có quyền truy cập; metadata có thể bao gồm trường, tham số, bộ lọc và phép tính. Tài liệu SAP cũng lưu ý công cụ này không cho thấy đầy đủ bảng nguồn hay các view bên dưới; không dùng một kết quả tìm kiếm Query Browser làm bằng chứng toàn bộ lineage.

### 2.2. Dùng View Browser để tìm hiểu mô hình, trong phạm vi được phép

Với hệ thống và role hỗ trợ, key user có thể dùng [View Browser](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html) để kiểm tra loại view, dimensions/measures, annotations và supported capabilities. Tên trường phải được nối với ý nghĩa và cấp chi tiết, không chỉ sao chép danh sách.

Một hồ sơ nguồn có thể ghi:

| Cạnh cần chứng minh | Câu hỏi phải trả lời | Cách ghi khi thiếu quyền |
|---|---|---|
| App → đối tượng phân tích | App này đang tiêu thụ đối tượng nào ở phiên bản đang kiểm tra? | “Chưa xác minh; chờ key user xác nhận”, không điền từ trí nhớ |
| Query → provider | Provider có grain, khóa và measure gì? | Ghi tài liệu/version tham chiếu và phần còn cần xác nhận |
| Provider → đối tượng nghiệp vụ | Dòng này đại diện posting, hóa đơn, item hay số dư? | Yêu cầu chủ nguồn giải thích đúng đối tượng, không tự chọn bảng thay thế |
| Trường → ô số | Có restricted measure, công thức, đổi dấu hoặc quy đổi tiền không? | Không nghiệm thu ô số chỉ dựa vào nhãn hiển thị |

Một association tới master data không có nghĩa mọi bản ghi của master đều là fact của báo cáo. Một view nhìn thấy được cũng không tự chứng minh có quyền khai thác dữ liệu, được dùng làm API, hỗ trợ extraction hoặc phù hợp để tích hợp ra ngoài.

Không suy rằng “nguồn là Universal Journal” thì có thể lấy toàn bộ bản ghi ACDOCA làm tập tham chiếu cho mọi báo cáo tài chính. Báo cáo có thể có logic nghiệp vụ, dòng kỹ thuật, restriction và phép tổng hợp riêng; việc truy cập bảng cũng phụ thuộc mô hình triển khai và quyền được cấp.

### 2.3. Một tên sản phẩm qua nhiều release có thể mang nguồn khác nhau

Tài liệu [Journal Entry Analyzer (New Version) cho Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/0abca34515924eb7b01ead137d066bf3.html) mô tả nguồn `C_GLAccountLineItemQuery` và `I_JournalEntryAnalyzerCube`. Trong khi đó tài liệu [CDS Journal Entry Analyzer phiên bản 2023](https://help.sap.com/docs/PRODUCT_ID/ee6ff9b281d8448f96b4fe6c89f2bdc8/e1810fc8c2864e8181bb916b6a0b77d9.html?locale=en-US&state=PRODUCTION&version=2023.latest) nêu `C_GLLineItemsQ0001` dựa trên `I_GLAccountLineItemCube`, bao gồm cả balance carryforward.

Hai mô tả này là **bằng chứng phải chọn đúng phiên bản**, không phải danh sách tên để thay thế lẫn nhau. Không gán nguồn 2023 cho app mới chỉ vì cùng chữ “Journal Entry Analyzer”. Với hệ thống thật, lưu liên kết tài liệu, release đang chọn, tên kỹ thuật quan sát được và người xác nhận; điểm nào chưa khớp phải để mở.

## 3. Tập dữ liệu hiệu lực có nhiều lớp thu hẹp

Có thể dùng mô hình tư duy sau, không coi đây là mô tả nội bộ bắt buộc của mọi app:

```mermaid
flowchart TD
    A["Danh tính app và release đã xác minh"] --> B["Query hoặc service thực tế"]
    B --> C["Provider và ngữ nghĩa nguồn"]
    C --> D["Restriction và tham số của mô hình"]
    D --> E["Biến thể và bộ lọc lần chạy"]
    E --> F["Phạm vi dữ liệu theo người dùng"]
    F --> G["Phép tính và quy đổi của measure"]
    G --> H["Tổng hợp theo chiều đang hiển thị"]
    H --> I["Ô số hoặc dòng trên báo cáo"]
    I --> J["Đối chiếu và kết luận có bằng chứng"]
```

### 3.1. Tách điều kiện chọn và điều kiện trình bày

| Lớp | Ví dụ phải kiểm tra | Rủi ro nếu bỏ qua |
|---|---|---|
| Ngữ nghĩa nguồn | Posted journal entry thay vì billing document; general ledger view thay vì entry view | So hai đối tượng khác nhau |
| Restriction trong model/query | Nhóm tài khoản, actual/plan, measure bị giới hạn | Tưởng filter bar trống nghĩa là không có giới hạn |
| Tham số | Ledger, năm tài chính, ngày tham chiếu hoặc loại tiền | Tính lại với một giá trị khác mà không nhận ra |
| Biến thể/filter lần chạy | Company code, posting date, trạng thái, profit center | Variant cá nhân âm thầm loại dữ liệu |
| Quyền | Người dùng chỉ được một công ty hoặc một tổ hợp tổ chức | So bản của admin với người nghiệp vụ |
| Drill và công thức | Group theo công ty; restricted measure; dấu kế toán hay dấu kinh doanh | So số không cùng nghĩa hoặc đếm sai grain |
| Trình bày/xuất file | Đơn vị nghìn/triệu, làm tròn, cột ẩn, giới hạn hoặc phạm vi export | Dùng file xem nhanh như toàn bộ dữ liệu nguồn |

Một bộ lọc ở bảng kết quả có thể ảnh hưởng khác với tham số nguồn. Tác động cụ thể phụ thuộc ứng dụng; phải kiểm tra chức năng và lần chạy thật, không suy từ vị trí ô nhập trên màn hình.

### 3.2. Ghi lại giá trị thực, không chỉ tên variant

Variant `Tháng trước` được mở ngày 3/12 và ngày 3/1 có thể giải ra hai khoảng thời gian khác nhau. Hồ sơ tái lập cần khoảng ngày hoặc kỳ **đã giải tại lần chạy**, tên variant và người sở hữu nếu liên quan.

Ghi cả các giá trị có vẻ “mặc định”: ledger, account range, actual/plan, currency role, display currency, key date, hierarchy và ngày hiệu lực. Nếu một tham số không tồn tại trong app đang xét thì ghi “không áp dụng”, không tự tạo tham số để giống mẫu.

Ngày tham chiếu dùng cho master data có thể phục vụ thuộc tính/hierarchy theo thời gian. Nó không mặc nhiên là ngày hạch toán, ngày chốt quyền hoặc một snapshot lịch sử có thể tái hiện toàn bộ dữ liệu từng biết ở quá khứ.

### 3.3. Phạm vi được phép là một phần của kết quả

Phân biệt:

- Quyền mở tile hoặc chạy app.
- Quyền xem dữ liệu của query/service.
- Quyền điều hướng tới chứng từ hoặc ứng dụng nguồn.
- Quyền xuất dữ liệu, nếu hành vi này có chính sách riêng.

Tài liệu SAP cho query Journal Entry Analyzer 2023 nêu các phạm vi như ledger, company code, financial account type và segment trong điều kiện sử dụng. Đây là ví dụ cho query đó, không phải tuyên bố mọi app dùng cùng một tổ hợp authorization object.

Một người nhìn thấy tile nhưng không có dữ liệu không đủ để kết luận “công ty không phát sinh”. Cần tách kết quả rỗng do quyền, lỗi truy vấn, dữ liệu chưa có và giá trị thực bằng không. Không yêu cầu admin xuất toàn bộ dữ liệu rồi chia sẻ cho người chỉ được một công ty để “so cho nhanh”.

## 4. Chọn thước đo đối chiếu đúng bản chất

### 4.1. Dòng của lưới không phải số chứng từ

Một lưới có hai dòng theo company code có thể tổng hợp sáu dòng hạch toán. Một chứng từ có thể có nhiều dòng tài khoản, ledger hoặc currency measures. Cần xác định rõ:

- Grain của tập nguồn tham chiếu.
- Khóa nguồn có đủ hệ thống, ledger và định danh nghiệp vụ cần thiết hay chưa.
- Grain thực sự của kết quả query/app.
- Có đường được phép để kiểm tra chi tiết và liên kết với khóa nguồn không.

Nếu app chỉ cho kết quả tổng hợp, không được dùng số dòng của file export làm số khóa hạch toán. Tạo bằng chứng khóa ở đường chi tiết phù hợp, hoặc kết luận phần kiểm tra đủ khóa vẫn chưa hoàn thành.

### 4.2. Phát sinh trong kỳ khác số dư cuối kỳ

Một tình huống độc lập: số dư đầu kỳ của một tài khoản là 300, phát sinh thuần trong kỳ +50 và số dư cuối kỳ 350. Một danh sách phát sinh trả +50 không bị thiếu 300 chỉ vì một báo cáo số dư trả 350.

Tài liệu [Display Line Items in General Ledger, F2217](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html) ghi ứng dụng không hiển thị các dòng balance carryforward kỹ thuật. Vì thế, điều hướng từ báo cáo có carryforward sang danh sách này không tự tạo một phép so số dư trực tiếp. Phải biết hai đầu đang kiểm tra số dư, biến động hay tập posting chi tiết.

Không sửa bộ lọc để ép hai số khớp khi hai hợp đồng vẫn khác nhau. Cũng không cộng số dư cuối ba tháng để gọi là doanh thu quý.

### 4.3. Số tiền phải đi cùng loại tiền, dấu và đơn vị

Đối chiếu cùng measure hoặc có bảng chuyển nghĩa rõ ràng:

- Amount in transaction currency không đồng nghĩa amount in company code currency.
- Một display currency có thể qua quy đổi; phải biết thiết lập quy đổi có liên quan.
- Tổng tài khoản doanh thu theo dấu kế toán có thể âm, còn chỉ tiêu doanh thu kinh doanh chọn chiều dương; không `ABS()` mọi dòng.
- Tổng hiển thị theo triệu đã làm tròn không thay thế phép tính ở độ chính xác nguồn.

F2217 hỗ trợ trình bày số tiền trong display currency. Không lấy tính năng đó làm bằng chứng các công ty khác tiền tệ có thể cộng thẳng số gốc, hoặc một quy đổi mặc định đáp ứng đúng chính sách quản trị của đơn vị.

## 5. Sản phẩm mẫu: hồ sơ kiểm tra báo cáo phát sinh doanh thu

### 5.1. Hợp đồng và mốc của tình huống

Toàn bộ tenant, mã nội bộ, chứng từ và số liệu dưới đây là **giả lập cho học tập**, không phải kết quả đo trên hệ thống thật. Tài liệu sản phẩm ở mục 2 chỉ giúp đặt câu hỏi kiểm tra, không xác nhận một app cụ thể đã được cấu hình trong tenant của người học.

Nhóm kế toán muốn dùng một báo cáo chuẩn phân tích journal entries để kiểm tra **phát sinh kế toán trên nhóm tài khoản doanh thu trong tháng 11/2026**. Không kiểm tra doanh số billing hoặc tiền đã thu.

| Thuộc tính | Quyết định của case |
|---|---|
| Bộ dữ liệu | `FIX-EMB03-v1`, chốt thông tin lúc 08:00 ngày 03/12/2026, giờ Việt Nam |
| Môi trường | Tenant logic `EDU-S4`; app/query thực tế phải được key user xác nhận trước kiểm thử |
| Ledger | `0L` duy nhất |
| Company code | `VN10`, `VN20` |
| Kỳ | Posting date từ 01/11 đến 30/11/2026; fiscal calendar giả định trùng năm dương lịch |
| Đối tượng | Dòng hạch toán đã posted, trên tài khoản minh họa `REV-01` |
| Amount chuẩn để so | Company code currency amount; trong fixture cả hai công ty đều là VND |
| Quy tắc dấu | Debit dương, credit âm; revenue kinh doanh của case = − tổng signed amount trên `REV-01` |
| Điều chỉnh/đảo | Giữ các posting hợp lệ trong kỳ với dấu thật, không tự loại cặp gốc–đảo |
| Tổng hợp | Theo công ty trước, sau đó toàn phạm vi được phép |
| Quyền | So nguồn và đích dưới cùng phạm vi tài khoản thử; không lấy bản admin làm bản của người chỉ được VN10 |
| Phạm vi kết luận | Phát sinh trong kỳ của fixture v1, không phải số dư, dữ liệu lịch sử bất biến hay số đã kiểm toán |

Dấu âm/dương ở đây là hợp đồng của fixture. Khi triển khai phải kiểm tra amount field và convention của nguồn thật; không suy mọi API SAP trả dấu theo cùng cách.

### 5.2. Tập posting ứng viên và quyết định chọn

Đơn vị số tiền trong bảng: **triệu VND**, signed amount theo hợp đồng trên. Mỗi nhãn R đại diện một dòng posting có khóa đầy đủ trong fixture; nhãn rút gọn không thay thế khóa thật khi truy nguồn.

| Dòng | Công ty | Ledger | Posting date | Tài khoản | Signed amount | Ngữ cảnh | Vào báo cáo? |
|---|---|---|---|---|---:|---|---|
| R1 | VN10 | 0L | 03/11/2026 | REV-01 | −100 | Hạch toán gốc | Có |
| R2 | VN10 | 0L | 08/11/2026 | REV-01 | −40 | Hạch toán hợp lệ khác | Có |
| R3 | VN10 | 0L | 12/11/2026 | REV-01 | +20 | Ghi giảm doanh thu | Có |
| R4 | VN20 | 0L | 06/11/2026 | REV-01 | −80 | Hạch toán gốc sẽ bị đảo | Có |
| R5 | VN20 | 0L | 19/11/2026 | REV-01 | +80 | Đảo của R4 | Có |
| R6 | VN20 | 0L | 20/11/2026 | REV-01 | −75 | Hạch toán thay thế | Có |
| R7 | VN20 | 0L | 02/12/2026 | REV-01 | +15 | Ghi giảm tháng 12 | Không: khác posting period |
| R8 | VN10 | 2L | 10/11/2026 | REV-01 | −10 | Posting thuộc ledger khác | Không: ledger khác |
| R9 | VN30 | 0L | 11/11/2026 | REV-01 | −30 | Công ty ngoài hợp đồng | Không: ngoài công ty |
| R10 | VN10 | 0L | 31/10/2026 | REV-01 | −25 | Posting tháng 10 | Không: khác khoảng ngày |
| R11 | VN10 | 0L | 03/11/2026 | AR-01 | +100 | Dòng phải thu của nghiệp vụ R1 | Không: không phải nhóm tài khoản |

Sáu khóa nguồn cần có ở phạm vi U-AB được xác định cụ thể như sau. Các giá trị journal entry và item là mã giả lập; khóa đi cùng hệ thống, ledger, công ty và năm, không chỉ số chứng từ:

| Dòng | Source system | Ledger | Company code | Fiscal year | Journal entry | Ledger item |
|---|---|---|---|---|---|---|
| R1 | EDU-S4 | 0L | VN10 | 2026 | JE100 | 001 |
| R2 | EDU-S4 | 0L | VN10 | 2026 | JE101 | 001 |
| R3 | EDU-S4 | 0L | VN10 | 2026 | JE102 | 001 |
| R4 | EDU-S4 | 0L | VN20 | 2026 | JE200 | 001 |
| R5 | EDU-S4 | 0L | VN20 | 2026 | JE201 | 001 |
| R6 | EDU-S4 | 0L | VN20 | 2026 | JE202 | 001 |

Trong fixture, R5 có quan hệ đảo R4. Dòng R11 dùng cùng journal entry JE100 với R1 nhưng ledger item 002; nó không được ghép hoặc cộng nhầm như một dòng doanh thu thứ hai. Quan hệ này phục vụ truy vết, không thay khóa fact hoặc điều kiện chọn tài khoản.

Hai hồ sơ khác được kiểm tra ở worklist nghiệp vụ nhưng **không có dòng posted trong tập trên**: một parked document 12 triệu và một billing draft 50 triệu. Không gán cho chúng ledger item giả rồi cộng vào báo cáo phát sinh đã posted.

Bảng ứng viên thể hiện dữ kiện của fixture, không khẳng định một query bất kỳ của SAP cho phép trả đồng thời mọi dòng hoặc mọi trạng thái trong bảng.

### 5.3. Bảng kiểm soát mong đợi

```text
VN10 signed amount = −100 − 40 + 20 = −120
VN20 signed amount = −80 + 80 − 75 = −75
Toàn phạm vi        = −120 − 75 = −195 triệu VND

Revenue kinh doanh theo hợp đồng:
VN10 = 120; VN20 = 75; toàn phạm vi = 195 triệu VND
Số dòng hợp lệ = 6; số khóa posting phân biệt = 6
```

| Đối chiếu | Tập nguồn đã khoanh phạm vi | Kết quả chuẩn cần chứng minh | Điều kiện đạt |
|---|---:|---:|---|
| VN10 | 3 khóa, signed −120 | Signed −120 | Đúng loại tiền, dấu, scope và khóa |
| VN20 | 3 khóa, signed −75 | Signed −75 | Giữ cả R4/R5 và R6 |
| Toàn phạm vi | 6 khóa, signed −195 | Signed −195 | Không chỉ so tổng đã làm tròn |
| Trình bày kinh doanh riêng | Revenue +195 | Chỉ so nếu cùng phép đổi dấu | Không coi raw signed −195 là lỗi |
| Dòng bị loại | R7–R11 theo lý do đã nêu | Không đóng góp measure đang kiểm tra | Có bằng chứng restriction/filter/role đúng |

Nếu app đang hiển thị hai dòng tổng hợp theo công ty, số dòng grid là 2, không phải 6. Bằng chứng sáu khóa đến từ nguồn chi tiết/đường drill được phép; không sửa grain của query chỉ để có một số đếm dễ nhìn.

### 5.4. Hai trường hợp tổng đúng nhưng chưa đạt

**Mất cặp bù trừ:** một bản đối chiếu loại cả R4 và R5 rồi chỉ giữ R6 cho VN20. Tổng vẫn −75 vì `−80 + 80 = 0`; toàn phạm vi vẫn −195. Tuy vậy chỉ còn bốn khóa thay vì sáu. Với hợp đồng phát sinh đã chọn, hồ sơ chưa chứng minh đầy đủ dòng và không đủ truy vết cặp đảo.

**Sai phân bổ bù nhau:** một kết quả báo VN10 = −100 và VN20 = −95 cũng có tổng −195. Nó không đạt bảng công ty −120/−75. Cần điều tra điều kiện ghép master, dimension mapping, filter hay quyền; không duyệt chỉ vì grand total đúng.

Ba quyết định thiết kế của case:

1. **So theo công ty trước khi so tổng:** phát hiện lỗi chuyển phân bổ mà tổng doanh nghiệp che mất.
2. **Giữ khóa và quan hệ đảo ở bằng chứng chi tiết:** kiểm tra đủ phát sinh ngay cả khi một cặp có net bằng không.
3. **Tách số signed của nguồn khỏi nhãn revenue:** khoanh lỗi dấu hoặc presentation mà không sửa tùy tiện số kế toán.

### 5.5. Phạm vi người dùng và dữ liệu đến sau bản chốt

Ma trận sau là yêu cầu của case, phải ánh xạ và thử trong hệ thống thật. Tên tài khoản là nhãn kiểm thử, không phải role chuẩn SAP:

| Tài khoản thử | Phạm vi dữ liệu được duyệt | Kỳ vọng cho fixture v1 |
|---|---|---|
| U-A | VN10 | Signed −120; 3 khóa nếu được phép drill; không lộ tổng −195 |
| U-B | VN20 | Signed −75; 3 khóa nếu được phép drill |
| U-AB | VN10 và VN20 | −120/−75, tổng −195; 6 khóa nếu được phép drill |
| U-0 | Không có quyền dữ liệu của fixture | Bị từ chối hoặc kết quả không có dữ liệu theo chính sách đã xác nhận; không lộ chi tiết hoặc tổng |

Không chấp nhận một kết quả 0 không có giải thích cho U-0 như bằng chứng công ty không phát sinh. Cũng phải thử điều hướng và export nếu các chức năng đó thuộc phạm vi sử dụng.

Ngày 04/12 xuất hiện thêm R12: VN10, 0L, posting date 30/11, `REV-01`, signed −10 triệu. Nếu chạy trên trạng thái hiện hành đã có R12, kết quả tháng 11 thành VN10 −130, VN20 −75, tổng −205; sáu khóa thành bảy. Bản công bố v1 vẫn giữ số −195 kèm cutoff cũ; có thể lập v2 với −205 và giải thích chênh −10.

Không gọi đây là lỗi app chỉ vì hai lần chạy khác mốc dữ liệu. Một key date cho thuộc tính không tự loại posting được nhập sau cutoff. Nếu cần tái hiện “đã biết gì tại 08:00 ngày 03/12”, phải có bằng chứng/bản chốt thích hợp; query trạng thái hiện tại có thể không cung cấp lịch sử đó.

### 5.6. Mẫu biên bản nguồn/phạm vi đã điền

```yaml
record_id: EMB03-FIX-v1
business_question: Phat sinh posted tren REV-01 thang 11/2026
fixture_version: FIX-EMB03-v1
cutoff: 2026-12-03T08:00:00+07:00
source_identity:
  logical_system: EDU-S4
  edition_release: Can doi chieu dung tai lieu va tenant truoc khi thu
  standard_app_id: Chua xac nhan tren tenant
  consumed_query_service: Chua xac nhan tren tenant
  provider: Chua xac nhan tren tenant
selection:
  ledger: 0L
  companies: [VN10, VN20]
  account: REV-01
  posting_date_from: 2026-11-01
  posting_date_to: 2026-11-30
  object_scope: posted_journal_items
amount_contract:
  currency_role: company_code_currency
  currency_in_fixture: VND
  canonical_sign: debit_positive_credit_negative
  comparison_measure: signed_amount
  business_revenue: minus_signed_amount_on_REV_01
expected_for_U_AB:
  company_VN10: -120000000
  company_VN20: -75000000
  total: -195000000
  distinct_posting_keys: 6
acceptance_state: MATH_FIXTURE_VERIFIED_TENANT_EXECUTION_PENDING
owners:
  business: Ke toan xac nhan pham vi va dau
  source: Key user xac nhan doi tuong va grain
  security: Nhom phan quyen xac nhan ma tran tai khoan thu
```

Mẫu này hoàn chỉnh cho tính toán và phạm vi của fixture nhưng **chưa phải biên bản nghiệm thu tenant**. Các trường chưa quan sát được được ghi rõ thay vì bịa tên kỹ thuật; khi chạy thật, bổ sung giá trị, thời điểm, bằng chứng và người xác nhận rồi mới đổi trạng thái kết luận.

## 6. Cách tổ chức bằng chứng để chạy lại

### 6.1. Trình tự kiểm tra có thể tái lập

1. Chọn tài liệu/app đúng edition và release; xác minh đối tượng kỹ thuật với người có quyền.
2. Đọc ngữ nghĩa measure, grain, tham số và restriction; ghi các giả định chưa giải quyết.
3. Chọn fixture hoặc phạm vi kiểm thử được phép, có ca dương/âm, đảo và ngoài phạm vi.
4. Giải các giá trị mặc định/variant thành giá trị thực; ghi thời điểm, người dùng, role scope được duyệt.
5. Chạy app và lấy bằng chứng ở mức tổng hợp lẫn chi tiết mà người thử được phép xem.
6. Đối chiếu theo công ty/kỳ/tiền tệ; kiểm tra đủ khóa ở grain phù hợp, không chỉ số tổng.
7. Thử tài khoản giới hạn và các dòng phải bị loại; ghi cả hành vi không có quyền.
8. Lưu kết luận: đã đạt, chưa đạt, hay chưa có bằng chứng. Không ghi “đạt có điều kiện” nếu điều kiện còn bỏ ngỏ chính là phạm vi dữ liệu cốt lõi.

Bằng chứng có thể là giá trị selection, kết quả query được phép, danh sách khóa đã che thông tin không cần thiết và biên bản so số. Không phát tán chứng từ thật, thông tin cá nhân hoặc số tiền ngoài phạm vi người nhận chỉ để làm một ví dụ dễ hiểu.

### 6.2. SQL minh họa cho fixture, không phải lệnh đọc bảng SAP

Giả sử `fixture_posted_line` là quan hệ học tập của các dòng R1–R11 với cột như dưới. Mỗi khóa `source_system, ledger, company_code, fiscal_year, journal_entry, ledger_line_item` là duy nhất. Đây không phải CDS/entity thực để sao chép vào tenant:

```sql
WITH scope AS (
    SELECT source_system, ledger, company_code, fiscal_year,
           journal_entry, ledger_line_item, signed_amount,
           company_code_currency
    FROM fixture_posted_line
    WHERE ledger = '0L'
      AND company_code IN ('VN10', 'VN20')
      AND gl_account = 'REV-01'
      AND posting_date >= DATE '2026-11-01'
      AND posting_date <  DATE '2026-12-01'
)
SELECT company_code,
       company_code_currency,
       COUNT(*) AS posting_row_count,
       SUM(signed_amount) AS signed_total,
       -SUM(signed_amount) AS business_revenue
FROM scope
GROUP BY company_code, company_code_currency;
```

Điều kiện duy nhất của khóa phải được kiểm chứng riêng trước khi coi `COUNT(*)` là số dòng posting phân biệt. Cần kiểm tra cả khóa thiếu, khóa dư và khác amount theo cùng khóa nếu có dữ liệu chi tiết; hai tổng bằng nhau không thay cho phép so tập hợp này.

Nếu query đích có grain tổng hợp, chỉ so số tổng ở grain chung. Chỉ so khóa chi tiết khi hai tập thực sự cùng grain và đường chi tiết tương ứng được phép sử dụng. SQL trên không chứng minh app chuẩn của hệ thống thực thi đúng biểu thức đó.

## 7. Khoanh vùng sai lệch mà không “sửa cho khớp”

| Dấu hiệu | Kiểm tra trước | Bằng chứng giúp phân biệt |
|---|---|---|
| Hai người chạy cùng app ra hai tổng | Quyền dữ liệu, variant, giá trị tham số thực | Ma trận người dùng và selection đã ghi |
| Tổng đúng, công ty sai | Grain/association, dimension key, hierarchy, quyền theo tổ hợp | Subtotal từng công ty, khóa gốc và mapping |
| Thiếu posting nhưng tổng không đổi | Cặp đảo hoặc net-zero bị loại; tổng hợp làm mất chi tiết | So tập khóa và lý do chọn/loại |
| Số dư khác danh sách phát sinh | Có opening/carryforward không; contract stock hay movement | Phương trình số dư và phạm vi dòng của từng app |
| Số đổi khi mở lại variant | Khoảng thời gian động, dữ liệu mới, master/hierarchy hiệu lực | Selection đã giải và mã bản công bố |
| File ít dòng hơn kỳ vọng | Grain export, grouping, phạm vi xuất hoặc giới hạn đã thông báo | Tài liệu app/export và đối chiếu theo khóa hợp lệ |
| Raw amount âm nhưng business revenue dương | Dấu nguồn, loại tài khoản, công thức và presentation | Trace một dòng + tổng, không dùng trị tuyệt đối |
| Đổi company code mà tổng giữ nguyên | Refresh đã chạy chưa; filter có thực sự tác động measure không | Lần truy vấn mới và một chứng từ đặc trưng từng công ty |

Không khắc phục bằng cách tắt bảo vệ quyền, sửa số trong export, lọc bỏ chứng từ khó giải thích hoặc đổi tên measure. Trước hết ghi sai khác, xác định lớp chịu trách nhiệm và giữ lại bản selection đã tạo ra vấn đề.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “nguồn SAP chuẩn” thay cho query/provider | Không truy được vì sao một dòng có hoặc không có | Điền danh tính app/release, query/service thực và mapping measure; phần chưa xác minh phải đánh dấu |
| Gán nguồn theo một bài hướng dẫn khác release | Nhầm app cũ/mới, grain hoặc dòng kỹ thuật | Dùng tài liệu đúng release và đối chiếu tên kỹ thuật quan sát trên tenant |
| Chỉ chụp filter bar | Bỏ sót restriction, variant bảng, quyền hoặc measure bị giới hạn | Lưu hợp đồng đầy đủ và các giá trị đã giải trong lần chạy |
| So tổng của admin với kết quả U-A | Quyền đúng bị coi là thiếu dữ liệu hoặc lộ thông tin | Tính nguồn tham chiếu trong chính phạm vi VN10, thử U-AB riêng |
| So số dư cuối kỳ với tổng line items trong kỳ | Tạo sai chênh bằng số dư đầu kỳ/carryforward | Phân loại stock/movement và lập phép nối đúng nghĩa trước khi so |
| Duyệt khi total −195 khớp | Sai công ty hoặc mất cặp đảo bị che | Thêm subtotal −120/−75 và bằng chứng sáu khóa của fixture |
| `ABS()` mọi amount để ra doanh thu dương | R3 +20 thành doanh thu tăng thay vì giảm | Chốt convention và đổi dấu measure đúng phạm vi tài khoản |
| Gọi key date là snapshot lịch sử | Không tái lập được bản trước posting đến muộn | Ghi cutoff và cơ chế lưu bằng chứng/bản công bố; không hứa lịch sử mà nguồn không có |
| Đếm dòng Excel như số chứng từ | Grouping hoặc export không cùng grain làm kiểm tra sai | Kiểm tra grain, khóa và giới hạn export; dùng đường chi tiết được phép |

## 9. Bài thực hành

Tất cả dữ liệu dưới đây là giả lập. Không cần tenant SAP để tính toán; câu trả lời về trạng thái kiểm thử phải phân biệt tính đúng của fixture với kết quả chạy thật.

### Bài 1. Hoàn thiện hợp đồng còn thiếu

Một yêu cầu ghi: “Dùng report chuẩn xem doanh thu tháng 11, cả hai công ty, tiền VND”. Người thử mở một app từ tile cá nhân, chưa biết app ID; export ghi 195, không có ledger, currency role hay định nghĩa ngày. Chủ nghiệp vụ muốn dùng **posted journal items trên REV-01, ledger 0L, VN10/VN20, posting date tháng 11/2026, dấu debit dương/credit âm**, tổng raw mong đợi −195 triệu.

Hãy lập bảng tối thiểu sáu điều cần làm rõ/kiểm tra trước khi nghiệm thu. Với từng điều, ghi bằng chứng cần lấy, người xác nhận phù hợp và kết luận hiện tại; không tự chuyển số 195 thành bằng chứng đã đạt.

### Bài 2. Tổng đúng, có đủ posting không?

Nguồn có sáu khóa R1–R6 của case, signed amount lần lượt `−100, −40, +20, −80, +80, −75`. Chi tiết lấy từ đường kiểm tra hợp lệ của báo cáo chỉ có R1, R2, R3 và R6; totals theo công ty vẫn −120/−75.

Tính tổng, số khóa thiếu và giải thích vì sao chưa đạt hợp đồng phát sinh. Nêu thêm một kiểm tra để phân biệt thiếu dữ liệu chi tiết thực sự với việc query chỉ đang tổng hợp nhiều dòng.

### Bài 3. Chọn đúng tập tham chiếu theo người thử

U-A chỉ được VN10. Cùng selection nghiệp vụ v1, báo cáo của U-A có signed amount −120. Một người so với export của U-AB −195 và ghi “app thiếu 75”. Không có ca thử export hoặc drill ngoài phạm vi của U-A.

Hãy đánh giá kết luận đó, lập kết quả mong đợi cho U-A/U-B/U-AB và nêu hai ca thử quyền âm tính. Nếu U-0 nhận lưới trống, có được kết luận doanh thu bằng 0 không? Giải thích.

### Bài 4. Lần chạy sau bản chốt

Bản v1 ngày 03/12 có VN10 −120, VN20 −75. Ngày 04/12 có R12 VN10, posting date 30/11, signed −10; không có thay đổi nào khác. Người dùng chạy lại báo cáo tháng 11 trên trạng thái hiện tại và thấy −205; họ muốn sửa đè export v1 thành −205 để hai nơi giống nhau.

Tính subtotal mới và chênh so v1. Lập một quyết định ngắn gồm trạng thái bản cũ/bản mới, hai bằng chứng cần lưu, người xác nhận và điều không thể bảo đảm nếu chỉ có query hiện hành mà không có bản chốt lịch sử.

## 10. Câu hỏi tự kiểm tra

1. Vì sao biết app ID vẫn chưa đủ để xác định tập dữ liệu của một lần chạy?
2. Query Browser có đủ để kết luận mọi bảng và view nguồn của analytical query không?
3. Một grid có hai dòng theo công ty có chứng minh chỉ có hai posting không?
4. Vì sao hai báo cáo −195 có thể chưa so sánh được dù cùng nhãn doanh thu?
5. Key date và thời điểm chốt thông tin khác nhau ở điểm nào?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Một bảng phù hợp:

| Cần kiểm tra | Bằng chứng | Người xác nhận | Trạng thái hiện tại |
|---|---|---|---|
| App ID, release và loại app | Thông tin app/tenant, tài liệu đúng phiên bản | Key user | Chưa đủ |
| Query/service và provider thực | Mapping quan sát được, ngữ nghĩa trường và grain | Chủ nguồn/key user | Chưa đủ |
| Ledger, công ty và account scope | Selection đã giải và restriction liên quan | Kế toán + key user | Mới có yêu cầu, chưa có bằng chứng chạy |
| Vai trò ngày/kỳ | Posting date 01–30/11/2026, fiscal calendar đã xác nhận | Kế toán | Chưa kiểm chứng |
| Currency role, dấu và đơn vị | Trace amount nguồn tới ô 195; raw mong đợi −195 | Chủ chỉ tiêu | Không được tự coi 195 là raw đúng |
| Quyền người thử | Phạm vi role được duyệt, ca thử U-A/U-AB/U-0 | Nhóm phân quyền | Chưa đủ |
| Mốc và variant | Cutoff, giá trị mặc định thực, thông tin bản xuất | Người thực hiện | Chưa đủ |
| Đối chiếu chi tiết/tổng | Subtotal, tập khóa hợp lệ và đường drill được phép | Kế toán + key user | Chưa làm |

Không nghiệm thu chỉ từ file 195. Số đó có thể là revenue kinh doanh đúng của fixture nhưng vẫn cần chứng minh phép đổi dấu và phạm vi; nó cũng có thể là một tổng sai có độ lớn trùng nhau.

**Bài 2.** Tổng nguồn và đích đều `−195`; thiếu hai khóa R4/R5 có tổng 0. Bản chi tiết bốn khóa chưa chứng minh đủ sáu posting theo hợp đồng. Kiểm tra grain của dữ liệu đã lấy: nếu đó chỉ là lưới tổng hợp, phải drill/đối chiếu ở đường chi tiết đúng quyền; không kết luận mất posting chỉ vì số dòng grid. Đề bài đã xác định đây là đường chi tiết hợp lệ chỉ có bốn khóa nên cần ghi thiếu R4/R5 và điều tra nguyên nhân, không duyệt theo net total.

**Bài 3.** Kết luận thiếu 75 chưa có căn cứ: phải so từng tài khoản với chính phạm vi được duyệt, không lấy tổng U-AB làm chuẩn cho U-A.

| Người thử | Tập tham chiếu được phép | Signed amount mong đợi | Bằng chứng chi tiết nếu được cấp quyền |
|---|---|---:|---|
| U-A | VN10, R1–R3 | −120 triệu VND | Ba khóa; không nhận khóa VN20 |
| U-B | VN20, R4–R6 | −75 triệu VND | Ba khóa, có cả R4 và R5 dù tổng hai dòng bằng 0 |
| U-AB | VN10 và VN20, R1–R6 | −195 triệu VND, subtotal −120/−75 | Sáu khóa ở đường chi tiết phù hợp grain |

Hai ca âm tính phải được chạy riêng trên các đường sử dụng nằm trong phạm vi nghiệm thu:

| Ca thử | Thao tác của U-A | Kết quả cần chứng minh |
|---|---|---|
| N-01 | Đổi filter sang VN20 hoặc điều hướng tới một chứng từ VN20 | Không lộ chi tiết hay tổng VN20 ngoài quyền; ghi rõ hành vi từ chối/rỗng theo thiết kế |
| N-02 | Export từ báo cáo với lựa chọn có VN20 | File không chứa dữ liệu VN20 ngoài phạm vi; không dùng việc lưới đã ẩn cột để suy rằng export cũng an toàn |

Thử thêm U-0 để phân biệt từ chối/không có dữ liệu do quyền với số 0 được chứng minh từ tập nguồn đầy đủ. Lưới trống của U-0 không đủ để khẳng định doanh thu bằng 0; cần ghi trạng thái quyền/thực thi và bằng chứng phù hợp, không gán một số tiền nghiệp vụ từ sự vắng mặt dữ liệu.

**Bài 4.** VN10 mới −130, VN20 −75, tổng −205; chênh −10 do R12. Giữ v1 và cutoff cũ; nếu quy trình cho phép, tạo v2 tham chiếu v1 với lý do posting vào sau mốc, không sửa đè âm thầm. Lưu khóa/nội dung R12 và selection/cutoff/kết quả so v1–v2; kế toán xác nhận ngữ nghĩa kỳ và việc công bố, key user xác nhận đường dữ liệu. Không thể bảo đảm query hiện tại tái hiện mọi điều hệ thống đã biết tại cutoff cũ nếu không có cơ chế/bằng chứng lịch sử tương ứng.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

1. App ID chỉ định ứng dụng; edition/release, model, variant, tham số, quyền và mốc dữ liệu vẫn quyết định lần chạy. Phải chứng minh giá trị thực và đối tượng tiêu thụ.
2. Không. Theo SAP Learning, Query Browser phục vụ tìm/chạy query và không cho thấy đầy đủ các view/bảng bên dưới. Dùng công cụ và người có quyền phù hợp để xác minh lineage.
3. Không. Hai dòng có thể là hai nhóm tổng hợp từ sáu posting. Phải xác định grain và dùng khóa chi tiết khi đối chiếu số lượng posting.
4. Một bên có thể là signed amount, bên kia revenue đổi dấu; cũng có thể khác ledger, kỳ, loại tiền, quyền hoặc cách chọn posting. Số trùng không thay hợp đồng.
5. Key date có thể điều khiển thuộc tính/hierarchy hoặc ý nghĩa cụ thể của app; cutoff ghi mốc thông tin dùng cho bản công bố. Không giả định key date tạo snapshot trạng thái dữ liệu đã biết ở quá khứ.

</details>

## 12. Checklist nghiệm thu nguồn và phạm vi báo cáo

- [ ] App ID, edition/release và phiên bản app được ghi bằng bằng chứng, không suy từ tên tile.
- [ ] Query/service, provider và phần chưa xác minh được phân biệt rõ.
- [ ] Measure có định nghĩa grain, dấu, currency role, đơn vị và phép tính liên quan.
- [ ] Posted/billing/parked/plan, ledger, công ty, account range và trạng thái được chọn có lý do.
- [ ] Vai trò ngày, fiscal calendar, key date và cutoff không bị dùng thay nhau.
- [ ] Các giá trị thực sau giải variant/mặc định được lưu cho lần chạy.
- [ ] Scope của nguồn tham chiếu khớp scope dữ liệu của người thử.
- [ ] Có subtotal theo công ty/kỳ/tiền tệ, không chỉ grand total.
- [ ] Có bằng chứng tập khóa ở grain phù hợp hoặc ghi rõ giới hạn chưa kiểm tra đủ khóa.
- [ ] Ca cặp đảo net-zero và ca ngoài phạm vi đã được kiểm tra, không lọc bỏ để ép tổng.
- [ ] Quyền xem tổng, chi tiết, điều hướng và export trong phạm vi sử dụng được thử bằng tài khoản đại diện.
- [ ] Chênh do dữ liệu đến sau bản chốt được giải thích bằng khóa và phiên bản, không sửa đè bằng chứng cũ.

## 13. Ghi nhớ

Đối chiếu báo cáo chuẩn là chứng minh **nguồn nào → phạm vi nào → phép tính nào → người nào → kết quả nào ở mốc nào**. Chọn công cụ đúng để biết nguồn, chọn hợp đồng đúng để hiểu số và giữ bằng chứng chi tiết đủ để tổng đúng không che sai lệch.

## Tài liệu tham khảo

Chọn đúng edition/release trong tài liệu trước khi áp dụng; các đường dẫn dưới đây không chứng minh tenant cụ thể đã cài hoặc bật chức năng.

1. [SAP Learning — Working with the Query Browser](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/working-with-the-query-browser_e4946dd7-873e-42c8-a07a-59520a672545): tra vai trò Query Browser, metadata query và giới hạn khi tìm view/bảng nguồn.
2. [SAP Help — View Browser, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/0bde695751505c08e10000000a441470.html): tra loại view, trường và supported capabilities trong phạm vi công cụ cung cấp.
3. [SAP Help — Journal Entry Analyzer (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/0abca34515924eb7b01ead137d066bf3.html): tra phạm vi phân tích, mốc chọn và query/provider được mô tả cho phiên bản mới của Public Edition.
4. [SAP Help — Journal Entry Analyzer, Virtual Data Model, version 2023](https://help.sap.com/docs/PRODUCT_ID/ee6ff9b281d8448f96b4fe6c89f2bdc8/e1810fc8c2864e8181bb916b6a0b77d9.html?locale=en-US&state=PRODUCTION&version=2023.latest): tra nguồn, input và phạm vi authorization của query 2023; không dùng thay tài liệu app mới.
5. [SAP Help — Display Line Items in General Ledger, F2217](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html): tra lựa chọn line items, tiền hiển thị và giới hạn không chứa balance carryforward kỹ thuật.
6. [SAP Help — New App: Journal Entry Analyzer (New Version), Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/1402edcbe1e544e5b41148c204730a4c.html?locale=en-US&state=PRODUCTION&version=2602.00): đối chiếu App ID F0956B, phạm vi phát hành và yêu cầu kích hoạt/phân quyền khi khảo sát app mới; không coi thông tin phát hành là bằng chứng người dùng đã được cấp quyền dữ liệu.
