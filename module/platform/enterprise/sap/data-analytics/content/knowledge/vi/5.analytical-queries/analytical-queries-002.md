# Tạo truy vấn bằng Custom Analytical Queries khi môi trường hỗ trợ

> Truy vấn tự phục vụ chỉ có giá trị khi người dùng tạo được đúng đầu ra trên một nguồn được phép sử dụng, rồi chứng minh số liệu theo cùng kỳ, tiền tệ và phạm vi quyền. Tên ứng dụng, nút tạo mới hay trạng thái Published không thay thế bằng chứng về nguồn, công thức và kết quả chạy của đúng edition/release.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định đường tạo truy vấn phù hợp với ứng dụng thực sự được cung cấp trong môi trường, thay vì áp một hướng dẫn cũ cho mọi hệ thống S/4HANA.
- Chuyển yêu cầu báo cáo thành danh sách dimension, measure, bộ lọc chung và restricted measure có thể kiểm chứng.
- Tạo và xem trước một truy vấn trong phạm vi quyền được giao, giữ lại bằng chứng nguồn, cấu hình và giá trị đầu vào hữu hiệu.
- Đối chiếu kết quả theo công ty, tổng toàn phạm vi và chứng từ kiểm soát, bao gồm trường hợp tổng đúng nhưng mất dòng bù trừ.
- Phân biệt hoàn thành thiết kế, kiểm thử, xuất bản kỹ thuật và chấp nhận cho người dùng cuối.

## 1. Điều kiện bắt đầu: có công cụ không đồng nghĩa được phép tạo mới

Custom Analytical Queries thuộc nhóm công cụ thiết kế truy vấn phân tích cho key user. Người thiết kế chọn trường, cách trình bày và điều kiện trên nguồn được cung cấp; đây không phải màn hình để sửa chứng từ nghiệp vụ hay ghi trực tiếp kế hoạch.

Phải kiểm tra **đúng phiên bản của công cụ**. Tài liệu SAP hiện có cả:

| Nhánh tài liệu/ứng dụng | Dấu hiệu phải kiểm tra | Cách áp dụng trong bài thực hành |
|---|---|---|
| Custom Analytical Queries ở các release trước | Tài liệu tương ứng có luồng New, Save Draft, Publish, Preview | Chỉ dùng luồng này nếu ứng dụng và release thực tế hỗ trợ |
| Custom Analytical Queries và ứng dụng Custom Analytical Queries and Services ở tài liệu Public Edition mới | Tài liệu mới của ứng dụng cũ nêu việc tạo mới chuyển sang ứng dụng có phần Services | Mở đúng công cụ tạo mới được hệ thống cung cấp; không kết luận lỗi chỉ vì ứng dụng cũ không còn New |
| Môi trường chưa triển khai ứng dụng hoặc chưa cấp quyền thiết kế | Không có ứng dụng được xác minh, không có hành động tạo, không chọn được nguồn | Ghi blocker và người xử lý; không giả vờ đã tạo query bằng ảnh minh họa |

Ví dụ, trang **Custom Analytical Queries** của bộ tài liệu Public Edition 2608 hiện hướng việc tạo query mới sang **Custom Analytical Queries and Services**. Tài liệu ABAP Platform 2023 lại mô tả quy trình của ứng dụng trước đó. Hai tài liệu có phạm vi khác nhau, không phải hai chuỗi thao tác có thể trộn tùy ý.

Các mã F1572/F1572A xuất hiện trong tài liệu SAP cho các ứng dụng liên quan, nhưng mã app không đủ xác nhận một tính năng đã khả dụng trong tenant. Ghi cả product, release/content version khi có, tên ứng dụng, đường vào và tài liệu đối chiếu.

### 1.1. Bảng preflight trước khi tạo

| Cổng kiểm tra | Bằng chứng cần có | Nếu chưa có |
|---|---|---|
| Môi trường | Hệ thống/client hoặc tenant, edition, release, môi trường development/test được phép | Chưa chọn hướng dẫn thao tác |
| Công cụ thiết kế | Ứng dụng/app ID thực tế và phiên bản tài liệu; có đường tạo mới tương ứng | Xác minh với người phụ trách ứng dụng |
| Quyền thiết kế | Tài khoản key user được phân công và được cấp chức năng cần thiết | Không dùng tài khoản quản trị thay cho quyền cần kiểm |
| Nguồn | Danh tính nguồn, khả năng dùng cho analytical consumption/key-user modeling theo đúng release | Không chọn chỉ vì tên gần đúng |
| Ngữ nghĩa | Grain, dấu, currency, ngày/kỳ, phạm vi trạng thái và nguồn chuẩn | Chưa cấu hình công thức để “thử cho ra số” |
| Thay đổi | Tên quy ước, owner, phạm vi tạo/sửa, quy trình publish/transport được chấp thuận | Chỉ soạn đặc tả, không xuất bản ngoài phạm vi |

Một bài thực hành offline có thể hoàn tất đặc tả và expected result, nhưng không được báo “đã tạo trên SAP”. Bài này không cung cấp tenant thật, không thực thi publish, không gán role và không thay đổi dữ liệu SAP.

## 2. Đặc tả đầu ra trước khi chọn các ô trong Field Selection

Một yêu cầu tốt có thể viết như sau:

> So sánh doanh thu đã ghi sổ tháng 11/2026 với tháng 10/2026, theo công ty; dùng ngày hạch toán, ledger 0L và tiền tệ công ty VND. Hiển thị số kỳ này, kỳ trước, chênh lệch và tỷ lệ tăng trưởng. Từng người dùng chỉ được nhận phạm vi công ty đã phê duyệt; giữ chứng từ đảo và credit memo theo dấu.

Yêu cầu này phải được chuyển thành hợp đồng truy vấn, không chỉ thành tên `Doanh thu tháng`.

| Thành phần | Quyết định cho ví dụ | Vì sao cần chốt |
|---|---|---|
| Đối tượng đo | Dòng doanh thu kế toán đã ghi sổ, không phải giá trị hóa đơn chưa chuyển FI | Cùng tên doanh thu vẫn có thể khác nguồn và trạng thái |
| Grain nguồn | Một dòng doanh thu, khóa nguồn đủ ngữ cảnh | Tránh đếm giao nhận hoặc header thay dòng tiền |
| Grain đầu ra | Công ty × currency; hàng tổng cùng định nghĩa | Không cộng các đơn vị tiền khác nhau |
| Ngày | Posting Date; hai khoảng tháng 10 và tháng 11 cố định | Document Date có thể kéo điều chỉnh sang kỳ khác |
| Measure nguồn | Revenue đã được xác minh cách chuyển từ FI signed amount | Không đảo dấu thêm lần nữa trong query |
| Phạm vi nguồn | Ledger 0L, tài khoản REV, Posted, nguồn/client đã chọn | Không để một biến thể tên giống nhau thay đổi phạm vi |
| Chỉ tiêu dẫn xuất | Current, Previous, Delta, Growth | Quy tắc tại tổng phải xác định độc lập với cách trình bày |
| Quyền | Ma trận U-A, U-B, U-AB, U-0 | Quyền tác giả không chứng minh quyền người tiêu thụ |

### 2.1. Thứ gì query không tự bổ sung được?

Nếu nguồn không có chiều công ty đúng grain, không có measure cần thiết hoặc không giữ lịch sử theo yêu cầu, không giải quyết bằng cách đặt nhãn mới. Lập khoảng thiếu và kiểm tra nguồn/capability hoặc yêu cầu mở rộng có kiểm soát.

Tương tự, việc thêm một trường text hoặc dimension vào query không tự chứng minh phép làm giàu bên dưới là một-một. Nguồn đã bị nhân dòng thì thiết kế query có thể chỉ tổng hợp lỗi đó thành một ô trông hợp lý.

Không mặc định query là extractor cho Datasphere/BW, không coi khả năng preview là quyền phát hành remote API và không suy từ báo cáo đọc sang khả năng nhập planning. Mỗi đường tiêu thụ cần một hợp đồng riêng.

## 3. Quy trình tạo có thể điều chỉnh theo release nhưng không bỏ cổng kiểm chứng

```mermaid
flowchart TD
    A["Chốt hệ thống, release và quyền tạo"] --> B["Chọn đúng ứng dụng tạo query"]
    B --> C["Xác minh nguồn và ngữ nghĩa"]
    C --> D["Tạo danh tính và lưu đặc tả"]
    D --> E["Chọn dimensions và measures"]
    E --> F["Đặt filter chung và measure theo kỳ"]
    F --> G["Check hoặc lưu draft theo release"]
    G --> H["Chạy preview với giá trị hữu hiệu"]
    H --> I["So công ty, tổng và chứng từ kiểm soát"]
    I --> J{"Đủ bằng chứng và đúng quyền?"}
    J -->|"Chưa"| K["Giữ trạng thái thử nghiệm, ghi gap"]
    K --> E
    J -->|"Đạt"| L["Publish theo quyền và quy trình đã duyệt"]
    L --> M["Thử lại trên đường dùng thực tế"]
```

### 3.1. Tạo mới theo ứng dụng được hỗ trợ

Ở nhánh **Custom Analytical Queries and Services**, tài liệu SAP mô tả đi vào **Manage Queries**, tạo query, chọn nguồn, nhập tên/nhãn, dùng **Check** và xem log; preview và publish là các bước phải xác minh theo chính release đó.

Ở nhánh ứng dụng trước đó, tài liệu mô tả chọn **New** hoặc sao chép query, cấu hình trường/bộ lọc rồi lưu draft/publish/preview. Không ép thứ tự preview trước publish nếu release chỉ cho một đường preview sau khi publish; khi ấy phải thử trong môi trường và quy trình thay đổi cho phép, không bỏ QA.

Khi tạo:

1. Kiểm tra tên định danh chưa xung đột với đối tượng khác trong phạm vi được cấp.
2. Ghi tên kỹ thuật thực sự do hệ thống lưu, không suy từ label hiển thị hoặc tự ghép prefix.
3. Lưu nguồn được chọn và lý do đủ điều kiện.
4. Ghi owner nghiệp vụ, người thiết kế và người kiểm thử độc lập.
5. Nếu sao chép, lưu cả query gốc, phần giữ lại và phần thay đổi; sao chép không đồng nghĩa đã kiểm nguồn của bản sao.

### 3.2. Chọn trường bằng danh tính, không bằng nhãn

Trong tài liệu Public Edition, Field Selection phân biệt trường khả dụng của nguồn với trường đã chọn cho query. Các user input filter đi cùng nguồn có thể là đầu vào bắt buộc phải giữ; đừng ghi việc không xóa được chúng thành lỗi giao diện.

Lập bảng mapping trước khi bấm chọn:

| Vai trò trong query mẫu | Alias trong đặc tả | Mapping phải xác minh ở nguồn thật |
|---|---|---|
| Dimension hàng | Company | Trường company code của fact, không suy từ text hoặc association chưa kiểm |
| Currency | CompanyCurrency | Currency role của amount đang cộng |
| Dimension kiểm tra kỳ | PostingDate | Ngày hạch toán đúng kiểu dữ liệu, không nhầm ngày chứng từ |
| Measure cơ sở | Revenue | Measure doanh thu có dấu, đơn vị và tổng hợp đã kiểm |
| Input | CompanySelection | Biến đầu vào công ty theo khả năng query/nguồn |
| Input hoặc phạm vi chung | PostingRange | Khoảng đủ chứa cả hai kỳ so sánh |

Các alias trong bài là **tên minh họa**, không khẳng định CDS thực tế có trường tên như vậy. Trước triển khai phải ghi technical field tương ứng và nguồn bằng chứng.

### 3.3. Đặt axis, label và định dạng sau khi biết nghĩa

Đặt Company trên hàng và các measure trên cột là bố cục khởi đầu dễ so sánh. Currency phải được giữ trong kết quả/ngữ nghĩa, không chỉ ghi “VND” trong tiêu đề rồi cộng amount đa tiền tệ.

Đổi label không đổi công thức. Đổi scaling từ VND sang triệu VND chỉ đổi cách trình bày theo cấu hình đã xác minh; raw amount vẫn cần một quy tắc đối chiếu rõ. Mở thêm PostingDate để xem chi tiết có thể thay grain trình bày, vì vậy phải đánh giá lại expected result thay vì yêu cầu mọi hàng đều giữ số tổng công ty.

## 4. Bộ lọc chung và restricted measure phải cùng bao phủ câu hỏi

Một query có hai lớp phạm vi dễ nhầm:

- **Filter chung** quyết định tập dữ liệu còn được xem xét trong lần chạy.
- **Restricted measure** tạo chỉ tiêu trên một phần tập đủ điều kiện, ví dụ doanh thu tháng 11 hoặc tháng 10.

Trong mẫu, filter chung cần cho phép cả tháng 10 và tháng 11. Nếu filter chung chỉ còn tháng 11, một restricted measure tên `Previous` không thể gọi lại các dòng tháng 10 đã bị loại.

| Thành phần | Cấu hình ý nghĩa cho mẫu | Kiểm chứng |
|---|---|---|
| Phạm vi thời gian chung | Posting Date từ 01/10 đến 30/11/2026, bao gồm hai đầu | Preview phải có dữ liệu đủ hai kỳ trước khi tổng hợp |
| Current | Revenue bị giới hạn tháng 11/2026 | A=130; B=75 |
| Previous | Revenue bị giới hạn tháng 10/2026 | A=100; B=50 |
| Delta | Current − Previous | A=30; B=25 |
| Growth | Delta / Previous, trình bày phần trăm; xử lý Previous=0 theo hợp đồng | A=30%; B=50%; tổng≈36,6667% |
| CompanySelection | Phạm vi người dùng chọn giao với quyền dữ liệu hợp lệ | Không dùng giá trị mặc định làm cơ chế bảo vệ |

Các biểu thức trên là **đặc tả tính toán**, không phải cú pháp có thể dán nguyên vào mọi formula editor. Chọn measure/function và cách biểu diễn % của đúng runtime; không nhân 100 hai lần nếu định dạng đã thực hiện scaling phần trăm.

### 4.1. Fixed, user input, default và derivation không thay cho nhau

Tài liệu filter phân biệt điều kiện cố định với đầu vào người dùng; giá trị default là đề xuất, không đồng nghĩa cấm thay đổi. Một biến Mandatory yêu cầu đầu vào theo thiết kế, nhưng không chứng minh người dùng được quyền với mọi giá trị họ nhập.

Nếu môi trường dùng derivation, lưu giá trị thực tế đã suy ra cho lần chạy. Một key date lấy ngày hiện tại có thể làm hai lần chạy cùng tên query nhìn khác nhau. Muốn tái lập kỳ đã chốt phải lưu ngày cố định hoặc bằng chứng về kết quả derivation, không chỉ chụp tên filter.

Nếu tính năng nào không có ở đúng release, ghi giới hạn và chọn cấu hình thay thế trong phạm vi hỗ trợ. Không tạo trường đầu vào giả trên ảnh hoặc bỏ điều kiện bắt buộc để hoàn tất bài tập.

### 4.2. Không chữa tổng sai bằng counter, suppression hoặc định dạng

Counter khác SUM(amount). Distinct count một tổ hợp dimension có thể giúp kiểm số khóa, nhưng không chứng minh amount của từng khóa đúng và không thay thế việc sửa nguồn bị nhân dòng.

Trong lần kiểm chứng đầu, nên giữ hiển thị đầy đủ các giá trị 0 theo khả năng công cụ. Một cặp +100/−100 có thể tổng hợp về 0; việc ẩn hàng 0 ở query không có nghĩa chứng từ không tồn tại. Chỉ bật suppression khi đã chốt ý nghĩa và có phép kiểm khác giữ bằng chứng của cặp này.

## 5. Sản phẩm mẫu: tạo query so sánh hai tháng từ chứng từ đã ghi sổ

### 5.1. Môi trường và dữ liệu minh họa

Đây là bộ học tập tổng hợp, không phải dữ liệu tenant thật. `DS-TEST-REV` là nhãn của nguồn ứng viên trong bài, **không phải tên CDS SAP được bảo đảm phát hành**. Giả định nhóm nguồn đã chứng minh nguồn này được cung cấp cho công cụ query đang dùng và quyền thiết kế đã được phê duyệt ở hệ thử nghiệm.

Nguồn có một dòng cho mỗi revenue posting, theo khóa `(Source, Client, Company, FiscalYear, JournalEntry, Item, Ledger)` phù hợp hợp đồng trong bài. CompanyCurrency=VND, account group=REV. Trường FI signed được cung cấp; measure Revenue trong nguồn đã xác nhận bằng `−FI signed` cho đúng các dòng REV này. Không áp công thức này cho mọi tài khoản kế toán.

Bản dữ liệu R0 được cố định tại 08:00 ngày 03/12/2026 (UTC+07:00) trong tình huống học tập. Chứng từ đến sau mốc này chỉ thuộc bản kế tiếp; đây không phải cam kết về cơ chế snapshot của SAP.

Đơn vị tiền trong bảng là **triệu VND**. Mỗi nhãn K đại diện cho một tuple khóa khác nhau; thực tế phải giữ tuple đầy đủ.

| Khóa | Công ty | Posting Date | Ledger | Trạng thái | FI signed | Revenue | Ý nghĩa |
|---|---|---|---|---|---:|---:|---|
| K01 | A | 15/10/2026 | 0L | Posted | −100 | +100 | Doanh thu kỳ trước |
| K02 | B | 20/10/2026 | 0L | Posted | −50 | +50 | Doanh thu kỳ trước |
| K03 | A | 03/11/2026 | 0L | Posted | −100 | +100 | Hóa đơn gốc |
| K04 | A | 05/11/2026 | 0L | Posted | +100 | −100 | Đảo K03 trong cùng kỳ |
| K05 | A | 05/11/2026 | 0L | Posted | −90 | +90 | Ghi nhận thay thế |
| K06 | A | 12/11/2026 | 0L | Posted | +10 | −10 | Credit memo |
| K07 | A | 30/11/2026 | 0L | Posted | −50 | +50 | Ghi nhận bổ sung |
| K08 | B | 10/11/2026 | 0L | Posted | −80 | +80 | Doanh thu B |
| K09 | B | 30/11/2026 | 0L | Posted | +5 | −5 | Credit memo B |
| X01 | A | 01/12/2026 | 0L | Posted | +5 | −5 | Ngoài cả hai tháng so sánh |
| X02 | A | 15/11/2026 | 2L | Posted | −7 | +7 | Ledger ngoài hợp đồng |
| X03 | A | 16/11/2026 | 0L | Parked | −30 | +30 | Bộ kiểm soát ngoài posted actual |

X03 chỉ là hàng kiểm soát trạng thái trong bộ học tập. Nó không khẳng định một CDS FI đã chọn sẽ trả chung cả parked và posted. Nếu nguồn thực tế tách các đối tượng đó, giữ nguồn kiểm soát riêng; không union thêm để mô phỏng sai hành vi nguồn.

### 5.2. Bảng cấu hình đầu ra hoàn chỉnh

| Thành phần | Quyết định được thiết kế |
|---|---|
| Mã yêu cầu | QA-COMP-01, so sánh posted revenue hai tháng |
| Tên query học tập | `Q_TRAIN_REV_COMPARE`; technical name sau tạo phải được đọc lại |
| Nguồn | DS-TEST-REV, bản mapping SOURCE-01 của hệ thử nghiệm; ghi technical source thật khi thực thi |
| Row dimensions | Company, CompanyCurrency |
| Measures hiển thị | Current, Previous, Delta, Growth |
| Revenue base | Measure đã đổi dấu đúng một lần cho account REV |
| Phạm vi chung | Source/client đã chọn; Posted; REV; ledger 0L; VND; Posting Date 01/10–30/11/2026 |
| Current restriction | Posting Date 01/11–30/11/2026 |
| Previous restriction | Posting Date 01/10–31/10/2026 |
| Input do người dùng | CompanySelection trong phạm vi được cấp; biến khác của nguồn phải được cung cấp/lưu |
| Quy tắc total | Current/Previous cộng amount cùng đơn vị; Delta tính từ total; Growth tính từ hai total |
| Trường hợp Previous=0 | Không tự trả 0%; hiển thị trạng thái không xác định/không áp dụng theo công cụ và quy tắc phê duyệt |
| Hiển thị | Triệu VND, Growth%; lưu raw values và cách làm tròn |
| Suppression khi QA | Không dùng ẩn hàng 0 để chứng minh đủ khóa nguồn |
| Đường tiêu thụ | Preview và client nội bộ đã chọn; dịch vụ remote chưa nằm trong kết luận |
| Trạng thái nghiệm thu ban đầu | Thiết kế mẫu; chưa có tenant run, chưa publish thật |

### 5.3. Tính kết quả độc lập trước preview

```text
Current A  = 100 − 100 + 90 − 10 + 50 = 130
Current B  = 80 − 5                   = 75
Current total                        = 205

Previous A = 100
Previous B = 50
Previous total                       = 150

Delta total  = 205 − 150 = 55
Growth total = 55 / 150 ≈ 36,6667%
```

| Company | Current | Previous | Delta | Growth |
|---|---:|---:|---:|---:|
| A | 130 | 100 | 30 | 30% |
| B | 75 | 50 | 25 | 50% |
| Tổng A+B | 205 | 150 | 55 | ≈36,6667% |

Không lấy trung bình `(30%+50%)/2=40%` làm Growth tổng. Cũng không yêu cầu dòng tổng phải bằng tổng hai tỷ lệ 80%. Hai số đó sai đối tượng đo, dù từng công ty đúng.

Đối với kiểm soát chứng từ: Current có bảy khóa K03–K09; Previous có hai khóa K01/K02. Query tổng hợp có thể không cho đọc line-level trực tiếp; khi ấy dùng nguồn tham chiếu được phép và đường chi tiết đã xác minh, không tự thêm field khóa làm biến đổi câu hỏi rồi coi đó là cùng một báo cáo.

### 5.4. Thực hiện và ghi nhận, không giả kết quả đo

Ở hệ được cấp quyền, người thực hành lần lượt:

1. Tạo query bằng nhánh công cụ đã xác minh, lưu technical name và nguồn.
2. Chọn Company/currency/Revenue và các đầu vào cần thiết; ghi mapping trường thật.
3. Tạo hai restricted measure và hai chỉ tiêu dẫn xuất theo bảng cấu hình, kiểm tra dấu/đơn vị.
4. Lưu/check theo chức năng release; lưu log lỗi hoặc kết quả check.
5. Preview với U-AB, input và mốc dữ liệu R0; lưu giá trị filter hiệu lực, raw result, screenshot hoặc export có quyền.
6. So từng công ty, total, Growth và tập chứng từ kiểm soát qua đường được phép.
7. Thử tài khoản hạn chế và ca lỗi độc lập; ghi observed riêng với expected.
8. Chỉ publish khi đủ quyền, phạm vi thay đổi và người chấp nhận; sau publish thử lại trên đường dùng đã định.

Nếu chưa có hệ SAP, đầu ra hợp lệ là **bảng cấu hình + expected + kế hoạch kiểm thử**, không phải bằng chứng Check/Preview/Publish đã thành công.

### 5.5. Ba quyết định thiết kế quan trọng

1. **Giữ scope hai kỳ ở filter chung.** Chỉ tiêu kỳ trước là một tập con, không thể phục hồi dữ liệu đã bị bộ lọc chung tháng 11 loại. Tách hai restriction giúp giải thích nguồn của từng ô.
2. **Tính Growth tại grain kết quả.** Tổng là phép tính 55/150, không phải cộng hoặc lấy trung bình tỷ lệ công ty. Kiểm tra tại ít nhất hai grain để phát hiện thứ tự tổng hợp sai.
3. **Giữ bằng chứng khóa và danh tính ngoài bảng tổng.** Một preview 205 của tác giả không chứng minh người dùng A chỉ nhìn thấy 130 hoặc dữ liệu có đủ cặp đảo. Tách hợp đồng query khỏi hồ sơ kiểm soát.

### 5.6. Các nhánh ngoại lệ được thử độc lập từ R0

| Ca thử | Thay đổi độc lập | Expected và kết luận |
|---|---|---|
| E-DATE | Đặt filter chung chỉ tháng 11, vẫn giữ restriction Previous tháng 10 | Previous không còn nguồn kỳ trước; phải nhận diện cấu hình sai, không diễn giải là doanh thu tháng 10 bằng 0 |
| E-SIGN | Đảo dấu measure Revenue thêm một lần | Current=−205/Previous=−150 sai hợp đồng trình bày, dù tỷ lệ có thể vẫn giống |
| E-PAIR | Target tham chiếu bỏ K03/K04 | Current vẫn 205 nhưng chỉ còn 5 khóa kỳ này; thất bại kiểm tính đầy đủ của chứng từ |
| E-ORG | Target map K08/K09 sang A | Current A=205/B=0, total 205; thất bại subtotal và nguồn công ty |
| E-LEDGER | Lọt X02 vào Current | A=137/B=75/tổng=212; kiểm lại nguồn/filter ledger, không sửa công thức Growth cho khớp |
| E-STATUS | Lọt X03 vào Current | A=160/B=75/tổng=235; không coi parked là posted actual |
| E-LATE | Sau R0 có K10 của A, posting 30/11, Revenue=−5 | Bản mới R1: A=125/B=75/tổng=200; Delta=50; Growth≈33,3333%; giữ R0 và mốc chốt riêng |
| E-REPLAY | Hệ nguồn/đích tham chiếu nhận lại K05 cùng khóa/nội dung | Tập current đúng vẫn 7 khóa/205; query không phải công cụ sửa cơ chế append trùng |

Nếu một nguồn thử bị append thêm K05+90, kết quả sai có thể thành 295. Không dùng SUM DISTINCT(amount) để sửa: hai chứng từ hợp lệ cùng 90 vẫn phải được cộng. Chẩn đoán và sửa ownership/khóa của tập nguồn ở đúng lớp, rồi chạy lại query.

## 6. Quyền thiết kế, quyền dữ liệu và quyền sử dụng dịch vụ là ba câu hỏi riêng

| Người dùng thử | Phạm vi đã phê duyệt trong mẫu | Kết quả kỳ vọng |
|---|---|---|
| U-A | Chỉ công ty A | Current=130, Previous=100, Delta=30, Growth=30%; không lộ B hoặc total 205 nếu chưa được cấp |
| U-B | Chỉ B | 75/50/25/50%; không lộ dữ liệu A |
| U-AB | A+B | Subtotal và total như bảng R0 |
| U-0 | Không có quyền đối với tập dữ liệu | Không nhận số liệu được bảo vệ qua preview/client/export; không suy “doanh thu 0” từ không có quyền |
| U-DESIGN | Được thiết kế, phạm vi dữ liệu theo phân công riêng | Tạo được query không chứng minh các tài khoản còn lại đã đạt QA |

Biến Company mặc định A không phải hàng rào quyền. Người dùng thay input hoặc mở đường consume khác vẫn phải chịu kiểm soát phù hợp. Đừng mở quyền không giới hạn chỉ để làm kết quả của hai người giống nhau.

Nếu dùng service, xác minh quyền trên đường đó bằng danh tính thực tế. Tài liệu mới của Custom Analytical Queries and Services có khả năng expose qua OData/InA, nhưng không nên suy mọi query hoặc mọi cấu hình đều dùng được trên cả hai. Chẳng hạn tài liệu cấu hình trường nêu giới hạn OData khi đã tạo characteristic structure element. Quyết định về service phải kiểm đúng tính năng đã sử dụng, cấu hình và consumer.

Đối với SAC, việc query đã publish không tự xác nhận connection, catalog discovery, quyền người tiêu thụ, refresh semantics hoặc planning. Những bước đó không nằm trong bằng chứng của một preview trong công cụ thiết kế.

## 7. Xuất bản có kiểm soát và bàn giao cho người khác chạy lại

Phân biệt bốn trạng thái trong biên bản dự án, không thay thế bằng status UI:

| Trạng thái hồ sơ | Được khẳng định điều gì? | Chưa được khẳng định điều gì? |
|---|---|---|
| Thiết kế đã lưu | Có cấu hình query/draft được đọc lại | Công thức, quyền và kết quả đã đúng |
| Kiểm thử đã đạt | Các ca trong scope có observed/bằng chứng khớp expected | Mọi consumer hoặc production đã đạt |
| Published kỹ thuật | Đối tượng đã qua hành động xuất bản được phép và trạng thái đã đọc lại | Người dùng cuối tìm thấy, được quyền và có kết quả đúng |
| Chấp nhận sử dụng | Chủ chỉ tiêu và đơn vị tiếp nhận duyệt đúng scope/release/consumer | Một release sau hoặc scope mới cũng tự động hợp lệ |

Bộ bàn giao tối thiểu gồm:

- Danh tính hệ/app/query/source và phiên bản cấu hình.
- Bảng trường, restriction, formula, currency/unit và total behavior.
- Input hữu hiệu, mốc nguồn/cutoff, danh tính chạy và đường consume.
- Expected từ nguồn độc lập; observed, sai lệch và bằng chứng cho mỗi ca.
- Quyết định publish/transport, người phê duyệt và người vận hành theo quy trình tổ chức.
- Khoảng trống còn mở, phụ thuộc chưa được cấp và trigger kiểm lại khi nguồn/release/quyền thay đổi.

Không đặt tên file `PASS` rồi bỏ trống observed. Không sửa số trên export để nó giống expected. Nếu publish thất bại, giữ log lỗi và trạng thái thực; bản draft cũ không tự biến thành bản đã bàn giao.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Làm theo ảnh có New của release cũ | Kết luận tenant lỗi khi đường tạo đã chuyển ứng dụng | Xác minh edition/release/app và tài liệu, chọn nhánh tạo mới được hỗ trợ |
| Chọn nguồn vì tên có Revenue hoặc tiền tố quen thuộc | Sai capability, grain hoặc nghĩa tiền | Lưu danh tính, release/capability, field mapping và phép kiểm chứng từ |
| Global filter chỉ tháng 11 nhưng kỳ trước cần tháng 10 | Previous trống/0 giả; Growth sai | Cho scope chung chứa cả hai kỳ; kiểm restriction riêng và actual input |
| Revenue đã chuyển dấu nhưng query tiếp tục nhân −1 | Tổng doanh thu âm; tỷ lệ đôi khi che lỗi | Trace một hóa đơn và credit memo từ raw signed tới source measure rồi tới query |
| Cộng hoặc lấy trung bình các Growth công ty | Tổng 80% hoặc 40% thay vì≈36,6667% | Tính lại từ Current total 205 và Previous total 150 |
| Lấy preview của tác giả làm bằng chứng phân quyền | U-A có thể nhận cả total 205 | Chạy ma trận người dùng, thử input ngoài scope và đường consume thật |
| Dùng counter hoặc SUM DISTINCT để che fanout | Mất hai dòng hợp lệ cùng amount hoặc bỏ cặp đảo | Sửa grain/cardinality/khóa ở lớp nguồn; so khóa và subtotal sau sửa |
| Nhầm Save Draft/Check/Publish với nghiệm thu | Bàn giao đối tượng có số sai hoặc chưa consume được | Lưu bốn trạng thái hồ sơ riêng cùng bằng chứng observed |
| Preview hôm sau khác rồi sửa bản R0 | Mất audit của bản công bố | Lưu cutoff và version; đối chiếu K10 rồi phát hành R1 nếu được duyệt |
| Expose service vì query chạy được trong preview | Consumer không hỗ trợ cấu trúc hoặc lộ scope | Kiểm feature restrictions, quyền và thử riêng OData/InA/client đã chọn |

## 9. Bài thực hành

### Bài 1. Chọn đường tạo thay vì đoán giao diện

Nhóm có tài liệu A của Public Edition 2608: ứng dụng Custom Analytical Queries không cho tạo mới và hướng sang Custom Analytical Queries and Services. Một ảnh B của ABAP Platform 2023 lại có New. Tenant đích chưa được ghi edition/release, tài khoản chỉ chứng minh nhìn thấy tile.

Lập bảng ít nhất năm thông tin cần xác minh, người cung cấp bằng chứng và hành động được phép trước khi tạo. Nêu một kết luận không được rút ra chỉ từ việc thấy tile.

### Bài 2. Hai kỳ cùng đúng phạm vi

Nguồn kiểm soát cùng Posted/REV/0L/VND có tháng 10 A=100/B=50; tháng 11 A=130/B=75. Query có filter chung 01/11–30/11, restriction Current tháng 11, Previous tháng 10. Preview Previous trống; một người đề nghị thay bằng 0 và Growth=0%.

Nêu lỗi cấu hình, cấu hình ý nghĩa cần sửa và bảng expected Current/Previous/Delta/Growth theo A/B/tổng. Giải thích vì sao không nên lấy trung bình hai tỷ lệ.

### Bài 3. Tổng khớp nhưng chưa đạt

Expected R0 Current có bảy khóa K03–K09, A=130/B=75/tổng205. Target T1 bỏ K03+100 và K04−100. Target T2 đủ bảy khóa nhưng chuyển công ty của K08+80/K09−5 từ B sang A. U-A chỉ được công ty A; preview của tác giả U-AB đạt tổng205.

Lập bảng target, số khóa, subtotal, total và kết luận. Đề xuất hai ca thử quyền có đầu vào và expected cụ thể; không thay scope U-A để làm số giống tác giả.

### Bài 4. Chốt bản công bố khi dữ liệu và dịch vụ chưa cùng đạt

R0 đã chốt Current A=130/B=75 và Previous A=100/B=50, tổng kỳ trước=150. R1 có thêm K10 của A với posting 30/11 và Revenue=−5, không đổi kỳ trước. Preview query mới đúng số. Nhóm muốn expose query qua một service; chưa có bằng chứng cấu trúc query được service đó hỗ trợ, chưa thử quyền consumer. Một người đề nghị đánh dấu “bàn giao SAC hoàn tất” vì Publish đã thành công.

Lập biên bản ngắn gồm kết quả R1, quyết định đối với R0, trạng thái preview/publish/service/consumer và ba ca nghiệm thu còn cần. Ghi expected khác nhau cho U-A, U-AB và U-0.

## 10. Câu hỏi tự kiểm tra

1. Vì sao không thấy New trong Custom Analytical Queries chưa đủ chứng minh hệ thống thiếu chức năng tạo truy vấn?
2. Restricted measure có thể lấy lại dữ liệu kỳ trước đã bị global filter loại khỏi tập chung không? Vì sao?
3. Counter distinct key và SUM(amount) chứng minh hai điều gì khác nhau?
4. Vì sao Publish thành công không chứng minh người dùng SAC đã được cấp đúng phạm vi?
5. Nếu Previous bằng 0, tại sao việc trả Growth=0% có thể làm người dùng hiểu sai?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** Bảng khả dĩ:

| Thông tin | Người/bằng chứng | Quyết định trước tạo |
|---|---|---|
| Product/edition/release của tenant | Người quản trị landscape, thông tin hệ thống được phép xem | Chưa chọn A hay B trước khi biết đích |
| App ID/phiên bản và đường tạo được cung cấp | Chủ ứng dụng, tài liệu đúng release | Nếu thuộc nhánh mới, dùng công cụ có phần Services theo tài liệu |
| Quyền tạo/sửa/publish của tài khoản | Nhóm IAM, role và ca thao tác được phê duyệt | Có thể dừng ở đặc tả nếu mới có quyền xem |
| Nguồn đủ điều kiện | Owner nguồn, capability/release và nguồn được value help cho phép | Không lấy nguồn unreleased chỉ vì đọc metadata được |
| Môi trường và quy trình thay đổi | Chủ môi trường/test lead, phạm vi được duyệt | Không tạo vào production chỉ vì tile mở được |
| Tên/owner và query có sẵn | Kho đối tượng trong phạm vi quyền, người quản lý báo cáo | Tránh sửa nhầm query người khác |

Tile chỉ chứng minh có một điểm truy cập hiển thị, không chứng minh quyền tạo hoặc khả năng của đúng release. Bước xác minh có thể là đọc thông tin, không phải tự cấp role.

**Bài 2.** Filter chung chỉ tháng 11 đã loại các dòng tháng 10. Trống/0 ở Previous lúc này không chứng minh kỳ trước không có doanh thu. Scope chung cần bao phủ 01/10–30/11, giữ hai restriction riêng theo cùng Posting Date. Expected:

| Hàng | Current | Previous | Delta | Growth |
|---|---:|---:|---:|---:|
| A | 130 | 100 | 30 | 30% |
| B | 75 | 50 | 25 | 50% |
| Tổng | 205 | 150 | 55 | ≈36,6667% |

Tổng từ 55/150 phản ánh trọng số base 100/50. Trung bình 40% giả định trọng số bằng nhau nên sai. Không tự chỉnh số trống thành 0 để lấp cấu hình sai.

**Bài 3.**

| Target | Khóa Current | A | B | Total | Kết luận |
|---|---:|---:|---:|---:|---|
| Expected | 7 | 130 | 75 | 205 | Baseline đầy đủ |
| T1 | 5 | 130 | 75 | 205 | FAIL đủ khóa/trace đảo; tổng khớp do cặp net-zero |
| T2 | 7 | 205 | 0 | 205 | FAIL công ty và quyền dựa vào công ty; amount không thay nên total che lỗi |

Ca quyền thứ nhất: U-A chạy input A với R0, expected 130 và tập K03–K07 ở đường chi tiết được phép, không lộ B=75/total 205. Ca thứ hai: U-A thử Company=B hoặc mở đường export/consumer cùng dữ liệu; expected không nhận dữ liệu B theo chính sách đã duyệt, không dựa vào việc UI mặc định A. Nếu dùng U-0, expected không nhận cả subtotal lẫn aggregate của tập bảo vệ; kết quả rỗng không được báo doanh thu 0.

**Bài 4.** R1 có Current A=125/B=75/tổng=200, Previous A=100/B=50/tổng=150. Delta A=25/B=25/tổng=50; Growth A=25%, B=50%, tổng≈33,3333%. Giữ R0=205 với danh tính/cutoff cũ; chỉ công bố R1 theo quy trình chấp nhận điều chỉnh. Query preview đạt phần số đã thử, Publish là trạng thái kỹ thuật đã đọc lại; service và SAC còn **chưa được nghiệm thu**.

Tham chiếu R1 theo danh tính trên đường consume dự kiến:

| Người thử | Current | Previous | Delta | Growth | Ràng buộc ngoài phạm vi |
|---|---:|---:|---:|---:|---|
| U-A | 125 | 100 | 25 | 25% | Không lộ B=75 hoặc tổng Current=200 nếu chưa được cấp |
| U-AB | 200 | 150 | 50 | ≈33,3333% | Có subtotal A/B và cùng mốc R1 để giải thích total |
| U-0 | Không được nhận | Không được nhận | Không được nhận | Không được nhận | Không diễn giải việc bị chặn/không có dữ liệu được phép thành bốn giá trị 0 |

| Ca cần thực hiện | Expected theo dữ kiện | Bằng chứng và người xác nhận |
|---|---|---|
| S-COMPAT | Kiểm query features với loại service/client dự kiến; cấu hình hỗ trợ đúng hoặc ghi blocker cụ thể | Tài liệu đúng release, đặc tả feature, thử kết nối có log; owner tích hợp |
| S-SCOPE | R1: U-A nhận 125/Previous=100/Growth=25%; U-AB nhận 200/150/≈33,3333%; U-0 không lộ dữ liệu bảo vệ | Result/context theo từng danh tính trên đường consume thật; IAM và chủ chỉ tiêu |
| S-VERSION | Lần chạy consumer xác định R0 hay R1, input/cutoff/release và phương thức làm mới | Hồ sơ run và so subtotal/total, không dùng Published làm thay thế; người nhận vận hành |

Chưa có observed thì các hàng trên là kế hoạch/expected. Không đánh dấu PASS hoặc báo SAC hoàn tất.

</details>

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Tên và chức năng ứng dụng thay đổi theo release; tài liệu Public Edition mới chuyển tạo mới sang công cụ có phần Services. Cần đối chiếu tenant/app/release và quyền, không dùng ảnh cũ làm chuẩn duy nhất.
2. Không. Restriction của measure hoạt động trong phạm vi đủ điều kiện của query; nó không khôi phục các dòng đã bị điều kiện chung loại. Phải thiết kế scope đủ chứa các tập muốn so.
3. Counter kiểm số tổ hợp khóa khác nhau theo cấu hình, còn SUM kiểm lượng tiền của các dòng. Cùng số khóa vẫn có amount sai; cùng total vẫn có khóa thiếu hoặc công ty sai.
4. Publish không chứng minh connection, service feature compatibility, quyền consumer, filter hữu hiệu hoặc dữ liệu mới/cũ trên SAC. Phải thử đường tiêu thụ với danh tính và tập tham chiếu phù hợp.
5. Base 0 làm phép chia tăng trưởng không xác định theo công thức thông thường. Trả 0% có thể ngụ ý không tăng dù Current khác 0; cần quy tắc được duyệt và trạng thái không áp dụng/không xác định phù hợp runtime.

</details>

## 12. Checklist nghiệm thu query tự phục vụ

- [ ] Đã ghi tenant/hệ/client, edition/release, tên ứng dụng và đường tạo thực sự được hỗ trợ.
- [ ] Tài khoản có quyền thiết kế trong môi trường được phép; publish/transport nằm trong phạm vi đã duyệt.
- [ ] Nguồn và field mapping được xác minh, không suy capability từ tên hoặc chỉ từ preview.
- [ ] Grain, dấu, account/status, ledger và currency/unit đã có hợp đồng riêng.
- [ ] Filter chung chứa đủ các kỳ cần so; restriction không bị một lớp filter khác triệt tiêu.
- [ ] Đã lưu actual input/default/derivation, mốc dữ liệu và danh tính của lần chạy.
- [ ] Current, Previous, Delta và Growth được so ở từng công ty lẫn total, bao gồm base 0.
- [ ] Có kiểm khóa/cặp đảo và ca amount trùng; không dùng counter hoặc DISTINCT để che nguồn sai.
- [ ] Có ca dữ liệu đến muộn và hồ sơ R0/R1, không ghi đè bằng chứng bản cũ.
- [ ] Quyền U-A/U-B/U-AB/U-0 được thử theo cùng dữ liệu, kể cả tổng, chi tiết và đường export/consumer trong scope.
- [ ] Draft/Check/Preview/Published và chấp nhận sử dụng được ghi thành trạng thái có bằng chứng, không lẫn nhau.
- [ ] Service/client dự kiến đã được kiểm riêng về tính tương thích và quyền; phần chưa thử ghi rõ chưa nghiệm thu.

## 13. Ghi nhớ

Tạo query là biến một hợp đồng số liệu thành cấu hình có thể chạy và kiểm lại. Đi từ môi trường được hỗ trợ tới nguồn, trường, bộ lọc, measure và bằng chứng người dùng; không đi ngược từ một preview đẹp tới kết luận mọi thứ đã được triển khai đúng.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức được kiểm tra khi soạn bài. Phải chọn đúng product/edition/release trong SAP Help khi áp dụng; ví dụ của một bộ tài liệu không bảo đảm tenant khác đã có tính năng hay quyền tương ứng.

1. [SAP S/4HANA Cloud Public Edition — Custom Analytical Queries, bộ tài liệu mới](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/33f3a229ecfe438ca6b2053c48b4e1bb.html): tra thay đổi đường tạo mới sang Custom Analytical Queries and Services, chức năng thiết kế và zero suppression; không dùng để chứng minh nguồn thực tế.
2. [SAP S/4HANA Cloud Public Edition — Custom Analytical Queries and Services](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/4ef099d254cd4f8a96df001496f53952.html): phạm vi công cụ mới, cấu hình query và các lựa chọn service; khả năng được mô tả không thay kiểm tra feature/client trong tenant.
3. [SAP ABAP Platform — Creating Custom Queries](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/3f5b57166e584b108e1b3cba5bd08f0a.html): luồng Manage Queries/Create/Data Source, Check/Logs và bước hoàn thiện; đối chiếu theo phiên bản công cụ được cung cấp.
4. [SAP S/4HANA Cloud Public Edition — Adding Dimensions and Measures from the Data Source](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/8c521385cea647dc8a9993c3a2421711.html): phân biệt available/selected fields và các đầu vào đi cùng nguồn.
5. [SAP S/4HANA Cloud Public Edition — Configuring Fields of the Query](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/cc4f03e7e20a4542bd8c19e9b70ae039.html): tra restricted/calculated measure, counter, exception aggregation và giới hạn OData khi có characteristic structure element.
6. [SAP ABAP Platform 2021 — Defining Filters](https://help.sap.com/docs/ABAP_PLATFORM_2021/b5670aaaa2364a29935f40b16499972d/ea8f576796204d66b154b71dfa5fcafa.html): fixed/user input/default/mandatory/derivation; đây là tài liệu phiên bản 2021, cần xác minh lại tính năng trên release đích.
7. [SAP ABAP Platform 2023 — How to Create Custom Queries](https://help.sap.com/docs/ABAP_PLATFORM_NEW/b5670aaaa2364a29935f40b16499972d/b8dd49e489f347c4b3ff88c4793fd27a.html?version=202310.000): tra nhánh ứng dụng trước đó với draft/publish/preview; không áp cơ chế sinh OData của nhánh này cho mọi phiên bản mới.
8. [SAP Extensibility Explorer — Create Custom Analytical Query](https://help.sap.com/docs/SAP_EXTENSIBILITY_EXPLORER/19dfa620bb424752b7a3a967dfb5c1b4/446185e312694082994296cdb18d742f.html): ví dụ tạo query từ cube trong kịch bản sales-order, gồm tiền đề Analytics Specialist; chỉ dùng như ví dụ có phạm vi, không thay mapping nguồn doanh thu của bài.
