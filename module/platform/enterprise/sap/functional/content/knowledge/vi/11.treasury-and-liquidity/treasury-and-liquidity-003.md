# Lần theo một dòng tiền từ chứng từ nguồn đến One Exposure khi giải pháp hỗ trợ

## 1. Mục tiêu và giới hạn của việc truy vết

Một hóa đơn nhà cung cấp tạo ra nghĩa vụ chi tiền trong tương lai. Chứng từ thanh toán cho biết doanh nghiệp đã thực hiện bước thanh toán trong sổ. Xác nhận ngân hàng cho biết tiền đã biến động tại ngân hàng. Ba sự kiện này liên quan đến một nghĩa vụ, nhưng không có cùng ý nghĩa và không được cộng thành ba lần chi tiền.

Trong phạm vi SAP Functional, truy vết dòng tiền là nối được bằng chứng giữa nghiệp vụ nguồn, dữ liệu kế toán, cơ chế tích hợp và kết quả Cash Management. Sau bài học, người học cần:

- Xác định hệ thống có hỗ trợ One Exposure và nhánh tích hợp nào đang được sử dụng.
- Chọn đúng chứng từ, khoản mục và phạm vi công ty để theo dõi.
- Giải thích số tiền, chiều tiền, ngày, mức độ chắc chắn và phân loại thanh khoản của dòng.
- Phân biệt lỗi chứng từ nguồn, lỗi dẫn xuất/tích hợp và lỗi lựa chọn báo cáo.
- Chứng minh một khoản tiền không bị tính lặp qua các giai đoạn.
- Viết hồ sơ truy vết để người khác kiểm tra lại mà không phải đoán theo số tiền.

Bài học dùng tình huống giả định, tự chứa. Không có thao tác SAP thực tế được thực hiện trong bài. Các mã `LQ03`, `INV-L03`, `PAY-L03` và tên tài khoản chỉ là nhãn học tập; khi thực hành phải ghi khóa chứng từ và ID thật của sandbox.

Cụm “khi giải pháp hỗ trợ” là điều kiện cần xác minh. Không mặc định mọi hệ thống SAP ERP, SAP S/4HANA, mọi edition hoặc mọi phạm vi Cash Management đều có cùng One Exposure, cùng job hay cùng ứng dụng truy vết. Nếu hệ thống đích không hỗ trợ, ghi rõ giới hạn và thực hiện phần truy vết chứng từ nguồn đến báo cáo hiện có, không bịa một kết quả One Exposure.

## 2. One Exposure nằm ở đâu trong chuỗi dữ liệu?

SAP mô tả One Exposure from Operations là điểm tập hợp và lưu trữ dữ liệu hoạt động liên quan đến quản lý tiền và thanh khoản. Dữ liệu có thể đến từ nguồn trong cùng hệ thống hoặc từ hệ thống tích hợp, tùy kịch bản được hỗ trợ. Đây là cơ sở cho phân tích dòng tiền, không phải một chứng từ hạch toán bổ sung. [SAP Help — One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/abd32554225fea6fe10000000a423f68.html)

Có thể hình dung đường đi như sau:

```text
Nghiệp vụ và chứng từ nguồn
    ↓ dữ liệu giao dịch, khóa và liên kết
Điều kiện liên quan đến tiền / dẫn xuất phân loại
    ↓ cơ chế tích hợp đang được triển khai
Dòng tiền trong One Exposure
    ↓ bộ lọc, góc nhìn, kỳ, đồng tiền và tổng hợp
Ứng dụng Cash Management
    ↓ drill-down / mở chứng từ nguồn
Bằng chứng giải thích số liệu
```

Đường cụ thể phụ thuộc source application. Không kết luận mọi nguồn đều đi qua Flow Builder chỉ vì FI và MM có sử dụng công cụ này.

| Lớp | Ví dụ thông tin cần xem | Kết luận có thể rút ra |
| --- | --- | --- |
| Nguồn nghiệp vụ | Hóa đơn, payment, sao kê, PO hoặc giao dịch treasury | Sự kiện nào đã thực sự xảy ra |
| Kế toán/chi tiết nguồn | Company code, năm, dòng, tài khoản, trạng thái mở/clear | Nghĩa vụ và bút toán đã được ghi ra sao |
| Tích hợp/dẫn xuất | Nguồn được kích hoạt, phạm vi, chế độ cập nhật, job/log | Vì sao dữ liệu có hoặc chưa có ở đích |
| One Exposure | Nguồn gốc, tham chiếu, tiền, ngày, certainty level, liquidity item | Dòng đang biểu diễn loại dự báo hoặc thực tế nào |
| Báo cáo | View, date range, currency, grouping, snapshot, reconciliation | Vì sao người dùng nhìn thấy con số hiện tại |

Một bút toán AP đúng chưa tự chứng minh tích hợp đã cập nhật. Một dòng One Exposure đúng cũng chưa tự chứng minh báo cáo đang chọn đúng khoảng ngày. Ngược lại, một dòng không thấy ở báo cáo chưa đủ để kết luận dòng không tồn tại.

## 3. Xác nhận giải pháp hỗ trợ trước khi truy vết

### 3.1. Phiếu xác nhận phạm vi

Điền phiếu bằng thông tin của hệ thống đích, không dùng suy đoán theo tên ứng dụng:

| Nội dung | Giá trị cần ghi |
| --- | --- |
| Sản phẩm / edition / release | Tên và phiên bản thực tế |
| Phạm vi Cash Management | Chức năng đã triển khai, quyền và nội dung khả dụng |
| Hệ thống nguồn và hệ thống đích | Cùng hệ thống hay nhiều hệ thống; định danh tương ứng |
| Company code | Công ty của chứng từ và công ty trong báo cáo |
| Source application | Nguồn nghiệp vụ, ID hiển thị và ý nghĩa |
| Cơ chế cập nhật | Tích hợp trực tiếp, Flow Builder/Flow Builder Plus hoặc cơ chế được cấu hình |
| Khởi tạo dữ liệu cũ | Có cần và đã thực hiện cho nguồn/phạm vi đang thử chưa |
| Chế độ cập nhật | Cập nhật tự động, theo job hoặc deferred theo cấu hình |
| Công cụ xem chi tiết | Ứng dụng/báo cáo đọc dòng và mở chứng từ nguồn |
| Thời điểm cắt dữ liệu | Thời gian nguồn, lần xử lý và thời gian mở báo cáo |

Tài liệu SAP cho kịch bản trung tâm liệt kê nhiều nguồn như Financial Operations, MM, SD, TRM và memo records; FI và MM có yêu cầu thiết lập dữ liệu qua Flow Builder. Kích hoạt source application gắn với company code là một phần của thiết kế tích hợp. [SAP Help — Integration with Source Applications in the Central System](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/83996156f5b61d58e10000000a4450e5.html)

Không sao chép danh sách nguồn của một release thành cam kết rằng mọi nguồn đó đều sẵn có trên sandbox. Cần kiểm tra phạm vi và tài liệu đúng phiên bản.

### 3.2. Phân biệt dữ liệu cũ với thay đổi mới

Nếu chứng từ được tạo trước thời điểm kích hoạt nguồn, việc bật tích hợp cho giao dịch mới có thể chưa đủ để có dữ liệu lịch sử mong muốn. SAP có các quy trình nạp dữ liệu nguồn đã tồn tại và hướng dẫn riêng cho FI/MM. Cần xác định đúng công cụ và phạm vi trước khi yêu cầu xử lý. [SAP Help — Load Data into One Exposure from Operations Hub](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/35f1fcbbf0db4204bf5e951ddfab8666.html)

Ví dụ thực hành:

- Hóa đơn mới sau kích hoạt xuất hiện, hóa đơn cũ không xuất hiện: kiểm tra khởi tạo và phạm vi chọn dữ liệu cũ.
- Cả chứng từ mới và cũ của một company code đều không xuất hiện: kiểm tra kích hoạt nguồn, cấu hình, quyền xem và cơ chế cập nhật.
- Dòng đã có nhưng thay đổi ngày chưa phản ánh: kiểm tra sự kiện cập nhật, thời điểm xử lý và chế độ deferred.
- Dòng có ở ứng dụng chi tiết nhưng không có trong báo cáo tổng hợp: chuyển sang kiểm tra bộ lọc và góc nhìn trước khi rebuild.

Không chạy một lần nạp toàn bộ để thay cho việc xác định vấn đề. Kết quả điều tra phải nêu tập chứng từ cụ thể bị ảnh hưởng.

### 3.3. Khi không có One Exposure hoặc không có quyền truy cập

Có ba kết luận khác nhau:

1. **Không được hỗ trợ trong giải pháp đích:** ghi giới hạn chức năng và dừng ở lớp bằng chứng khả dụng.
2. **Có hỗ trợ nhưng chưa triển khai/kích hoạt:** ghi điều kiện còn thiếu; chưa tuyên bố dữ liệu sai.
3. **Đã triển khai nhưng người học không có quyền xem:** yêu cầu đầu mối có quyền xác nhận dữ liệu; không diễn giải màn hình trống như số dư 0.

Bài truy vết vẫn có giá trị nếu chỉ hoàn thành được phần chứng từ nguồn và lập yêu cầu xác minh đích đủ rõ. Không cần tự tạo memo record để che khoảng trống bằng chứng.

## 4. Những thuộc tính phải đọc cùng một dòng tiền

### 4.1. Khóa nguồn và tham chiếu

Để chứng minh hai biểu diễn thuộc cùng nghĩa vụ, ưu tiên khóa và quan hệ chứng từ. Số tiền và ngày là dữ liệu kiểm tra, không phải khóa duy nhất.

Một hồ sơ nguồn nên có:

```text
Hệ thống nguồn:
Company code:
Loại đối tượng:
Số chứng từ:
Năm tài chính:
Khoản mục:
Chứng từ tiếp theo / chứng từ clearing:
Tham chiếu payment hoặc sao kê:
Thời điểm lấy bằng chứng:
```

Với đối tượng không phải chứng từ FI, dùng khóa tương ứng của nguồn đó, chẳng hạn purchasing document/item hoặc transaction của treasury. Không ép mọi nguồn vào cấu trúc khóa FI.

Tại đích, ghi những trường nguồn gốc mà công cụ cho phép xem: original/origin system, source application, origin reference, document/item và flow identifier nếu có. Tên trường có thể khác giữa công cụ hoặc release. Ghi nguyên văn tên và giá trị quan sát, không tự ghép một khóa kỹ thuật từ trí nhớ.

Đặc biệt trong tích hợp nhiều hệ thống, cùng một số chứng từ có thể tồn tại ở nhiều nơi. Không được bỏ hệ thống nguồn chỉ vì công ty và số tiền giống nhau.

### 4.2. Certainty level, flow type và liquidity item

| Thuộc tính | Ý nghĩa khi điều tra | Câu hỏi dùng để kiểm tra |
| --- | --- | --- |
| Certainty level | Giai đoạn/mức độ chắc chắn của dự báo hoặc loại dòng được hệ thống xác định | Đây là công nợ, tiền đang chuyển hay actual? |
| Flow type | Phân loại liên quan đến vòng đời dòng tiền theo thiết kế SAP | Dòng được nhận diện thuộc loại tiền nào và chiều nào? |
| Liquidity item | Phân loại nguồn và mục đích sử dụng tiền cho phân tích | Khoản chi này đang được xếp vào nhóm nghiệp vụ nào? |
| Planning level | Mức phân loại dùng cho cash position/forecast theo cấu hình | Tại sao dòng vào hoặc ra khỏi phạm vi báo cáo? |
| Planning group | Phân nhóm đối tượng theo dữ liệu chủ/thiết kế | Dòng thuộc nhóm khách/nhà cung cấp nào? |
| Bank account / house bank | Nơi dự kiến hoặc thực tế tiền đi qua, khi đã biết | Dòng chưa gán ngân hàng hay đã gán sai ngân hàng? |

Không dùng các thuật ngữ thay thế nhau. Một liquidity item mang tên “Chi nhà cung cấp” không cho biết tiền đã thực chi. Một certainty level actual không tự giải thích khoản đó là mua vật tư, dịch vụ hay trả nợ.

SAP mô tả flow type là thuộc tính phân loại vòng đời và dữ liệu liên quan đến tiền để Cash Management sử dụng. Vì vậy, điều tra dòng FI phải xem khả năng nhận diện cash relevance và flow type ở nguồn, không chỉ xem bút toán có tồn tại. [SAP Help — Flow Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/952df3eabcc4429aa4a2edc8c8229577.html)

Không tự gán flow type cho mọi tài khoản để buộc dòng xuất hiện. Nếu cấu hình phân loại sai, dòng có thể xuất hiện nhưng mang ý nghĩa sai hoặc tạo tính trùng.

### 4.3. Số tiền, chiều và đồng tiền

Đọc cùng lúc:

- Số tiền ở nguồn và số tiền dòng tiền.
- Đồng tiền giao dịch và đồng tiền hiển thị.
- Dấu hoặc cột thu/chi theo giao diện.
- Tỷ giá, ngày tỷ giá và quy tắc quy đổi nếu có.
- Sự phân tách theo nhiều liquidity item hoặc account assignment.

Trong các phép tính của bài, thu được quy ước là số dương, chi là số âm. Đây là quy ước giải thích. Khi xem SAP, ghi cách giao diện thể hiện rồi quy đổi nhất quán để đối chiếu, không mặc định dấu hiển thị luôn giống bài.

Nếu một payment 24 triệu được chia thành hai dòng phân tích 15 triệu và 9 triệu, tổng 24 triệu có thể đúng. Nhưng phải chứng minh lý do chia, cùng nguồn và cùng phạm vi, không chỉ thấy hai dòng rồi kết luận trùng.

### 4.4. Các ngày khác nhau

| Ngày/thời điểm | Ý nghĩa cần xác định | Sai lầm thường gặp |
| --- | --- | --- |
| Document date | Ngày trên chứng từ nguồn theo nghiệp vụ | Dùng làm mọi ngày trong báo cáo |
| Posting date | Ngày ghi vào sổ kế toán | Coi bằng ngày ngân hàng có giá trị |
| Baseline/due date | Cơ sở và ngày đến hạn theo dữ liệu công nợ | Cho rằng hóa đơn sẽ có tiền vào/ra đúng ngày ghi sổ |
| Planning/transaction date | Ngày dùng cho dự báo theo nguồn và dẫn xuất | Bỏ qua khi lọc forecast |
| Value date | Ngày giá trị của dòng ngân hàng hoặc thông tin tương ứng | Tìm actual bằng posting date trong bộ lọc value date |
| Thời gian xử lý | Lúc tích hợp/job cập nhật dữ liệu | Nhầm với ngày nghiệp vụ |
| Snapshot date/time | Mốc dữ liệu lịch sử đang xem, nếu chức năng được bật | So snapshot cũ với trạng thái nguồn hiện tại |

Không có một công thức ngày dùng được cho mọi source application. Khi ngày không đúng kỳ vọng, kiểm tra dữ liệu điều khoản thanh toán, các trường ngày nguồn và quy tắc dẫn xuất của nhánh đang dùng.

## 5. Đường FI: chứng từ kế toán đến dòng tiền

SAP mô tả tích hợp chứng từ kế toán tạo dự báo từ receivable, payable và cash in transit; các khoản đại diện cash tạo actual. Các certainty level được tài liệu nêu gồm `REC_N`, `PAY_N`, `SI_CIT` và `ACTUAL`. Phải đọc chúng trong phạm vi tích hợp FI tương ứng. [SAP Help — Integration of Accounting Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/87d0fa56cf3a495ce10000000a4450e5.html)

| Mốc của đường FI minh họa | Dữ kiện nguồn | Diễn giải Cash Management cần kiểm tra |
| --- | --- | --- |
| Hóa đơn AP còn mở | Doanh nghiệp còn nợ supplier | Khoản chi dự báo từ payable |
| Payment đã ghi, chờ ngân hàng | AP được clear; còn tài khoản trung gian chi | Khoản tiền doanh nghiệp đã khởi tạo thanh toán |
| Ngân hàng xác nhận | BANK đã giảm; trung gian được giải quyết | Khoản chi actual theo đường tích hợp chọn |
| Đảo hoặc reset | Quan hệ/trạng thái nguồn thay đổi | Dự báo và actual phải phản ánh lại đúng sự kiện |

Bảng là cách đặt câu hỏi kiểm chứng, không khẳng định mọi triển khai giữ cùng số dòng vật lý hoặc chuyển cùng một record qua tất cả mốc.

### 5.1. Vai trò của Flow Builder

Với FI/MM trong nhánh được SAP mô tả, Flow Builder xây dựng dòng có thông tin tiền, ngày và account assignment rồi đưa vào One Exposure. SAP có hướng dẫn Build Cash Flows from Operations và cấu hình vận hành. Chọn đúng phiên bản công cụ theo hệ thống đích. [SAP Help — Build Cash Flows from Operations](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/3848ad639f0c4fcaae89467ed9443fb8.html)

Đối với người làm Functional, câu hỏi hữu ích là:

1. Nguồn đã được đánh dấu và phân loại đúng để phát sinh dòng chưa?
2. Công ty và source application đã thuộc phạm vi tích hợp chưa?
3. Sự kiện nguồn mới nhất đã được cơ chế cập nhật nhận chưa?
4. Job/lần chạy có thật sự chọn chứng từ đang điều tra không?
5. Có lỗi, bỏ qua hoặc hạn chế theo chế độ cập nhật không?
6. Dòng đã tạo mang thuộc tính nào, và báo cáo đang tiêu thụ góc nhìn nào?

Một trạng thái job “Finished” không trả lời được sáu câu này. Có thể job hoàn tất nhưng không chọn chứng từ, không có dữ liệu đủ điều kiện hoặc có thông báo chi tiết cần xử lý.

SAP có các thiết lập riêng cho Flow Builder và Flow Builder Plus; việc chuyển sang mô hình tối ưu trong tài liệu được mô tả có những điều kiện và giới hạn. Không thay chế độ nền tảng chỉ để xử lý một dòng thiếu. [SAP Help — Customize the Flow Builder](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/08fc676e23aa4a7ab038c2e435209506.html?locale=en-US&state=PRODUCTION&version=2023.latest)

### 5.2. Tần suất cập nhật không phải lời hứa tức thì

Dù One Exposure hỗ trợ tập hợp dữ liệu phục vụ hoạt động, kết quả người dùng nhìn thấy còn phụ thuộc job, chế độ cập nhật, nguồn và thời điểm đọc. Khi kiểm thử, ghi ít nhất:

```text
T0: chứng từ nguồn đã lưu/ghi sổ
T1: sự kiện/job được tiếp nhận
T2: xử lý hoàn tất và log đã đọc
T3: mở lại ứng dụng chi tiết
T4: chạy lại báo cáo với cùng bộ lọc
```

Nếu T3 trước T2, màn hình cũ chưa đủ để kết luận lỗi. Nếu T2 đã xong nhưng không chọn đúng chứng từ, chờ thêm cũng không giải quyết được vấn đề.

Ở các release có Cash Register, cần ghi cả trạng thái bật chức năng và đường chuyển sang One Exposure. SAP có configuration activity ánh xạ trường từ Cash Register sang One Exposure cho nguồn accounting. Không coi Cash Register và One Exposure là một bảng duy nhất hoặc bỏ qua bước mapping trong hệ thống đã dùng cơ chế đó. [SAP Help — Define Field Extension and Mapping from Cash Register to One Exposure](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/9bfe4214c7c948e88a41d36c474e4ba7.html)

Bài không yêu cầu bật hoặc khởi tạo Cash Register. Nếu sandbox chưa dùng chức năng này, ghi “không áp dụng” sau xác nhận.

### 5.3. Một chứng từ có thể tạo nhiều dòng

Không thiết kế tiêu chí nghiệm thu “một invoice phải bằng đúng một dòng One Exposure”. Dòng có thể được phân tách theo đặc điểm nguồn, tài khoản đối ứng hoặc chiều phân tích được triển khai. Ngoài ra, các góc nhìn khác nhau có thể có biểu diễn khác.

Tiêu chí kiểm chứng tốt hơn:

- Tập dòng đúng phạm vi và đúng góc nhìn liên kết được về nguồn.
- Tổng tiền đúng đồng tiền và đúng dấu.
- Mỗi phần phân tách có lý do và account assignment giải thích được.
- Dự báo còn hiệu lực phù hợp với trạng thái nghĩa vụ.
- Không cộng đồng thời biểu diễn trung gian và actual như các khoản chi độc lập.

Nếu chỉ đếm số record hoặc tìm một dòng bằng đúng 24 triệu, có thể bỏ sót một trường hợp chia dòng hợp lệ.

## 6. Tình huống thực hành LQ03: theo một khoản chi 24 triệu

### 6.1. Dữ kiện

Ca giả định theo dõi đúng một nghĩa vụ chi của công ty `LQ03`:

| Dữ kiện | Giá trị |
| --- | --- |
| Đồng tiền | VND; không có quy đổi trong ca |
| Số dư ngân hàng đầu | 100.000.000 |
| Supplier | S-L03 |
| Hóa đơn học tập | INV-L03, 24.000.000 |
| Ngày ghi sổ invoice | 15/12/2026 |
| Ngày đến hạn và planning date dự kiến của invoice trong ca | 20/12/2026 |
| Payment học tập | PAY-L03 |
| Ngày ghi payment | 19/12/2026 |
| Ngày giá trị dự kiến payment | 20/12/2026 |
| Sao kê xác nhận chi | BS-L03, dòng 01 |
| Ngày sao kê / posting / value date dùng trong ca | 20/12/2026 |
| Phân loại thanh khoản mong muốn | Chi dịch vụ vận hành, nhãn học tập LQ-SERVICE |

Giả định bổ sung:

- Hóa đơn đã đủ căn cứ ghi nhận; không có thuế, phí, chiết khấu, withholding hay tỷ giá trong ca.
- Không có PO/MM forecast hoặc memo record cho cùng nghĩa vụ trong ca chính.
- Payment thanh toán toàn bộ invoice và clear invoice trong AP.
- Payment ghi qua tài khoản trung gian `CL-OUT`; BANK chỉ giảm khi xử lý xác nhận ngân hàng.
- Nguồn accounting đã được tích hợp; dữ liệu và chế độ cập nhật đủ để kiểm thử.
- Chỉ chọn một thiết kế actual phù hợp, không đồng thời đưa cùng khoản chi qua hai nguồn mà chưa có kiểm soát trùng.
- Các dữ kiện ngày là yêu cầu của ca học, không phải công thức dẫn xuất ngày mặc định cho mọi hệ thống SAP.

Các tài khoản ký hiệu:

| Nhãn | Chức năng |
| --- | --- |
| EXP-SERVICE | Chi phí dịch vụ vận hành |
| AP-S | Công nợ supplier S-L03 |
| CL-OUT | Trung gian tiền chi |
| BANK | Tài khoản G/L ngân hàng chính |

Người học phải ghi số tài khoản và khóa chứng từ thực tế trước chạy. Không tạo chứng từ thật chỉ bằng việc nhập các nhãn trên.

### 6.2. Mốc kiểm tra

```text
M0: Trước invoice
    BANK = 100 triệu

M1: Sau invoice 15/12 và sau cập nhật Cash Management
    Nghĩa vụ phải trả = 24 triệu

M2: Sau payment 19/12 và sau cập nhật Cash Management
    Invoice đã clear; tiền chi còn chờ ngân hàng

M3: Sau xác nhận ngân hàng 20/12 và cập nhật Cash Management
    BANK = 76 triệu; kiểm tra hết dự báo tương ứng
```

Đây là các lần quan sát tại thời điểm khác nhau. Không lấy số liệu M1, M2, M3 cộng với nhau thành một kỳ chi.

### 6.3. Đề bài

Trước khi xem phần tự đối chiếu, thực hiện:

1. Viết bút toán ở M1, M2 và M3.
2. Cho biết khoản chi tại mỗi mốc là payable forecast, cash in transit hay actual theo giả định.
3. Lập danh sách khóa cần ghi ở nguồn và thuộc tính cần đọc tại đích.
4. Tính BANK, AP-S và CL-OUT ở từng mốc.
5. Giải thích tại sao M1 có thể có dự báo chi dù BANK chưa thay đổi.
6. Giải thích tại sao AP đã clear ở M2 chưa đủ kết luận ngân hàng đã giảm.
7. Nêu tiêu chí chứng minh M3 không còn dự báo chi 24 triệu bị tính thêm ngoài actual.
8. Lập hai cột riêng: kết quả dự kiến và kết quả quan sát trên SAP.

Nếu sandbox không có đúng các chức năng, ghi phạm vi thực hiện được và giới hạn bằng chứng. Không điền kết quả quan sát bằng cách sao chép kỳ vọng.

## 7. Tự đối chiếu tình huống LQ03

### 7.1. M1 — invoice tạo nghĩa vụ phải trả

Bút toán dự kiến:

```text
Nợ EXP-SERVICE     24.000.000
    Có AP-S                    24.000.000
```

Sau ghi sổ:

- AP-S có khoản phải trả 24 triệu còn mở.
- BANK vẫn 100 triệu.
- Chưa có khoản CL-OUT của payment trong ca.
- Theo thiết kế FI của ca, cần kiểm tra forecast chi 24 triệu, gắn invoice và ngày dự kiến 20/12.
- Certainty level thường được kiểm tra ở mốc payable của đường FI là `PAY_N`; giá trị thực tế phải ghi từ sandbox.

Hóa đơn ghi nhận nghĩa vụ chứ chưa làm ngân hàng giảm. Dự báo có mặt ở đây giúp người quản lý dự kiến nhu cầu thanh khoản trước khi tạo payment.

Nếu báo cáo forecast đang lọc ngày 15/12 trong khi dòng dùng 20/12, kết quả trống có thể đúng theo bộ lọc. Mở rộng khoảng ngày và kiểm tra trường ngày trước khi sửa Flow Builder.

Ở mốc này, chưa chắc đã biết bank account sẽ dùng để trả. Nếu thiết kế chưa dẫn xuất account, cần tìm cả nhóm chưa gán ngân hàng. Không lấy việc dòng nằm ở “Not Assigned” làm bằng chứng tự động rằng khoản phải trả không có dòng tiền.

### 7.2. M2 — payment clear AP và tạo tiền chi đang chuyển

Bút toán dự kiến:

```text
Nợ AP-S            24.000.000
    Có CL-OUT                  24.000.000
```

Trong giả định thanh toán toàn bộ, invoice được clear bằng payment. Sau đó:

- AP của invoice trong ca hết mở.
- CL-OUT có khoản Có 24 triệu chờ xác nhận ngân hàng.
- BANK vẫn 100 triệu theo đường hạch toán của ca.
- Cần kiểm tra sự chuyển tiếp từ nghĩa vụ payable sang khoản thanh toán đã khởi tạo.
- Trong đường FI tương ứng, mốc cash in transit được kiểm tra với `SI_CIT`.

Không đánh giá dự báo bằng cách tìm lại invoice trong một danh sách chỉ chọn “open payable”. Invoice đã được clear, nhưng nghĩa vụ tiền đang ở giai đoạn payment chưa được ngân hàng xác nhận.

Bằng chứng nối M1 với M2 gồm khóa invoice, payment, clearing document/quan hệ clearing và khoản CL-OUT. Chỉ trùng số tiền 24 triệu chưa đủ.

Kỳ vọng kinh tế ở M2 là một khoản chi 24 triệu đang chuyển, không phải khoản chi 48 triệu gồm invoice và payment. Nếu báo cáo đang tính cả hai, phải kiểm tra dòng nào còn hiệu lực, góc nhìn, thời điểm cập nhật và quan hệ chứng từ. Không tự xóa dòng chỉ từ việc thấy hai con số giống nhau.

### 7.3. M3 — ngân hàng xác nhận

Bút toán dự kiến:

```text
Nợ CL-OUT          24.000.000
    Có BANK                    24.000.000
```

Dòng sao kê phải khớp payment của ca; không tạo thêm một lần ghi Nợ AP-S. Sau xử lý:

- BANK còn 76 triệu.
- CL-OUT có số dư ròng của ca bằng 0; nếu quản lý open item, kiểm tra clearing riêng.
- Invoice AP vẫn được clear theo payment gốc.
- Actual chi của ca bằng 24 triệu theo đường tích hợp được chọn.
- Dự báo của cùng nghĩa vụ không được tiếp tục cộng thêm như một khoản chi tương lai độc lập.

Không mặc định record M2 bị xóa vật lý hoặc record M1 đổi trực tiếp thành M3. Điều cần chứng minh là dữ liệu hiện hành và cách báo cáo xử lý vòng đời không còn tính thêm một nghĩa vụ đã được thực hiện. Với dữ liệu lịch sử hoặc snapshot, các biểu diễn cũ có thể vẫn được quan sát theo thiết kế.

### 7.4. Bảng số dư kế toán

Đơn vị: triệu VND. Bảng chỉ tính phần thuộc ca LQ03.

| Mốc | BANK | AP-S của invoice | CL-OUT của payment | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| M0 | Nợ 100 | 0 | 0 | Chưa tạo nghĩa vụ |
| M1 | Nợ 100 | Có 24, mở | 0 | Có khoản phải trả |
| M2 | Nợ 100 | 0, invoice đã clear | Có 24 | Đã ghi payment, chờ ngân hàng |
| M3 | Nợ 76 | 0 | 0 ròng | Ngân hàng đã giảm |

Với tài khoản quản lý open item, số dư ròng 0 chưa tự chứng minh các khoản mục trung gian đã được clear. Ghi cả trạng thái khoản mục và chứng từ clearing.

### 7.5. Bảng diễn giải dòng tiền

| Mốc quan sát | Biểu diễn kinh tế cần kiểm chứng | Tiền quy ước của ca | Ngày cần kiểm tra |
| --- | --- | ---: | --- |
| M1 | Payable forecast | -24.000.000 | Dự kiến 20/12 |
| M2 | Self-initiated cash in transit | -24.000.000 | Dự kiến value date 20/12 |
| M3 | Actual outflow | -24.000.000 | Value date 20/12 của ca |

Đây là ba ảnh chụp theo thời điểm, không phải ba dòng chi mới cần cộng dồn.

Phép kiểm tra cuối:

```text
Tiền thực chi của ca = 24.000.000

BANK đầu 100.000.000
- actual chi 24.000.000
= BANK cuối 76.000.000
```

Nếu cộng -24 triệu ở M1, -24 triệu ở M2 và -24 triệu ở M3 thành -72 triệu, người đọc đang cộng các giai đoạn của một khoản chi. Kết quả 28 triệu không khớp bản chất nghiệp vụ hoặc BANK của ca.

Tương tự, 76 triệu là số dư cuối, không phải một dòng tiền thu 76 triệu. Không cộng số dư mở, dòng thu/chi và số dư đóng như ba nhóm dòng giao dịch ngang hàng.

## 8. Thực hiện truy vết trên hệ thống hỗ trợ

### 8.1. Bắt đầu từ chứng từ nguồn

Mở invoice cần theo dõi và ghi:

- Company code, năm tài chính, số chứng từ, khoản mục.
- Supplier và số tiền/đồng tiền.
- Tài khoản liên quan, ngày ghi sổ, dữ liệu đến hạn và trường planning có thể xem.
- Trạng thái mở/cleared, payment block hoặc thông tin nghiệp vụ có liên quan.
- Chứng từ thanh toán/clearing sau đó, nếu có.
- Các chứng từ đảo hoặc thay đổi ảnh hưởng ca.

Kiểm tra đúng đối tượng trước khi tìm dòng. Nếu hai invoice có cùng tham chiếu nhà cung cấp, không được chọn tùy một invoice bằng số tiền.

### 8.2. Tìm từ báo cáo đến dòng chi tiết

Cash Flow Analyzer hỗ trợ xem tổng hợp và chi tiết cash position, liquidity forecast và actual cash flows; ứng dụng cho phép điều hướng sang Check Cash Flow Items. SAP cũng phân biệt cash position tính từ dữ liệu One Exposure với số dư ngân hàng dựa trên sao kê ở công cụ chuyên biệt. [SAP Help — Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html)

Khi mở báo cáo, ghi bộ lọc trước:

```text
Report / variant:
Company code:
Khoảng ngày và loại ngày:
Currency / cách quy đổi:
Cash Flow View for Accounting:
Certainty level:
Bank account / nhóm chưa gán:
Liquidity item / hierarchy:
Snapshot time nếu có:
Reconciliation result nếu có:
Các bộ lọc khác:
```

Sau đó drill-down từ con số cần giải thích. Không đổi nhiều bộ lọc cùng lúc rồi kết luận nguyên nhân; thay một yếu tố, quan sát và ghi lại.

Một ví dụ kiểm tra có chủ đích:

1. Chọn công ty LQ03 và khoảng 15–21/12/2026.
2. Dùng VND để tránh chênh do quy đổi trong ca.
3. Xem đủ certainty level cần cho mốc đang thử.
4. Đưa cả dòng chưa gán ngân hàng vào phạm vi nếu invoice chưa biết account.
5. Mở chi tiết của -24 triệu.
6. Đối chiếu khóa và thuộc tính nguồn, không chỉ dấu tiền.

Đây là lựa chọn học tập. Trường lọc và giá trị cụ thể phải theo khả năng thực có của ứng dụng.

### 8.3. Dùng ứng dụng chi tiết

Check Cash Flow Items cho phép xem nguồn gốc và thông tin chứng từ, ngân hàng, account assignment; có khả năng điều hướng về source application theo nguồn. Điều này hỗ trợ kiểm tra từ con số tổng hợp đến nghiệp vụ gốc. [SAP Help — Check Cash Flow Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/c76d8054f87c033de10000000a441470.html)

Trong mỗi tập dòng tìm được, ghi:

| Nhóm | Bằng chứng cần lấy |
| --- | --- |
| Nhận diện | Source/original system, source application, tham chiếu chứng từ/khoản mục |
| Giá trị | Amount, transaction currency, dấu/chiều, tổng sau phân tách |
| Thời gian | Ngày dùng để hiển thị, value/planning date và posting date liên quan |
| Giai đoạn | Certainty level, flow type và trạng thái liên quan |
| Phân loại | Liquidity item, planning level/group |
| Ngân hàng | House bank, account ID, bank account hoặc trạng thái chưa gán |
| Vòng đời | Chứng từ trước/sau, clearing, reversal, reconciliation nếu áp dụng |

Nếu không có một trường cần thiết trên layout hiện tại, kiểm tra tùy chọn cột, phần details hoặc công cụ khác được cho phép. Không tự điền giá trị suy ra như một trường đã quan sát.

### 8.4. Đọc job và log để nối khoảng trống

SAP có app Schedule Jobs for Flow Builder, F3804, cho công việc theo template và lịch; tài liệu mô tả việc xây dựng dòng và lưu kết quả ở One Exposure. Cần chọn đúng mục đích và template của hệ thống đang dùng. [SAP Help — Schedule Jobs for Flow Builder](https://help.sap.com/docs/SAP_S4HANA_MANUFACTURING_LOGISTICS/186460fdc35a4b64a713da9bb00deb1e/fac893e5d45749c1a1e520c5c48472fb.html)

Khi xem một lần chạy, ghi:

- Tên/ID job, template hoặc chương trình thực tế.
- Thời gian bắt đầu/kết thúc và múi giờ.
- Company code, năm, chứng từ hoặc bộ chọn thực tế.
- Kết quả tổng quát và thông báo chi tiết.
- Chứng từ ca có được chọn, bỏ qua hay lỗi.
- Thay đổi nào đã được thực hiện trước lần chạy.

Một lần chạy “thành công” trên công ty khác không phải bằng chứng cho invoice LQ03. Một log không có lỗi cũng chưa chứng minh liquidity item đúng nghiệp vụ.

Không chạy mass rebuild vì một lần tìm báo cáo không thấy dòng. Trước hết hoàn thành kiểm tra nguồn, cấu hình phạm vi và bộ lọc.

### 8.5. Nếu có Document Chain Tracing

Ở release hỗ trợ, Document Chain Tracing for Cash Flow, app F7690, tạo kết quả phân tích chuỗi cho một accounting start item và có thể giúp giải thích phân chia tiền/liquidity item. SAP lưu ý kết quả này được tạo mới phục vụ phân tích, có thể không giống dữ liệu đang lưu do thời điểm, aggregation hoặc update mode. [SAP Help — Document Chain Tracing for Cash Flow](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/49360593105b472da514650909837689.html)

Vì vậy:

- Ghi start item, thời điểm tạo kết quả và chế độ/phạm vi liên quan.
- So sánh với cùng chứng từ và cùng góc nhìn Liquidity Analysis.
- Nếu trace mới đúng nhưng báo cáo cũ khác, điều tra cập nhật và thời điểm trước khi sửa nguồn.
- Không coi trace là bằng chứng tự động rằng dòng hiện hành trong One Exposure đã được thay thế.
- Không bắt người học tìm app này trên release không hỗ trợ.

Công cụ tracing bổ sung bằng chứng; hồ sơ nguồn và kiểm tra số tiền vẫn cần thiết.

## 9. Cách phát hiện và giải thích chênh lệch

### 9.1. Phân biệt bốn kiểu thiếu dữ liệu

| Hiện tượng | Chưa đủ để kết luận | Kiểm tra tiếp |
| --- | --- | --- |
| Báo cáo không có dòng | One Exposure không có dữ liệu | Bộ lọc, ngày, view, currency, snapshot, quyền |
| Chi tiết không tìm thấy bằng một số tham chiếu | Không có bất kỳ dòng nào của chứng từ | Khóa đầy đủ, source, original system, phân tách/aggregation |
| Chưa có dòng đích | Chứng từ FI sai | Kích hoạt nguồn, cash relevance, cập nhật, khởi tạo/log |
| Chứng từ nguồn chưa ghi sổ hoặc bị đảo | Chắc chắn phải có forecast như chứng từ đã ghi | Loại nguồn, trạng thái được hỗ trợ và mục đích báo cáo |

Điều tra cần giữ câu kết luận ở mức bằng chứng đã có. “Không thấy trong variant X lúc 10:05” chính xác hơn “SAP bị mất dữ liệu” khi chưa kiểm tra các lớp khác.

### 9.2. Dòng vào sai ngày

Ví dụ, invoice có planning date 20/12 nhưng báo cáo 19/12 trống. Kiểm tra:

1. Trường ngày mà báo cáo đang lọc.
2. Giá trị ngày nguồn và ngày trong dòng chi tiết.
3. Điều khoản thanh toán hoặc quy tắc dự báo của ca.
4. Thiết lập dịch ngày theo calendar trong báo cáo nếu có.
5. Snapshot hoặc dữ liệu cũ chưa cập nhật.

Chỉ khi xác định ngày dẫn xuất sai mới sửa đúng nguồn hoặc cấu hình liên quan. Không đổi posting date của chứng từ kế toán để “đưa dòng vào ngày muốn xem” nếu nghiệp vụ ghi sổ không thay đổi.

### 9.3. Dòng không có bank account

Ở giai đoạn invoice, ngân hàng chi có thể chưa được xác định trong thiết kế. Ở payment, house bank/account thường đã có cơ sở để kiểm tra. Vì thế, cùng trạng thái “Not Assigned” có thể có ý nghĩa khác ở hai mốc.

Lập câu hỏi rõ:

- Dữ liệu nguồn đã biết ngân hàng chưa?
- Dữ liệu đó có được đưa sang trường dùng cho dẫn xuất không?
- Quan hệ bank account và G/L có đúng trong phạm vi công ty không?
- Công cụ đang lọc một account cụ thể hay bao gồm chưa gán?
- Dòng đang xem là forecast, cash in transit hay actual?

SAP có KBA tổng hợp về các vấn đề One Exposure trong Cash Flow Analyzer, bao gồm bank account chưa gán và các bước kiểm tra phân loại. Dùng hướng dẫn phù hợp với triệu chứng và edition, không áp nguyên một bước rebuild cho mọi trường hợp. [SAP KBA 3614468 — Issues with One Exposure in Cash Flow Analyzer](https://userapps.support.sap.com/sap/support/knowledge/en/3614468)

### 9.4. Đúng tiền nhưng sai liquidity item

Tổng -24 triệu đúng chưa đủ. Nếu dịch vụ vận hành bị xếp vào trả nợ vay, dự báo nguồn sử dụng tiền đã sai.

Cần lần theo:

- Account assignment và phân loại trên chứng từ nguồn.
- Quy tắc/query/default của đường dẫn xuất thực tế.
- Quan hệ chứng từ đối ứng và chuỗi clearing dùng cho phân tích.
- Điều kiện dừng/giới hạn tracing nếu được cấu hình.
- Bất kỳ điều chỉnh thủ công hoặc enhancement nào có áp dụng.

Không thay liquidity item chỉ để đẹp báo cáo rồi bỏ qua nguồn. Nếu được phép điều chỉnh analytical flow, phải ghi đây là thay đổi dữ liệu phân tích, phạm vi hiệu lực và tác động khi rebuild; không coi nó là sửa bút toán FI.

SAP có stop condition cho Flow Builder nhằm kiểm soát nơi dừng truy chuỗi và phân tách nhu cầu cash position/liquidity analysis. Nếu hệ thống dùng chức năng đó, cần đọc profile và phạm vi công ty khi điều tra phân loại. [SAP Help — Flow Builder: Stop Condition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/fb96a7aba1ba42508e35e96c71ad17e9.html)

### 9.5. Số tiền bị chia thành nhiều dòng

Giả sử một chứng từ nguồn 24 triệu có hai phần phân tích 15 triệu và 9 triệu. Kiểm tra:

```text
15.000.000 + 9.000.000 = 24.000.000
```

Nhưng phép cộng chỉ là điều kiện cần. Còn phải xác nhận:

- Cả hai thuộc đúng nguồn và cùng nghĩa vụ.
- Không phải một phần được lặp do hai source application.
- Hai phần có liquidity item/account assignment hợp lý.
- Không trộn transaction currency với display currency.
- Không cộng cùng dữ liệu qua hai view phân tích.

Nếu chỉ một phần 15 triệu xuất hiện, không được kết luận chứng từ bị “mất 9 triệu” trước khi tìm 9 triệu ở liquidity item, ngân hàng, ngày hoặc grouping khác.

### 9.6. Dòng forecast vẫn còn sau clearing

Đầu tiên xác nhận clearing nghiệp vụ có thật sự xảy ra và thuộc invoice đang điều tra. Sau đó kiểm tra:

1. Thời điểm cập nhật đích so với thời điểm clearing.
2. Chế độ deferred hoặc phạm vi job.
3. Source application, view và snapshot của dòng còn thấy.
4. Đây là forecast hiện hành hay dữ liệu lịch sử.
5. Reconciliation với ngân hàng có được triển khai và đang được xét không.
6. Có memo record hoặc nguồn dự báo khác cho cùng nghĩa vụ không.

Đừng reset clearing hoặc đảo payment chỉ để thử làm biến mất dòng trên báo cáo. Nếu nguồn đúng, lỗi có thể nằm ở cập nhật hoặc cách tiêu thụ dữ liệu.

## 10. Tránh tính lặp khi nhiều nguồn phản ánh cùng khoản tiền

### 10.1. FI actual và bank statement flow

Sao kê có thể vừa là căn cứ tạo chứng từ kế toán, vừa được tích hợp vào Cash Management theo một đường dữ liệu ngân hàng. Không mặc định mỗi nguồn phải đóng góp thêm một khoản chi độc lập.

SAP cảnh báo việc áp dụng đồng thời hai cách lấy cash flow từ end-of-day bank statements có thể dẫn đến dòng trùng trong ứng dụng. Cần chọn và kiểm chứng thiết kế tích hợp thực tế. [SAP Help — Cash Flows from End-of-Day Bank Statements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/0d4605c7e1c644f4b3a4dce4f4571d0f.html)

Với LQ03, actual tiền ra đúng là 24 triệu. Nếu thấy một dòng nguồn FI và một dòng nguồn BS cùng -24 triệu, không cộng thành -48 triệu ngay. Xem source, view, transfer mode, cơ chế reconciliation và cách báo cáo xét kết quả.

### 10.2. Cash flow reconciliation khác clearing kế toán

Clearing trong AP/G/L liên kết các khoản mục kế toán. Cash flow reconciliation xử lý quan hệ giữa forecast và dòng ngân hàng trong phạm vi Cash Management. Hai việc có mục đích và bằng chứng khác nhau.

Trong kịch bản SAP mô tả, báo cáo có thể ẩn forecast đã reconciled khi người dùng chọn xét kết quả reconciliation. Vì vậy, cùng dữ liệu nguồn nhưng khác tùy chọn báo cáo có thể cho danh sách dòng khác. [SAP Help — Cash Flows Reconciliation](https://help.sap.com/docs/s4hana-cloud-best-practices/advanced-cash-operations-j78-gb/cash-flows-reconciliation)

Không kết luận AP đã clear chỉ vì forecast bị ẩn. Cũng không kết luận sai kế toán chỉ vì thấy forecast khi tùy chọn xét reconciliation đang tắt. Ghi rõ tùy chọn và liên kết được bằng chứng ở cả hai lớp.

### 10.3. Memo record bù kế hoạch

Memo record có thể dùng cho dự kiến chưa được tạo từ nguồn nghiệp vụ trong thiết kế tương ứng. Nhưng khi invoice hoặc payment thật xuất hiện, cần quy trình quản lý phần kế hoạch tương ứng để tránh tính cùng nghĩa vụ hai lần.

Ví dụ độc lập: trước invoice, người dùng tạo dự kiến chi 24 triệu; sau đó invoice tạo forecast 24 triệu. Không được giả định hệ thống sẽ tự biết cả hai là một nghĩa vụ nếu thiếu quan hệ hoặc thiết kế hỗ trợ.

Hồ sơ điều tra cần ghi người tạo memo, mục đích, ngày, tham chiếu, trạng thái hiệu lực và quy trình cập nhật/đóng phần kế hoạch. Không xóa memo chỉ vì số tiền bằng invoice; có thể đó là nghĩa vụ khác.

### 10.4. Nhiều hệ thống cùng số chứng từ

Nếu công ty A trong hệ thống nguồn 1 và công ty B trong hệ thống nguồn 2 đều có chứng từ cùng số, hai dòng có thể là hai nghĩa vụ khác nhau. Ngược lại, một nghĩa vụ được gửi lại từ cùng nguồn qua hai đường tích hợp có thể tạo lặp.

Phân biệt bằng nguồn gốc và khóa đầy đủ. Thay đổi original system để làm dòng mới “hợp lệ” là thay đổi nhận diện nguồn, không phải thao tác sửa số liệu thông thường.

SAP nhấn mạnh original system là thông tin quan trọng để phân biệt flow và thay đổi nó có thể gây vấn đề dữ liệu nghiêm trọng. Việc sửa định danh nguồn phải thuộc kế hoạch tích hợp có kiểm soát, không thực hiện như một mẹo chữa báo cáo. [SAP Help — One Exposure from Operations, original system](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/abd32554225fea6fe10000000a423f68.html)

## 11. Nhánh MM và các nguồn khác

### 11.1. Trước invoice có thể đã có dự báo từ mua hàng

Trong giải pháp tích hợp MM, dòng tiền có thể bắt đầu từ purchase requisition, purchase order hoặc scheduling agreement, rồi được điều chỉnh bởi các bước tiếp theo. Số tiền và ngày dự báo cần được giải thích bằng dữ liệu MM, không chỉ tìm ở FI. [SAP Help — Materials Management in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/e35083572f376a2be10000000a441470.html)

Nhánh này không nằm trong ca chính LQ03. Nếu dùng thêm để thực hành, cần ghi rõ liên kết PO/item → invoice/item và phần nào đã được thay thế hoặc còn lại.

Ví dụ độc lập do bài học đặt ra:

```text
PO dự kiến chi 30 triệu
Invoice đã ghi cho phần 18 triệu
Phần PO còn lại dự kiến 12 triệu
```

Kỳ vọng kinh tế đơn giản trong giả định không có chênh lệch khác:

```text
Nghĩa vụ đã có invoice 18 triệu
+ phần cam kết chưa có invoice 12 triệu
= 30 triệu
```

Không cộng nguyên PO 30 triệu với invoice 18 triệu thành 48 triệu nếu chúng là cùng phạm vi mua hàng đã có quan hệ thay thế.

SAP mô tả Flow Builder Plus điều chỉnh/xóa bớt flow PR/PO theo chứng từ tiếp theo và phát sinh FI flow khi invoice receipt. Cách triển khai chi tiết phụ thuộc dữ liệu và cấu hình MM tương ứng. [SAP Help — Flow Builder Plus](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ac319d8fa4ea4624b40a58d23e3c4627/29bf3258fefb9144e10000000a4450e5.html)

Không dùng phép tính đơn giản này cho ca có thuế không được khấu trừ, thay đổi giá, invoice plan, down payment hoặc nhiều đơn vị tiền khi chưa phân tích chúng.

### 11.2. TRM và nguồn tích hợp không phải FI

Nếu theo một giao dịch treasury, cần thêm khóa deal, trạng thái giao dịch và dòng thanh toán của nguồn TRM. Không chỉ tìm journal entry vì forecast có thể tồn tại trước một bước ghi sổ tương ứng.

Nếu dữ liệu từ hệ thống bên ngoài cần quy trình release theo thiết kế, kiểm tra trạng thái đó trước khi kết luận báo cáo thiếu. SAP có ứng dụng Release Cash Flows và mô tả released/unreleased cho dữ liệu thuộc phạm vi hỗ trợ. Không áp yêu cầu release này cho mọi dòng FI nội bộ. [SAP Help — Release Cash Flows](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/3d8c5fb334a845cbacce529e84706fd5.html)

Mẫu câu kết luận phù hợp: “Flow đã đến từ nguồn X nhưng chưa được đưa vào báo cáo theo điều kiện release hiện hành”, kèm bằng chứng. Tránh câu “chứng từ chưa ghi sổ” nếu vấn đề thực tế chỉ là bước duyệt dữ liệu tiền từ nguồn tích hợp.

## 12. Bài tập mở rộng độc lập

Các ca dưới đây không cộng vào số dư cuối 76 triệu của LQ03.

### 12.1. Đề bài

**Ca A — đúng nguồn, sai ngày lọc.** Invoice AP 12 triệu ghi ngày 10/12, planning date 25/12. Người dùng mở forecast chỉ ngày 10/12 và không thấy dòng. Hãy nêu thứ tự kiểm tra trước khi yêu cầu rebuild.

**Ca B — thanh toán một phần.** Invoice 24 triệu còn mở. Doanh nghiệp thực hiện một partial payment 10 triệu, tiền chưa được ngân hàng xác nhận; không có chiết khấu hay phí. Giả định không clear invoice gốc theo cách xử lý partial payment. Hãy phân biệt số dư kinh tế còn phải chi với trạng thái từng open item và nêu dữ liệu cần kiểm tra ở Cash Management.

**Ca C — cùng số tiền, khác nguồn.** Báo cáo có hai dòng -24 triệu, một từ nguồn accounting và một memo record. Làm thế nào biết đây là tính lặp hay hai nghĩa vụ khác nhau?

**Ca D — trace mới khác flow hiện hành.** Document Chain Tracing cho liquidity item “Chi dịch vụ”, nhưng dữ liệu ứng dụng chi tiết vẫn ở “Chưa phân loại”. Chứng từ nguồn không thay đổi tiền. Có thể kết luận trace sai không? Cần so sánh thêm gì?

**Ca E — PO và invoice.** PO 40 triệu, invoice cho phần 25 triệu đã được liên kết đúng. Không thuế, không phí, không thay đổi giá. Hãy nêu tổng nghĩa vụ dự báo đơn giản trước payment và phép kiểm tra để phát hiện cộng cả PO đầy đủ với invoice.

**Ca F — payment đã clear AP nhưng chưa có sao kê.** BANK theo thiết kế vẫn 80 triệu; CL-OUT Có 7 triệu. Người dùng muốn đưa payment vào actual vì AP đã hết mở. Hãy phân tích ý nghĩa từng lớp.

**Ca G — nhiều đồng tiền.** Dòng nguồn là 1.000 EUR; báo cáo hiển thị VND. Người dùng đối chiếu số 1.000 với số VND và kết luận sai. Cần ghi những thông tin nào trước khi so sánh?

### 12.2. Gợi ý tự đối chiếu

**Ca A.** Kiểm tra loại ngày, mở rộng khoảng đến 25/12, certainty level, bank account chưa gán, view, snapshot và quyền. Tìm bằng khóa invoice trong chi tiết rồi mới điều tra tích hợp nếu thực sự không có flow. Ngày ghi sổ không tự thay planning date.

**Ca B.** Nghĩa vụ kinh tế còn chưa khởi tạo thanh toán là 14 triệu; 10 triệu đã khởi tạo đang chờ ngân hàng theo giả định. Tuy nhiên, partial payment có thể để invoice 24 triệu và khoản Nợ thanh toán 10 triệu cùng mở trên supplier, nên không chỉ đọc dòng invoice để kết luận vẫn còn phải chi 24 triệu.

Phải kiểm tra quan hệ/reference partial payment, tổng vị thế công nợ, flow của từng khoản, chế độ và cơ chế Cash Management đang dùng. Không khẳng định mọi hệ thống tự hiển thị đúng hai dòng -14 và -10. Kỳ vọng cần nghiệm thu là báo cáo cho mục đích đang xét không dự kiến thêm tổng 34 triệu vì cộng invoice nguyên 24 và payment 10 như hai nghĩa vụ độc lập.

Nếu dùng residual item thì trạng thái invoice sẽ khác partial payment; đó là một nhánh khác cần đặc tả riêng, không trộn giả định.

**Ca C.** So original system/source application, reference, chủ thể, mô tả nghiệp vụ và thời điểm. Xác định memo dùng để dự kiến chính invoice hay một khoản chi khác. Nếu cùng nghĩa vụ, thực hiện quy trình quản lý hiệu lực kế hoạch được chấp thuận và đối chiếu lại. Nếu khác nghĩa vụ, giữ cả hai dù số tiền trùng.

**Ca D.** Chưa thể kết luận. So thời điểm tạo trace với lần cập nhật flow hiện hành, view, aggregation, update mode, start item, cấu hình/enhancement và trạng thái dữ liệu. Trace phục vụ phân tích được tạo mới có thể phản ánh chuỗi hiện tại trước khi dữ liệu hiển thị cũ được cập nhật.

**Ca E.** Theo giả định đơn giản: invoice 25 triệu + phần PO còn 15 triệu = 40 triệu. Nếu báo cáo tính 65 triệu, tìm xem PO flow chưa được giảm hoặc người dùng đang cộng các biểu diễn khác thời điểm/góc nhìn. Kiểm tra quan hệ chứng từ trước khi kết luận công cụ sai.

**Ca F.** AP hết mở chỉ chứng minh xử lý công nợ theo payment. Với mô hình ghi qua trung gian, tiền đang chuyển 7 triệu và BANK chưa giảm ở sổ. Cần xác nhận ngân hàng hoặc dữ liệu cash theo định nghĩa của đường actual trước khi phân loại. Không đổi certainty level bằng mong muốn chủ quan.

**Ca G.** Ghi transaction currency, display/account currency, amount từng loại, tỷ giá, ngày và loại tỷ giá, quy tắc làm tròn và phạm vi dòng. So cùng đơn vị hoặc lập cầu nối quy đổi. Không cộng 1.000 EUR với VND như các số cùng đơn vị.

## 13. Hồ sơ truy vết để người khác kiểm chứng

### 13.1. Mẫu hồ sơ

```text
Mã ca:
Mục tiêu nghiệp vụ:
Sản phẩm / edition / release:
Hệ thống nguồn / đích:
Company code:
Thời điểm kiểm tra và múi giờ:

1. Nguồn
   Loại đối tượng:
   Khóa chứng từ + năm + khoản mục:
   Số tiền / đồng tiền:
   Trạng thái và ngày liên quan:
   Chứng từ trước / sau / clearing / đảo:

2. Đường tích hợp
   Source application:
   Phạm vi kích hoạt:
   Cơ chế / update mode:
   Lần xử lý hoặc job và bộ chọn:
   Log liên quan:

3. Dòng đích
   Trường nhận diện nguồn:
   Flow ID/tham chiếu nếu công cụ cho xem:
   Amount / currency / direction:
   Date / certainty level / flow type:
   Liquidity item / planning level / group:
   Bank account hoặc chưa gán:
   Các phần chia dòng và tổng:

4. Báo cáo
   App / variant / view:
   Bộ lọc ngày và đồng tiền:
   Snapshot / reconciliation / release nếu áp dụng:
   Số tổng hợp và tập dòng drill-down:

5. Đối chiếu
   Kỳ vọng:
   Quan sát:
   Chênh lệch:
   Nguyên nhân đã có bằng chứng:
   Việc cần làm tiếp và người phụ trách:
```

Không cần thu thập toàn bộ dữ liệu của hệ thống. Tập bằng chứng phải vừa đủ để chứng minh khoản tiền, liên kết và nguyên nhân đang điều tra.

### 13.2. Mẫu kết quả cho LQ03

| Hạng mục | Kỳ vọng | Quan sát | Kết luận |
| --- | --- | --- | --- |
| M1 invoice | AP mở 24 triệu; forecast chi theo ngày dự kiến | Người học điền | Chưa kết luận khi chưa xem |
| M2 payment | Invoice clear; CL-OUT Có 24 triệu; tiền đang chuyển | Người học điền | Kiểm tra liên kết payment |
| M3 bank | BANK 76 triệu; actual chi 24 triệu | Người học điền | Kiểm tra đúng đường actual |
| Vòng đời | Không còn tính thêm cùng nghĩa vụ trong forecast hiện hành | Người học điền | Nêu view và bộ lọc |
| Phân loại | Đúng nhóm chi dịch vụ của ca | Người học điền | Có bằng chứng dẫn xuất |
| Liên kết | Từ flow mở được hoặc xác định được đúng nguồn | Người học điền | Không dựa riêng số tiền |

Một kết luận tốt có thể viết:

> Tại mốc M3, tập dòng actual của ca trong phạm vi công ty, ngày và VND đã chọn có tổng chi 24 triệu và liên kết được đến xác nhận ngân hàng của payment. BANK còn 76 triệu. Dự báo tương ứng không được tính thêm trong báo cáo hiện hành đang xét. Các khóa và bộ lọc được ghi trong hồ sơ.

Đây là mẫu diễn đạt kỳ vọng. Chỉ dùng sau khi đã có quan sát thật; nếu chưa chạy, ghi rõ “chưa xác minh trên SAP”.

## 14. Công cụ kiểm tra và nguyên tắc xử lý lại

SAP có health check cho dữ liệu Cash Management, gồm cấu hình, dữ liệu chủ và dữ liệu giao dịch One Exposure. Kết quả hỗ trợ khoanh vùng nhưng không thay việc chứng minh một dòng cụ thể đã đúng nghiệp vụ. [SAP Help — Schedule Jobs for Health Check](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/5449de77338648df960621b90b5babbd.html)

Ở release có Flow Builder Utility Toolset, công cụ có thể hỗ trợ tìm dòng thiếu hoặc không mong đợi theo điều kiện áp dụng. SAP nêu phạm vi xét phụ thuộc source application Accounting và update mode; một kết quả không tìm thấy lỗi không bao quát mọi cấu hình. [SAP Help — Schedule Jobs for Flow Builder Utility Toolset](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/2e944ab3ee3047f7a848ffa7573b8686.html)

Thứ tự xử lý đề xuất cho một sai lệch đã xác minh:

1. Chốt chứng từ/khoản mục, số tiền và bộ lọc gây sai lệch.
2. Giữ bằng chứng trước thay đổi.
3. Sửa đúng lớp: nguồn, phân loại/dẫn xuất, mapping, cập nhật hoặc báo cáo.
4. Nếu cần xử lý lại, chọn công cụ được hỗ trợ và phạm vi nhỏ nhất đủ cho nguyên nhân.
5. Đọc log, mở lại flow và đối chiếu nguồn.
6. Kiểm tra số tiền, ngày, phân loại, các nghĩa vụ còn lại và không phát sinh tính lặp.
7. Ghi rõ những bước chỉ sửa dữ liệu phân tích và những bước đã thay đổi chứng từ kế toán.

Không xóa toàn bộ One Exposure để sửa một invoice thiếu. Không cập nhật trực tiếp bảng dữ liệu để tạo một dòng “đúng số”. Không đảo chứng từ FI đúng chỉ để thử làm mới báo cáo. Các thao tác đó làm mất quan hệ bằng chứng hoặc ảnh hưởng ngoài phạm vi điều tra.

Trường hợp thật sự cần khởi tạo/rebuild rộng phải có nguyên nhân, phạm vi, công cụ hỗ trợ, phương án kiểm chứng và người chịu trách nhiệm của dự án. Bài học này chỉ yêu cầu truy vết một khoản tiền.

## 15. Tiêu chí hoàn thành

Một lần truy vết đạt yêu cầu khi người học giải thích được bằng bằng chứng:

- Hệ thống và source application đang dùng có hỗ trợ đường dữ liệu được mô tả.
- Chứng từ nguồn được nhận diện bằng khóa đầy đủ và đúng trạng thái.
- Flow liên kết được với nguồn, kể cả khi chia thành nhiều dòng.
- Số tiền, chiều, đồng tiền và ngày có cầu nối kiểm chứng.
- Certainty level và flow type được đọc theo đúng đường tích hợp.
- Liquidity item và thông tin ngân hàng phù hợp với giai đoạn và mục đích báo cáo.
- Thời điểm cập nhật, job/log và bộ lọc được ghi đủ để tái hiện.
- Một nghĩa vụ không bị cộng nhiều lần qua invoice, payment, sao kê hoặc kế hoạch thủ công.
- Kết quả dự kiến tách khỏi quan sát thực tế và những giới hạn còn thiếu được nêu rõ.

Trong LQ03, câu chuyện kinh tế xuyên suốt là một khoản chi 24 triệu: bắt đầu là phải trả, tiếp đến là thanh toán đang chuyển, cuối cùng là actual khiến BANK từ 100 triệu còn 76 triệu. Truy vết tốt phải giải thích được sự chuyển tiếp đó và từng bằng chứng nguồn, thay vì chỉ tìm một dòng có đúng số tiền trên báo cáo.
