# Kiểm tra tham số đầu vào và chiều ngữ nghĩa của calculation view

> **Trọng tâm bài học:** Kiểm chứng giá trị tham số thực sự đến đúng nhánh dữ liệu và mỗi chỉ tiêu được đọc đúng chiều, tiền tệ, đơn vị và mức tổng hợp. **Nguyên tắc cốt lõi:** Chốt ngữ cảnh thực thi, đối chiếu từng khóa và phép tính trước khi chấp nhận tổng; một prompt đúng hay nhãn EUR không chứng minh kết quả đúng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt input parameter, variable, filter truy vấn và phạm vi quyền để chọn đúng bằng chứng kiểm thử.
2. Lập hợp đồng cho bốn tham số, phân biệt giá trị khai báo, giá trị truyền và giá trị có hiệu lực qua view con.
3. Kiểm tra vai trò attribute/measure, khóa, currency và UOM của đầu ra ở cấp dòng, sản phẩm và tổng kỳ.
4. Tính lại chuyển đổi từng dòng, biên và tỷ lệ của tổng từ fixture chín dòng; phát hiện tổng sai do ngày tỷ giá hoặc hạt tính toán.
5. Thiết kế ca biên cho thiếu/rỗng/sai đầu vào, thiếu/trùng tỷ giá và thay đổi chiều phân tích mà không che lỗi bằng số 0 hay DISTINCT.
6. Lập hồ sơ nghiệm thu phân biệt số kỳ vọng với kết quả thực thi, giữ đúng phạm vi truy cập đã được phép.

## Bối cảnh và kết quả cần đạt

Một calculation view có thể triển khai thành công, trả về số và vẫn trả lời sai câu hỏi nghiệp vụ. Người dùng chọn tháng 12 nhưng một nguồn bên dưới vẫn dùng tháng 11; cột doanh thu đã đổi sang EUR nhưng nhãn còn là USD; tổng biên lợi nhuận được tính bằng trung bình các tỷ lệ dòng. Những lỗi này thường không làm truy vấn báo lỗi cú pháp.

Trong phạm vi SAP Data Analytics, bài học tập trung vào hai hợp đồng phải kiểm chứng cùng nhau:

- **Hợp đồng đầu vào:** giá trị nào thực sự đi vào phép lọc, phép tính và nguồn dữ liệu của view?
- **Hợp đồng ngữ nghĩa:** mỗi cột đầu ra đại diện cho cái gì, được nhóm theo chiều nào và được tổng hợp ra sao?

Sau bài học, người học có thể lập bảng tham số, lần theo mapping xuống view con, kiểm tra attribute/measure và currency/unit, rồi đối chiếu một bộ chứng từ đến tổng báo cáo. Kết quả không chỉ là ảnh màn hình preview mà là một tập kiểm thử có đầu vào, số kỳ vọng và bằng chứng đủ để lặp lại.

**Phạm vi thực hành:** toàn bộ mã đối tượng, công ty, sản phẩm, chứng từ, tỷ giá và số liệu bên dưới đều giả lập. SQL chỉ minh họa truy vấn đọc dữ liệu học tập; bài không yêu cầu kết nối, triển khai hoặc thay đổi hệ thống SAP thật. Không coi các tên `TRAINING_CV_SALES`, `IP_COMPANY` hay các cột trong ví dụ là đối tượng chuẩn do SAP cung cấp.

## 1. Phân biệt bốn lớp thường bị gọi chung là “tham số”

### 1.1. Input parameter và variable không phải một khái niệm

Trong calculation view, input parameter có thể cấp giá trị cho biểu thức lọc hoặc tính toán ở trong mô hình. Variable phục vụ lựa chọn động trên attribute và được client chuyển thành điều kiện của truy vấn trên view. Vì vậy, cùng một hộp chọn ngày trên giao diện chưa chứng minh hai cách có cùng tác động. [SAP Learning: Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6), [Implementing Variables](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-variables_f5eec29a-e2a4-49f8-a748-f3330edc8a1d).

Bảng dưới là cách phân loại dùng để thiết kế kiểm thử trong bài, không phải danh sách tên trường bắt buộc của mọi công cụ SAP:

| Lớp | Câu hỏi kiểm tra | Minh họa học tập | Bằng chứng cần lấy |
|---|---|---|---|
| Input parameter | Giá trị có tham gia logic của view không? | Tiền tệ đích của phép chuyển đổi | Biểu thức/mapping và giá trị thực lúc gọi |
| Variable | Lựa chọn áp lên attribute đầu ra nào? | Chọn sản phẩm MAT-A | Attribute liên quan và điều kiện client gửi |
| Filter trong truy vấn | Kết quả bị giới hạn thêm thế nào? | `WHERE PRODUCT_ID = 'MAT-A'` | SQL cuối cùng hoặc ngữ cảnh truy vấn tương đương |
| Ngữ cảnh truy cập | Ai đang chạy và được thấy những dòng nào? | Người dùng chỉ được xem C110 | Danh tính thực thi và quyền có hiệu lực |

Một bộ lọc đầu ra có thể lấy đúng tập dòng trong ví dụ đơn giản. Nhưng nếu tham số còn chọn tỷ giá, phiên bản kế hoạch hoặc ngày hiệu lực của master data, chỉ thêm `WHERE` bên ngoài không thay thế được tác dụng đó. Đây là suy luận thiết kế kiểm thử: hãy tìm phép tính phụ thuộc vào tham số trước khi kết luận hai cách gọi tương đương.

### 1.2. Giá trị khai báo, giá trị truyền và giá trị có hiệu lực

Với từng lần chạy, tách ba thông tin:

1. **Khai báo:** kiểu dữ liệu, default, lựa chọn nhiều giá trị, value help.
2. **Truyền:** client gửi gì, có bỏ tham số hay gửi chuỗi rỗng không?
3. **Có hiệu lực:** biểu thức hoặc nguồn bên dưới cuối cùng dùng giá trị nào?

Ví dụ, giao diện hiển thị EUR, nhưng truy vấn không truyền tiền tệ đích; view con có default USD. Nếu chỉ lưu ảnh prompt, bằng chứng chưa giải thích được kết quả. Ngược lại, nếu giá trị truyền là EUR nhưng biểu thức vẫn chứa hằng `'USD'`, lỗi không nằm ở prompt.

Với input parameter đã khai báo nhưng không được sử dụng, SAP lưu ý rằng tham số có thể bị bỏ qua. Do đó, kiểm tra “tham số tồn tại trong editor” phải đi kèm kiểm tra nơi tiêu thụ nó. [SAP Learning: Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6).

### 1.3. Đừng biến lựa chọn nghiệp vụ thành cơ chế phân quyền

Analytic privilege là cơ chế hạn chế truy cập calculation view theo giá trị attribute. Việc người dùng chọn công ty trong prompt không tự xác lập quyền được xem công ty đó. [SAP Learning: Defining Analytic Privileges](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/defining-analytic-privileges_a481fe68-1d01-4eec-bcb9-27e2c1c48724).

Trong bộ kiểm thử, “chọn C220” có hai kết quả đúng khác nhau tùy người chạy: người có quyền có thể nhận dữ liệu C220; người không có quyền không được nhận các dòng C220. Cần ghi rõ danh tính và chính sách mong đợi. Không lấy việc value help không liệt kê C220 làm bằng chứng duy nhất rằng dữ liệu C220 đã được bảo vệ.

## 2. Lập hợp đồng tham số trước khi nhìn tổng số

### 2.1. Bảng tham số cho mô hình học tập

Ta kiểm tra một view báo cáo dòng bán hàng đã ghi nhận. Bốn input parameter đều nhận một giá trị:

| Tên giả lập | Kiểu thiết kế | Nghĩa nghiệp vụ | Quy tắc của bài | Nơi phải sử dụng |
|---|---|---|---|---|
| `IP_COMPANY` | NVARCHAR(4) | Mã công ty của chứng từ | C110 hoặc C220; không tự cắt khoảng trắng | Nhánh lọc chứng từ |
| `IP_DATE_FROM` | DATE | Ngày ghi nhận đầu khoảng | Bao gồm ngày bắt đầu | Nhánh lọc chứng từ |
| `IP_DATE_TO` | DATE | Ngày ghi nhận cuối khoảng | Bao gồm ngày kết thúc; không trước ngày đầu | Nhánh lọc chứng từ |
| `IP_TARGET_CURRENCY` | NVARCHAR(3) | Tiền tệ trình bày | EUR trong ca cơ sở; giá trị khác phải có quy tắc chuyển đổi | Nhánh tính số tiền báo cáo và cột tiền tệ đầu ra |

Đây là **hợp đồng mong muốn của ví dụ**, không phải cam kết rằng khai báo NVARCHAR tự kiểm tra mã công ty hợp lệ hoặc khai báo DATE tự kiểm tra thứ tự hai ngày. Với từng quy tắc, chỉ rõ nơi chịu trách nhiệm kiểm tra và thử cả đường gọi trực tiếp được phép sử dụng.

Lần kiểm thử cơ sở truyền đủ bốn tham số. Không dựa vào ngày hiện tại, công ty mặc định của tài khoản hoặc default ẩn. Khi kiểm thử default ở ca riêng, lưu chính xác default đã cấu hình và ngày giờ lần chạy.

### 2.2. Kiểm tra sự khác nhau giữa thiếu, rỗng và không hợp lệ

| Đầu vào cần thử | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Không truyền | Không có `IP_DATE_FROM` trong lệnh gọi | Default, lỗi hay xử lý khác đúng với hợp đồng đã công bố? |
| Chuỗi rỗng | `IP_COMPANY = ''` | Có bị hiểu thành không giới hạn công ty không? |
| Chuỗi có khoảng trắng | `'C110 '` | Có chuẩn hóa được quy định rõ hay bị lệch kết quả? |
| Giá trị đúng kiểu nhưng không tồn tại | `'C999'` | Không có dữ liệu hay thông báo không hợp lệ; không được tự chuyển về C110 |
| Ngày sai định dạng | `'2026-13-01'` | Bị từ chối ở đâu; có bị diễn giải theo locale không? |
| Khoảng ngày ngược | Từ 2026-12-31 đến 2026-12-01 | Không được âm thầm đổi đầu/cuối nếu hợp đồng không cho phép |
| Tham số không còn được dùng | Đổi công ty nhưng biểu thức còn hằng C110 | Phải phát hiện logic chết hoặc mapping thiếu |

Không áp đặt một thông báo lỗi chung cho mọi connector. Với đầu vào không hợp lệ, tiêu chí của bài là **không trả về một tổng trông hợp lệ cho ngữ cảnh khác**. Đường gọi nào có trách nhiệm chặn thì phải chứng minh đường gọi đó thực sự chặn.

### 2.3. Mandatory không đủ để kết luận đã có kiểm tra phía máy chủ

Tài liệu SAP về tạo input parameter có lưu ý tùy chọn Mandatory không trực tiếp quyết định việc xử lý calculation view. Không nên suy từ dấu bắt buộc trên prompt thành bảo đảm cho mọi cách gọi. Hãy thử riêng trường hợp bỏ giá trị, có default và không có default trên đúng phiên bản cùng connector đang sử dụng. [SAP Help: Create Input Parameters](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/create-input-parameters).

Ở môi trường học tập, có thể chọn chính sách “bốn tham số phải được truyền tường minh”. Khi chuyển thành yêu cầu thực tế, phải xác định lớp thực thi chính sách đó. Không viết kết luận “HANA luôn chặn” nếu mới chỉ thử hộp thoại preview.

### 2.4. Giá trị đơn và nhiều giá trị

Multiple Entries là cấu hình riêng, không phải một chuỗi tự do chứa dấu phẩy; biểu thức sử dụng cũng phải hỗ trợ đầu vào nhiều giá trị. [SAP Help: Input Parameter Properties](https://help.sap.com/docs/SAP_HANA_PLATFORM/fc5ace7a367c434190a8047881f92ed8/4245cbdf03c549fe804869ef8670eaac.html), [Create Input Parameters trong Modeling Guide cho Business Application Studio](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/e1861b1610e544cc993b4fb4b619e0d2.html).

Bài này cố ý không bật nhiều giá trị. Truyền `'C110,C220'` vào tham số đơn không được tự hiểu là hai công ty. Nếu một dự án cần nhiều công ty, phải có ca kiểm tra cách connector mã hóa danh sách, toán tử nhận danh sách, danh sách rỗng và giá trị lặp. Không tự nối chuỗi người dùng vào SQL để giả lập chức năng này.

### 2.5. Value help là đường đi khác cần kiểm thử

Value help giúp chọn mã nhưng không thay cho việc kiểm tra truy vấn chính. Với ví dụ học tập:

- Chọn C110 thì danh sách sản phẩm theo hợp đồng có thể khác C220.
- Mã và nhãn phải đi cùng nhau; không truyền nhãn “Công ty học tập 110” vào tham số nhận mã C110.
- Đổi công ty sau khi chọn sản phẩm phải kiểm tra lựa chọn cũ có còn hợp lệ không.
- Không đồng nhất “không xuất hiện trong danh sách gợi ý” với “không thể được truyền trực tiếp”.

Nếu value help dùng view riêng, phải ghi cả đầu vào của view đó. Khi danh sách gợi ý đúng nhưng dữ liệu sai, hoặc ngược lại, tách hai đường truy vấn để xác định lỗi; đừng sửa bộ lọc chính theo cảm giác từ danh sách gợi ý.

## 3. Kiểm tra chiều ngữ nghĩa: kiểu số chưa nói lên cách tổng hợp

### 3.1. Semantics là hợp đồng cho phía tiêu thụ

Semantics node mô tả vai trò và ý nghĩa cột. Các phân biệt quan trọng gồm attribute/measure, tiền có mã tiền tệ, lượng có đơn vị, cùng liên kết khóa và mô tả. Client phải sử dụng metadata phù hợp; không phải mọi cách truy vấn đều tự bảo vệ được ý nghĩa nghiệp vụ. [SAP Learning: Working with Common Features of Calculation Views](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-common-features-of-calculation-views_db0c1ca5-73de-43c3-943b-31af594e6dde).

Trong bài, “chiều” là các trục phân tích như công ty, ngày, sản phẩm và đơn vị, không phải kích thước hay chiều dài kỹ thuật của cột. Cần trả lời được: một dòng đầu ra là một dòng chứng từ, một sản phẩm trong tháng hay một công ty trong kỳ?

### 3.2. Bảng hợp đồng đầu ra của ví dụ

| Cột giả lập | Vai trò mong muốn | Ngữ nghĩa và quy tắc bài học | Lỗi phải tìm |
|---|---|---|---|
| `COMPANY_CODE` | Attribute | Mã công ty; dùng mã để phân biệt | Hai công ty bị gộp vì chỉ có nhãn |
| `POSTING_DATE` | Attribute | Ngày ghi nhận; không phải ngày tạo báo cáo | Lọc nhầm ngày chứng từ |
| `DOC_ID`, `ITEM_ID` | Attribute ở đầu ra chi tiết | Cùng công ty xác định khóa dòng trong fixture | Bỏ khóa làm không truy vết được số |
| `PRODUCT_ID` | Attribute | Mã sản phẩm | Dùng nhãn không duy nhất làm khóa |
| `DOCUMENT_CURRENCY` | Attribute | Tiền tệ gốc của số tiền chứng từ | Bị đổi nhãn thành tiền tệ đích |
| `REPORT_CURRENCY` | Attribute | Tiền tệ của số đã chuyển đổi | Thiếu hoặc khác tham số có hiệu lực |
| `UOM` | Attribute | Đơn vị của lượng | EA và KG bị cộng chung |
| `NET_DOCUMENT` | Measure | Tiền thuần gốc; chỉ cộng trong cùng tiền tệ | Cộng EUR với USD |
| `NET_REPORT` | Measure | Tiền thuần đã đổi; SUM trong cùng tiền tệ đích | Chuyển đổi thiếu nhưng vẫn báo tổng đủ |
| `COST_REPORT` | Measure | Giá vốn đã đổi cùng chính sách | Chỉ chuyển doanh thu, bỏ giá vốn |
| `MARGIN_REPORT` | Measure | `NET_REPORT - COST_REPORT`; có dấu | Biến số âm thành dương |
| `QUANTITY` | Measure | Lượng có dấu; chỉ cộng trong nhóm đơn vị phù hợp | Tổng “10” không có đơn vị |
| `MARGIN_RATE` | Chỉ tiêu tính theo ngữ cảnh | Tổng biên / tổng doanh thu, nếu mẫu khác 0 | SUM hoặc AVG tỷ lệ dòng |

Bảng này là thiết kế của fixture. Khi mở một view thật, không được tự gán ý nghĩa cho tên cột tương tự; hãy tìm hợp đồng và chứng từ nguồn của chính view đó.

### 3.3. Nhãn, khóa và cột ẩn

Hai sản phẩm khác mã có thể cùng tên “Vật tư A”. Trong bài kiểm thử, thêm hoặc chọn một ca như vậy để chứng minh báo cáo không gộp theo nhãn ngoài ý muốn. Nhãn giúp đọc, mã giúp nhận diện.

Nếu cột chứng từ được ẩn ở báo cáo tổng hợp, cần có một đường chi tiết được cấp quyền để đối chiếu. Không suy “ẩn trong danh sách trường” thành “đã loại khỏi mọi đường truy cập”. Quyền truy cập phải được kiểm tra riêng.

### 3.4. Metadata đơn vị không tự chuyển đổi số

Gắn nhãn EUR cho `NET_DOCUMENT` không làm 100 USD thành 90 EUR. Gắn đơn vị EA cho một lượng KG cũng không tạo ra hệ số chuyển đổi. Trong bài, một số tiền hợp lệ luôn có đủ bốn thành phần:

```text
Giá trị số + Tiền tệ + Quy tắc chuyển đổi + Ngữ cảnh áp dụng
```

Với số lượng, thay tiền tệ bằng đơn vị và quy tắc đổi đơn vị được duyệt. Nếu chưa có quy tắc, giữ nhóm riêng; không tự dùng giả định “một đơn vị bằng một đơn vị”.

## 4. Bộ chứng từ giả lập để tìm lỗi có chủ đích

### 4.1. Quy ước dữ liệu

Mỗi dòng dưới đây là một dòng chứng từ học tập. Các giá trị tiền đã là giá trị thập phân theo đơn vị tiền tệ thông thường; **không có quy tắc dịch dấu thập phân kiểu lưu trữ SAP** trong fixture. Dấu âm của dòng hoàn/điều chỉnh đã có sẵn trong lượng, doanh thu và giá vốn. Không nhân dấu lần nữa.

Khóa dòng là `(COMPANY_CODE, DOC_ID, ITEM_ID)`. Cột `ROW_ID` chỉ giúp người học gọi tên ca. Không giả định mẫu khóa này đủ cho mọi bảng nghiệp vụ SAP thực tế.

| ROW_ID | Công ty | DOC_ID/ITEM_ID | Ngày ghi nhận | Sản phẩm | Trạng thái | Lượng | UOM | Tiền tệ gốc | Tiền thuần | Giá vốn |
|---|---|---|---|---|---|---:|---|---|---:|---:|
| L01 | C110 | D001/10 | 2026-11-30 | MAT-A | POSTED | 2 | EA | EUR | 200.00 | 120.00 |
| L02 | C110 | D002/10 | 2026-12-01 | MAT-A | POSTED | 3 | EA | EUR | 330.00 | 210.00 |
| L03 | C110 | D003/10 | 2026-12-01 | MAT-B | POSTED | 2 | EA | USD | 100.00 | 60.00 |
| L04 | C110 | D004/10 | 2026-12-02 | MAT-A | POSTED | -1 | EA | EUR | -110.00 | -70.00 |
| L05 | C220 | D005/10 | 2026-12-01 | MAT-A | POSTED | 4 | EA | EUR | 440.00 | 280.00 |
| L06 | C110 | D006/10 | 2026-12-03 | MAT-C | POSTED | 5 | KG | EUR | 250.00 | 150.00 |
| L07 | C110 | D007/10 | 2026-12-01 | MAT-A | DRAFT | 1 | EA | EUR | 110.00 | 70.00 |
| L08 | C110 | D008/10 | 2026-12-31 | MAT-B | POSTED | 1 | EA | USD | 60.00 | 35.00 |
| L09 | C110 | D009/10 | 2027-01-01 | MAT-A | POSTED | 1 | EA | EUR | 120.00 | 75.00 |

Trạng thái POSTED là điều kiện cố định của bài, không phải input parameter. DRAFT được giữ trong dữ liệu để phát hiện việc quên điều kiện này.

### 4.2. Tỷ giá học tập

| Ngày | Từ | Sang | Hệ số nhân vào số tiền |
|---|---|---|---:|
| 2026-12-01 | USD | EUR | 0.900000 |
| 2026-12-31 | USD | EUR | 0.800000 |

Quy tắc tự đặt cho bài:

- Đổi từng dòng theo đúng ngày ghi nhận của dòng đó.
- Cùng tiền tệ nguồn và đích thì hệ số bằng 1.
- Khác tiền tệ phải tìm thấy đúng một tỷ giá theo ngày, nguồn và đích.
- Thiếu hoặc trùng tỷ giá làm kết quả không đủ điều kiện nghiệm thu; không tự đổi thành 0, 1 hay dùng tỷ giá ngày gần nhất.
- Không có quy tắc chuyển từ EUR sang USD trong fixture. Ca tiền tệ đích USD phải được coi là thiếu chính sách/dữ liệu chuyển đổi, không tự lấy nghịch đảo.

Đây không phải mô phỏng đầy đủ cơ chế chuyển đổi tiền tệ của SAP. Trong SAP HANA, chuyển đổi cần cấu hình tiền tệ nguồn/đích, ngày chuyển đổi, loại tỷ giá cùng dữ liệu tham chiếu thích hợp. Các bảng tham chiếu phục vụ chuyển đổi phải có và được cập nhật; không nên giả định một database mới đã có sẵn dữ liệu nghiệp vụ cần dùng. [SAP Learning: Implementing Currency Conversion](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-currency-conversion_b9e42abd-1708-467d-a6d7-8a61912202f7).

### 4.3. Ca cơ sở và tổng kiểm soát

Đầu vào ca cơ sở:

```text
IP_COMPANY = C110
IP_DATE_FROM = 2026-12-01
IP_DATE_TO = 2026-12-31
IP_TARGET_CURRENCY = EUR
Điều kiện cố định = STATUS = POSTED
Quyền giả định = được xem toàn bộ các dòng C110 trong fixture
```

Các dòng thuộc phạm vi là **L02, L03, L04, L06, L08**. Các dòng khác có lý do loại rõ ràng: L01 trước kỳ; L05 khác công ty; L07 chưa ghi nhận; L09 sau kỳ.

| Dòng | Tiền thuần báo cáo EUR | Giá vốn báo cáo EUR | Biên EUR |
|---|---:|---:|---:|
| L02 | 330.00 | 210.00 | 120.00 |
| L03 | 90.00 | 54.00 | 36.00 |
| L04 | -110.00 | -70.00 | -40.00 |
| L06 | 250.00 | 150.00 | 100.00 |
| L08 | 48.00 | 28.00 | 20.00 |
| Tổng kiểm soát | **608.00** | **372.00** | **236.00** |

Các kiểm tra tay:

```text
Tiền thuần EUR = 330 + 100×0.9 - 110 + 250 + 60×0.8 = 608
Giá vốn EUR   = 210 + 60×0.9 - 70 + 150 + 35×0.8 = 372
Biên EUR      = 608 - 372 = 236
Tỷ lệ biên    = 236 / 608 = 0.3881578947... = 38.81578947...%
```

Tổng lượng phải giữ hai nhóm: **5 EA** và **5 KG**. Con số `10` khi cộng hai nhóm không phải một chỉ tiêu lượng có ý nghĩa trong bài này.

## 5. Lần theo tham số qua các node và view con

### 5.1. Luồng logic cần kiểm chứng

Sơ đồ sau là thiết kế khái niệm của ví dụ, không phải file triển khai:

```mermaid
flowchart TD
    S["Chín dòng chứng từ giả lập"] --> P["Lọc công ty, ngày và POSTED"]
    IP["Bốn input parameter"] --> P
    P --> F["Tìm tỷ giá theo ngày từng dòng"]
    IP --> F
    F --> C["Tính NET_REPORT và COST_REPORT từng dòng"]
    C --> A["Tổng hợp theo các chiều được yêu cầu"]
    A --> R["Tính biên và tỷ lệ theo ngữ cảnh"]
    R --> M["Semantics: thuộc tính, chỉ tiêu, tiền tệ, đơn vị"]
    M --> O["Truy vấn hoặc báo cáo tiêu thụ"]
```

Trọng tâm không phải hình vẽ có bao nhiêu node, mà là đầu vào có đến đúng điểm cần dùng không. Trong ví dụ, `IP_TARGET_CURRENCY` không phải điều kiện “chỉ lấy chứng từ đã có tiền tệ đó”. Nếu đặt `DOCUMENT_CURRENCY = IP_TARGET_CURRENCY`, L03 và L08 bị loại thay vì được chuyển đổi.

### 5.2. Sổ mapping cho mô hình lồng nhau

Giả sử view ngoài `TRAINING_CV_SALES` gọi nguồn `TRAINING_CV_ITEMS` và nguồn chuyển đổi `TRAINING_CV_FX`. Người kiểm tra lập sổ sau từ định nghĩa thực tế:

| Đầu vào ngoài | Đích cần nhận trong thiết kế ví dụ | Giá trị ca cơ sở | Dấu hiệu mapping sai |
|---|---|---|---|
| `IP_COMPANY` | `TRAINING_CV_ITEMS.P_COMPANY` | C110 | Đổi C220 nhưng vẫn ra dòng C110 |
| `IP_DATE_FROM` | `TRAINING_CV_ITEMS.P_FROM` | 2026-12-01 | L01 còn trong kết quả |
| `IP_DATE_TO` | `TRAINING_CV_ITEMS.P_TO` | 2026-12-31 | L08 mất dù ngày cuối được bao gồm |
| `IP_TARGET_CURRENCY` | `TRAINING_CV_FX.P_TARGET` | EUR | Nhãn EUR nhưng số không chuyển đổi |
| `POSTING_DATE` của từng dòng | Ngày tra tỷ giá của chính dòng | 01/12 hoặc 31/12 | Cả hai dòng USD dùng 0.9 |

Hàng cuối là ánh xạ cột/ngày nghiệp vụ trong thiết kế, **không phải** một input parameter ngày chốt dùng chung. Đừng đưa `IP_DATE_TO` vào vị trí đó chỉ vì cùng kiểu DATE.

SAP cung cấp mapping cho nguồn dữ liệu và các đường khác như value help hoặc hàm suy dẫn. Với một view con có input parameter, cần kiểm tra mapping nguồn dữ liệu, không chỉ sự giống tên giữa hai tham số. Không coi mapping input parameter sang variable là phép thay thế tương đương. [SAP Learning: Mapping Variables and Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/mapping-variables-and-input-parameters_b5d42f5c-9915-4e6e-b071-b91fe5c9da41).

### 5.3. Kiểm tra từ dưới lên và từ trên xuống

**Từ dưới lên:** chạy nguồn học tập với C110/tháng 12, xác nhận tập năm dòng; sau đó kiểm tra các cột sau chuyển đổi. Cách này khoanh vùng lỗi của bản thân nguồn.

**Từ trên xuống:** gọi view ngoài với cùng ngữ cảnh, lần theo từng giá trị có hiệu lực. Nếu nguồn chạy riêng đúng nhưng view ngoài sai, xem mapping, hằng số, default và điều kiện bổ sung của tầng ngoài trước khi sửa logic nguồn.

Hai lần chạy phải cùng phiên bản mô hình, cùng snapshot dữ liệu và cùng phạm vi quyền. Nếu một lần dùng tài khoản kỹ thuật có toàn quyền, lần kia dùng tài khoản chỉ thấy một phần dữ liệu, chênh lệch chưa đủ để kết luận mapping hỏng.

## 6. Kiểm tra phép tổng hợp và hạt tính toán

### 6.1. Tính theo dòng trước khi cộng khi quy tắc phụ thuộc vào dòng

Hai dòng USD trong fixture dùng hai hệ số khác nhau. Vì vậy phải tính `100×0.9` và `60×0.8` trước khi cộng. Gộp 160 USD rồi dùng chung 0.9 sẽ ra 144 EUR thay vì 138 EUR; tổng báo cáo thành **614 EUR**, lệch **6 EUR**.

Đây là bằng chứng bằng số cho một quyết định mô hình hóa, không chỉ là khuyến nghị hiệu năng. SAP nhấn mạnh phải đặt calculated column ở giai đoạn trước tổng hợp khi phép tính cần hạt chi tiết. [SAP Learning: Generating Calculated Columns](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/generating-calculated-columns_ade323bc-6ab2-4667-aded-3db6c32f6586).

Không vì mục tiêu “tính sau tổng hợp cho nhanh” mà chuyển một phép tính sang hạt sai. Trước tiên chứng minh phép biến đổi đại số vẫn đúng trong điều kiện dữ liệu và ngữ cảnh đầu vào; sau đó mới đánh giá hiệu năng.

### 6.2. Tổng tỷ lệ không phải tỷ lệ của tổng

Với hai dòng ngày 01/12:

| Chỉ tiêu | L02 | L03 | Ngày 01/12 |
|---|---:|---:|---:|
| Doanh thu EUR | 330 | 90 | 420 |
| Biên EUR | 120 | 36 | 156 |
| Tỷ lệ biên | 36.363636...% | 40% | **37.142857...%** |

Tỷ lệ đúng của ngày là `156 / 420`, không phải tổng hoặc trung bình đơn giản của hai phần trăm. Với toàn kỳ, phải tính lại `236 / 608`. Không lấy trung bình tỷ lệ của các ngày để suy ra tỷ lệ tháng.

Trường hợp tổng doanh thu bằng 0 phải có quy tắc riêng. Trong bài, trả tỷ lệ không xác định, không tự đổi thành 0%. Biên 0 trên doanh thu 0 khác với biên 0 trên doanh thu 100, dù một báo cáo định dạng kém có thể hiển thị giống nhau.

### 6.3. Client có thể làm thay đổi phép tổng hợp

Khi SQL trên CUBE calculation view chỉ định `GROUP BY` cùng hàm tổng hợp, lựa chọn hàm ở truy vấn có thể ghi đè hành vi tổng hợp khai báo cho measure. Metadata aggregation attributes cũng không ngăn mọi truy vấn cộng các giá trị không tương thích. Vì vậy phải đọc truy vấn thực tế, không chỉ nhìn cấu hình Semantics. [SAP Learning: Working with Aggregation Nodes](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14).

Trong thực hành, thử ít nhất ba mức xem: tổng công ty/kỳ, theo sản phẩm và chi tiết dòng. So sánh các thành phần cộng được ở cùng tiền tệ; tính lại các tỷ lệ tại mỗi mức.

### 6.4. Bảng drill-down kỳ vọng

| Sản phẩm | Tiền thuần EUR | Giá vốn EUR | Biên EUR | Lượng | Đơn vị |
|---|---:|---:|---:|---:|---|
| MAT-A | 220.00 | 140.00 | 80.00 | 2 | EA |
| MAT-B | 138.00 | 82.00 | 56.00 | 3 | EA |
| MAT-C | 250.00 | 150.00 | 100.00 | 5 | KG |

Kiểm tra chéo: `220 + 138 + 250 = 608`; `140 + 82 + 150 = 372`; `80 + 56 + 100 = 236`.

Nếu thêm mã chứng từ vào báo cáo làm tổng từ 608 thành số khác, cần kiểm tra hạt tính toán, nhân dòng do join và việc tổng hợp lại ở client. Không mặc định lỗi chỉ do Semantics; cùng triệu chứng có thể xuất phát từ dữ liệu hoặc quan hệ join. Bằng chứng cần có là khóa dòng nào xuất hiện bao nhiêu lần trước và sau điểm nghi ngờ.

## 7. Oracle đọc độc lập cho bộ dữ liệu học tập

### 7.1. Mục đích và giới hạn

Oracle dưới đây là phép tính tham chiếu của fixture, dùng các CTE và `SELECT ... FROM DUMMY` theo kiểu SQL SAP HANA. Nó không gọi view nghiệp vụ thật, không tạo bảng và không cập nhật dữ liệu. Dữ liệu nằm ngay trong câu lệnh để người học không cần quyền đọc chứng từ doanh nghiệp.

Đây là một truy vấn tham chiếu được cung cấp để người học thực hành; các số kỳ vọng được tính từ dữ liệu đã nêu. Bài không tuyên bố đã chạy truy vấn này trên một tenant SAP cụ thể. Khi dùng trong sandbox được cấp phép, ghi phiên bản database và kết quả thực thi thực tế vào hồ sơ kiểm thử.

```sql
WITH
P AS (
    SELECT
        'C110' AS COMPANY_CODE,
        TO_DATE('2026-12-01', 'YYYY-MM-DD') AS DATE_FROM,
        TO_DATE('2026-12-31', 'YYYY-MM-DD') AS DATE_TO,
        'EUR' AS TARGET_CURRENCY
    FROM DUMMY
),
RAW_ROWS AS (
    SELECT 'L01' AS ROW_ID, 'C110' AS COMPANY_CODE,
           'D001' AS DOC_ID, '10' AS ITEM_ID,
           '2026-11-30' AS POSTING_TEXT, 'MAT-A' AS PRODUCT_ID,
           'POSTED' AS DOC_STATUS, 2 AS QTY, 'EA' AS UOM,
           'EUR' AS DOC_CURRENCY, 200.00 AS NET_DOC, 120.00 AS COST_DOC
    FROM DUMMY
    UNION ALL
    SELECT 'L02','C110','D002','10','2026-12-01','MAT-A',
           'POSTED',3,'EA','EUR',330.00,210.00 FROM DUMMY
    UNION ALL
    SELECT 'L03','C110','D003','10','2026-12-01','MAT-B',
           'POSTED',2,'EA','USD',100.00,60.00 FROM DUMMY
    UNION ALL
    SELECT 'L04','C110','D004','10','2026-12-02','MAT-A',
           'POSTED',-1,'EA','EUR',-110.00,-70.00 FROM DUMMY
    UNION ALL
    SELECT 'L05','C220','D005','10','2026-12-01','MAT-A',
           'POSTED',4,'EA','EUR',440.00,280.00 FROM DUMMY
    UNION ALL
    SELECT 'L06','C110','D006','10','2026-12-03','MAT-C',
           'POSTED',5,'KG','EUR',250.00,150.00 FROM DUMMY
    UNION ALL
    SELECT 'L07','C110','D007','10','2026-12-01','MAT-A',
           'DRAFT',1,'EA','EUR',110.00,70.00 FROM DUMMY
    UNION ALL
    SELECT 'L08','C110','D008','10','2026-12-31','MAT-B',
           'POSTED',1,'EA','USD',60.00,35.00 FROM DUMMY
    UNION ALL
    SELECT 'L09','C110','D009','10','2027-01-01','MAT-A',
           'POSTED',1,'EA','EUR',120.00,75.00 FROM DUMMY
),
FX AS (
    SELECT TO_DATE('2026-12-01','YYYY-MM-DD') AS FX_DATE,
           'USD' AS SOURCE_CURRENCY, 'EUR' AS TARGET_CURRENCY,
           CAST(0.900000 AS DECIMAL(15,6)) AS FX_RATE
    FROM DUMMY
    UNION ALL
    SELECT TO_DATE('2026-12-31','YYYY-MM-DD'), 'USD', 'EUR',
           CAST(0.800000 AS DECIMAL(15,6)) FROM DUMMY
),
SCOPED AS (
    SELECT R.*, TO_DATE(R.POSTING_TEXT,'YYYY-MM-DD') AS POSTING_DATE,
           P.TARGET_CURRENCY
    FROM RAW_ROWS R CROSS JOIN P
    WHERE R.COMPANY_CODE = P.COMPANY_CODE
      AND R.DOC_STATUS = 'POSTED'
      AND TO_DATE(R.POSTING_TEXT,'YYYY-MM-DD') >= P.DATE_FROM
      AND TO_DATE(R.POSTING_TEXT,'YYYY-MM-DD') <= P.DATE_TO
),
RATED AS (
    SELECT S.*,
           CASE WHEN S.DOC_CURRENCY = S.TARGET_CURRENCY
                THEN CAST(1 AS DECIMAL(15,6))
                ELSE F.FX_RATE END AS EFFECTIVE_RATE
    FROM SCOPED S
    LEFT JOIN FX F
      ON F.FX_DATE = S.POSTING_DATE
     AND F.SOURCE_CURRENCY = S.DOC_CURRENCY
     AND F.TARGET_CURRENCY = S.TARGET_CURRENCY
),
CONVERTED AS (
    SELECT R.*,
           NET_DOC * EFFECTIVE_RATE AS NET_REPORT,
           COST_DOC * EFFECTIVE_RATE AS COST_REPORT
    FROM RATED R
)
SELECT COMPANY_CODE, TARGET_CURRENCY,
       COUNT(*) AS ROW_COUNT,
       COUNT(*) - COUNT(EFFECTIVE_RATE) AS MISSING_FX_COUNT,
       CASE WHEN COUNT(*) = COUNT(EFFECTIVE_RATE)
            THEN SUM(NET_REPORT) END AS NET_REPORT,
       CASE WHEN COUNT(*) = COUNT(EFFECTIVE_RATE)
            THEN SUM(COST_REPORT) END AS COST_REPORT,
       CASE WHEN COUNT(*) = COUNT(EFFECTIVE_RATE)
            THEN SUM(NET_REPORT - COST_REPORT) END AS MARGIN_REPORT
FROM CONVERTED
GROUP BY COMPANY_CODE, TARGET_CURRENCY;
```

Kỳ vọng ca cơ sở: một dòng `C110 / EUR / ROW_COUNT=5 / MISSING_FX_COUNT=0 / NET_REPORT=608 / COST_REPORT=372 / MARGIN_REPORT=236`.

Hai chủ đích kiểm soát:

- `LEFT JOIN` giữ dòng khi thiếu tỷ giá để đếm lỗi; không dùng inner join làm mất dòng âm thầm.
- Các tổng tiền chỉ được trả khi không thiếu tỷ giá trong nhóm. Nếu để `SUM` tự bỏ qua giá trị NULL, một tổng thiếu dòng có thể bị hiểu nhầm là tổng hoàn chỉnh.

Oracle này giả định khóa tỷ giá duy nhất như bảng fixture. Khi mở rộng dữ liệu, phải kiểm tra `FX_DATE, SOURCE_CURRENCY, TARGET_CURRENCY` không trùng. Điều kiện đủ tỷ giá không phát hiện được tỷ giá trùng; số dòng tăng cũng phải bị coi là lỗi.

### 7.2. Các phép kiểm bổ sung dùng cùng CTE

Để kiểm tra chi tiết, giữ nguyên phần `WITH` và **thay** câu `SELECT` cuối, không nối thêm một câu lệnh tham chiếu CTE đã hết phạm vi:

```sql
SELECT ROW_ID, COMPANY_CODE, DOC_ID, ITEM_ID,
       POSTING_DATE, DOC_CURRENCY, TARGET_CURRENCY,
       EFFECTIVE_RATE, NET_REPORT, COST_REPORT
FROM CONVERTED
ORDER BY ROW_ID;
```

Để xác nhận lượng, thay câu `SELECT` cuối bằng:

```sql
SELECT UOM, SUM(QTY) AS TOTAL_QTY
FROM SCOPED
GROUP BY UOM
ORDER BY UOM;
```

Kết quả kỳ vọng: `EA = 5`, `KG = 5`. Không tạo dòng grand total cho `TOTAL_QTY` qua hai đơn vị này.

Để kiểm tra khóa dòng bị lặp sau chuyển đổi:

```sql
SELECT COMPANY_CODE, DOC_ID, ITEM_ID, COUNT(*) AS COPIES
FROM CONVERTED
GROUP BY COMPANY_CODE, DOC_ID, ITEM_ID
HAVING COUNT(*) <> 1;
```

Kỳ vọng không có dòng. Với fixture này, mọi dòng đầu vào thuộc phạm vi phải có đúng một bản sau tra tỷ giá. Không dùng `DISTINCT` để che việc một dòng bị nhân đôi.

### 7.3. Mẫu gọi calculation view đã tồn tại trong sandbox

SAP minh họa truyền input parameter qua mệnh đề `PLACEHOLDER` trong truy vấn. Tên đối tượng, tên tham số và tên cột phải khớp view đã triển khai; client còn phải hỗ trợ cách truyền tương ứng. [SAP Learning: Implementing Input Parameters](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6).

Mẫu dưới chỉ dùng nếu người học đã có view học tập với đúng hợp đồng. Nó không phải lệnh yêu cầu tạo view hoặc chạy trên hệ thống thật:

```sql
SELECT "COMPANY_CODE", "REPORT_CURRENCY",
       SUM("NET_REPORT") AS "NET_REPORT",
       SUM("COST_REPORT") AS "COST_REPORT"
FROM "TRAINING_CV_SALES" (
    PLACEHOLDER."$$IP_COMPANY$$" => 'C110',
    PLACEHOLDER."$$IP_DATE_FROM$$" => '2026-12-01',
    PLACEHOLDER."$$IP_DATE_TO$$" => '2026-12-31',
    PLACEHOLDER."$$IP_TARGET_CURRENCY$$" => 'EUR'
)
GROUP BY "COMPANY_CODE", "REPORT_CURRENCY";
```

Không thay tên object bằng một view sản xuất chỉ vì có cột tương tự. Đầu tiên xác định phạm vi được cấp quyền và hợp đồng của object đó. Khi client sinh SQL riêng, dùng truy vấn thực tế do client tạo làm bằng chứng kiểm thử thay vì chỉ lưu mẫu lệnh tay.

## 8. Ma trận kiểm thử có số kỳ vọng

Mỗi ca độc lập bắt đầu từ fixture gốc. Chỉ thay đầu vào hoặc điều kiện được ghi ở hàng tương ứng; không cộng dồn kết quả các ca.

| Mã | Thay đổi so với ca cơ sở | Kỳ vọng chính | Điều ca này phân biệt |
|---|---|---|---|
| T01 | Không đổi | 5 dòng; 608/372/236 EUR | Mốc đối chiếu |
| T02 | Công ty C220 | 1 dòng L05; 440/280/160 EUR | Tham số công ty có hiệu lực |
| T03 | Ngày từ 2026-11-30 | 6 dòng; 808/492/316 EUR | Biên đầu kỳ bao gồm |
| T04 | Ngày đến 2026-12-30 | 4 dòng; 560/344/216 EUR | L08 thuộc đúng ngày cuối kỳ |
| T05 | Từ và đến đều 2026-12-01 | 2 dòng; 420/264/156 EUR | Khoảng một ngày |
| T06 | Thêm lọc sản phẩm MAT-A | 2 dòng; 220/140/80 EUR; 2 EA | Filter attribute và dấu âm |
| T07 | Chỉ xem lượng theo UOM | 5 EA; 5 KG | Không trộn đơn vị |
| T08 | Nhóm theo sản phẩm | Ba dòng như bảng drill-down | Tổng giữ được khi đổi chiều |
| T09 | Bỏ dòng tỷ giá 31/12 trong bản dữ liệu thử | Vẫn nhận diện 5 dòng phạm vi; thiếu tỷ giá 1; không nghiệm thu tổng tiền | Không âm thầm mất L08 |
| T10 | Thêm bản sao tỷ giá 01/12 trong bản dữ liệu thử | Kiểm tra duy nhất thất bại; L03 bị nhân nếu join trực tiếp | Không che lỗi bằng DISTINCT |
| T11 | Đích USD, chưa bổ sung chính sách tỷ giá | Thiếu chuyển đổi cho các dòng EUR; không nhận tổng là hoàn chỉnh | Không coi đổi nhãn là đổi tiền |
| T12 | Công ty C999 | Không có dòng nghiệp vụ trong fixture | Không fallback sang C110 |
| T13 | Khoảng ngày ngược | Không nhận một tổng của kỳ khác; kiểm tra theo hợp đồng lớp chặn | Không tự sửa đầu vào âm thầm |
| T14 | Gọi hai lần với đầu vào tường minh giống nhau | Cùng tập dòng và giá trị trên cùng fixture/version/quyền | Tính lặp lại |

Các ca T09 và T10 là biến thể giả định của bộ dữ liệu học tập, không phải chỉ dẫn xóa hay thêm tỷ giá trên hệ thống SAP thật.

Với T12, truy vấn oracle có `GROUP BY` có thể trả về không có dòng, không phải một dòng mang số 0. Cần thống nhất cách client thể hiện “không có dữ liệu”. Một biểu đồ trống chưa đủ chứng minh công ty không tồn tại; có thể là bộ lọc khác hoặc quyền đã loại dữ liệu.

Với T11, có ba dòng EUR trong ca cơ sở không có tỷ giá sang USD theo fixture. Hai dòng vốn USD có hệ số cùng tiền tệ bằng 1. Dù có thể cộng được riêng hai dòng USD thành 160 USD, đó không phải tổng của cả phạm vi năm dòng.

## 9. Chẩn đoán chênh lệch bằng dấu vết số liệu

### 9.1. Một số tổng sai có thể nhận diện nhanh

| Quan sát trên ca cơ sở | Giả thuyết cần kiểm tra, chưa phải kết luận |
|---|---|
| 630 | Có thể cộng 470 EUR với 160 USD mà chưa chuyển đổi |
| 614 EUR | Có thể dùng 0.9 cho cả hai dòng USD |
| 470 EUR | Có thể lọc chỉ chứng từ EUR thay vì chuyển đổi |
| 718 EUR | Có thể đã lấy thêm L07 DRAFT trị giá 110 EUR |
| 808 EUR | Có thể đã lấy thêm L01 trước kỳ trị giá 200 EUR |
| 1048 EUR | Có thể đã lấy thêm C220 trị giá 440 EUR |
| 560 EUR | Có thể làm mất L08 ngày 31/12 trị giá 48 EUR |
| 608 nhưng currency ghi USD | Số đúng trong ngữ cảnh EUR, metadata hoặc nhãn sai |
| 608 nhưng số dòng sau join là 6 | Tổng có thể tình cờ đúng; phải kiểm tra nhân dòng/triệt tiêu |

Tổng giống một dấu vết không phải bằng chứng duy nhất. Ví dụ, hai lỗi cộng và trừ có thể bù nhau làm vẫn ra 608. Luôn đối chiếu cả tập khóa dòng, số dòng, tiền tệ và các thành phần trước khi nhận kết quả.

### 9.2. Trình tự khoanh vùng

1. **Khóa ngữ cảnh:** tham số tường minh, phiên bản mô hình, snapshot dữ liệu, tài khoản và connector.
2. **Kiểm tra tập dòng:** có đúng năm khóa L02/L03/L04/L06/L08 trong ca cơ sở không?
3. **Kiểm tra nguồn tiền và đơn vị:** giá trị gốc, currency, quantity và UOM có nguyên vẹn không?
4. **Kiểm tra phép tính từng dòng:** L03 phải ra 90/54 EUR; L08 ra 48/28 EUR.
5. **Kiểm tra tổng hợp:** so tổng từ chi tiết với tổng theo sản phẩm và tổng công ty.
6. **Kiểm tra metadata/client:** hàm tổng hợp, công thức tỷ lệ, nhãn currency, grand total và giá trị cache nếu có.

Nếu bước 2 đã sai, chưa cần chỉnh công thức tỷ lệ ở bước 6. Nếu bước 4 đúng nhưng bước 5 sai, so hạt tính và truy vấn tổng hợp. Nếu các giá trị đều đúng nhưng nhãn sai, vẫn phải sửa hợp đồng đầu ra; “số đúng” không bù được việc báo sai tiền tệ.

### 9.3. Null, không có dòng và số 0

Trong fixture, missing rate không phải số 0. Số 0 có thể là một giá trị hợp lệ; NULL có thể biểu thị chưa xác định; không có dòng là tình trạng khác nữa. Đừng thay tất cả bằng 0 chỉ để báo cáo đẹp hơn.

Bản ghi kiểm thử nên tách:

```text
Dòng thuộc phạm vi: 5
Dòng có tỷ giá: 4
Dòng thiếu tỷ giá: 1
Tổng tiền đủ điều kiện công bố: KHÔNG
Lý do: không chuyển đổi được L08 theo quy tắc của fixture
```

Trong trường hợp này, trả một con số cho bốn dòng rồi đặt nhãn “Tổng tháng 12” là sai về phạm vi, kể cả con số của bốn dòng được tính chính xác.

## 10. Đối chiếu giữa preview và nơi tiêu thụ

Một ca đúng trong Database Explorer chưa chứng minh báo cáo SAC hoặc sản phẩm dữ liệu ở tầng sau dùng cùng ngữ cảnh. Trong một dự án thực tế, kiểm tra riêng đường tiêu thụ đã được cho phép và đang thực sự dùng; không giả định các connector có cùng hỗ trợ tham số, filter và metadata.

| Điểm so | Preview/truy vấn học tập | Báo cáo tiêu thụ cần ghi |
|---|---|---|
| Nguồn | Tên và version view | Có đúng cùng nguồn/version không? |
| Công ty/kỳ/tiền tệ | Bốn giá trị tường minh | Giá trị thực gửi, default, lựa chọn đã lưu |
| Quyền | Danh tính chạy kiểm thử | Danh tính hoặc cơ chế truy cập thực |
| Mức chi tiết | Công ty, sản phẩm, dòng | Chiều đang hiện và chiều bị ẩn/lọc |
| Tổng hợp | Hàm theo từng measure | Công thức, tổng lại, tỷ lệ ở client |
| Thời điểm | Fixture/snapshot cố định | Dữ liệu live hay bản nhập theo thời điểm nào? |
| Đơn vị hiển thị | Giá trị gốc EUR | Có chia nghìn/triệu, làm tròn hoặc đổi nhãn không? |

Chênh lệch do làm tròn cũng cần định nghĩa trước. Với fixture hiện tại, mọi số tiền báo cáo đều có hai chữ số thập phân chính xác, nên không dùng “do làm tròn” để giải thích lệch 6 EUR của lỗi tỷ giá. Tỷ lệ biên có thể hiển thị 38.82% nếu quy tắc hiển thị hai số lẻ, còn đối chiếu tính toán giữ `236/608` trước làm tròn.

Trong module SAP Data Analytics, calculation view có thể nằm trong một luồng rộng hơn cùng CDS, Datasphere, BW/4HANA, Business Data Cloud hoặc SAC. Bài này không khẳng định mọi sản phẩm đó tiêu thụ trực tiếp cùng một view hay bảo toàn metadata theo cùng cách. Hợp đồng tham số và ngữ nghĩa phải được kiểm tra ở đúng ranh giới chuyển giao mà kiến trúc thực tế sử dụng.

## 11. Sản phẩm mẫu: hồ sơ nghiệm thu tham số và ngữ nghĩa

Nhóm phân tích cần bàn giao báo cáo tháng 12 của C110 bằng EUR từ chín dòng ở mục 4 và hai tỷ giá học tập. Người kiểm tra dùng hợp đồng mục 2, sổ mapping mục 5, SQL tự chứa mục 7 và ma trận mục 8 để tạo bộ bằng chứng từ đầu vào đến đầu ra. Không cần tạo hay triển khai calculation view để tính kết quả kỳ vọng; lệnh gọi view có sẵn ở mục 7.3 chỉ áp dụng trong sandbox đã được cho phép.

### 11.1. Đầu ra và hồ sơ có thể đối chiếu

Một hồ sơ ngắn nhưng có thể kiểm tra lại nên gồm:

```text
Mã ca: T01
Mô hình: TRAINING_CV_SALES, phiên bản học tập được xác định
Dữ liệu: fixture chín dòng trong bài, không phải dữ liệu doanh nghiệp
Đầu vào thực: C110; 2026-12-01; 2026-12-31; EUR
Điều kiện cố định: POSTED
Quyền: phạm vi C110 như giả định ca
Khóa dòng kỳ vọng: L02, L03, L04, L06, L08
Dòng trước/sau tra tỷ giá: 5 / 5
Thiếu tỷ giá / trùng khóa dòng: 0 / 0
Doanh thu / giá vốn / biên: 608 / 372 / 236 EUR
Lượng: 5 EA và 5 KG, không có tổng chéo đơn vị
Tỷ lệ biên: 236/608, hiển thị theo quy tắc làm tròn đã chọn
Kết quả thực thi: người học điền từ sandbox được cấp phép
Kết luận: chỉ ghi PASS sau khi đối chiếu kết quả thực với kỳ vọng
```

Không đánh dấu PASS chỉ vì view deploy thành công hoặc màn hình có số. Trước khi chấp nhận, người học phải giải thích được:

- Từng tham số có ý nghĩa gì, được dùng ở đâu và giá trị nào thực sự có hiệu lực.
- Tại sao ca cơ sở có năm dòng, không phải bốn, sáu hay toàn bộ chín dòng.
- Tại sao tiền gốc phải giữ currency, và tại sao tiền báo cáo là EUR.
- Tại sao lượng phải tách EA/KG và tỷ lệ biên phải tính lại từ các tổng.
- Tại sao đổi chiều phân tích không được tự làm biến đổi các tổng tiền cộng được.
- Thiếu dữ liệu hoặc thiếu quyền được thể hiện thế nào mà không bị ngụy trang thành số 0.

Bảng kết quả chuẩn của câu lệnh tổng hợp mục 7.1 là sản phẩm đầu ra kỳ vọng, **không phải nhật ký đã chạy SAP**:

| COMPANY_CODE | TARGET_CURRENCY | ROW_COUNT | MISSING_FX_COUNT | NET_REPORT | COST_REPORT | MARGIN_REPORT |
|---|---|---:|---:|---:|---:|---:|
| C110 | EUR | 5 | 0 | 608.00 | 372.00 | 236.00 |

Bảng này phải đi cùng năm khóa ở mục 4.3, ba dòng drill-down ở mục 6.4, hai nhóm lượng và tỷ lệ tính từ tổng trong hồ sơ. Chỉ một dòng tổng hợp chưa đủ chứng minh bảo toàn chi tiết. Hồ sơ lưu riêng kết quả kỳ vọng này với đầu ra thực tế của sandbox; không điền PASS trước khi có bằng chứng thực thi phù hợp.

### 11.2. Bốn quyết định thiết kế và lý do

| Quyết định | Vì sao chọn | Bằng chứng kiểm chứng |
|---|---|---|
| Truyền tường minh cả bốn tham số và ghi mapping tới nguồn | Default hoặc hằng số ở tầng con có thể khác prompt ngoài | T01 so với T02/T04/T05; kiểm giá trị truyền và giá trị có hiệu lực, không chỉ ảnh hộp chọn |
| Tính tiền theo từng dòng và ngày ghi nhận trước tổng hợp | Hai dòng USD dùng hai tỷ giá khác nhau; gộp trước làm mất ngày tra cứu | L03 = 90/54 EUR, L08 = 48/28 EUR; tổng 608/372, không phải 614/375.50 |
| Giữ khóa, currency và UOM trong đường đối chiếu | Đổi nhãn không đổi số, cộng khác đơn vị không có nghĩa và tổng có thể che mất dòng | Đủ năm khóa, báo cáo EUR, lượng 5 EA và 5 KG; drill-down cộng lại khớp |
| Tách tính đủ dữ liệu khỏi giá trị tổng và tính tỷ lệ sau tổng hợp | SUM bỏ NULL có thể che thiếu chuyển đổi; AVG tỷ lệ dòng không phải tỷ lệ kỳ | T09 giữ năm dòng và báo thiếu một; tỷ lệ cơ sở là 236/608, không cộng hoặc trung bình tỷ lệ |

### 11.3. Tiêu chí chấp nhận và nhánh ngoại lệ

- **Given** ca cơ sở và phạm vi C110 đã được phép, **When** lọc và chuyển đổi theo từng dòng, **Then** đúng năm khóa, không khóa lặp, không thiếu tỷ giá, đầu ra tổng hợp khớp bảng trên; các tổng sản phẩm cộng lại khớp cùng giá trị.
- **Given** ca T04 kết thúc ngày 30/12, **When** chỉ đổi ngày đến, **Then** L08 bị loại theo đúng hợp đồng; bốn dòng còn lại là 560/344/216 EUR. Đây là một ca hợp lệ khác, không dùng nó làm chuẩn cho cả tháng 12.
- **Given** biến thể T09 thiếu tỷ giá 31/12, **When** kiểm chuyển đổi, **Then** vẫn nhận diện năm dòng, một dòng thiếu tỷ giá và không công bố tổng tiền hoàn chỉnh. Ghi khóa L08 cùng ngày/nguồn/đích cần tra; không đổi NULL thành 0 hay dùng inner join để giấu dòng.
- **Given** T10 có tỷ giá trùng hoặc đầu vào sai hợp đồng ở T13, **When** kiểm điều kiện chấp nhận, **Then** không kết luận đạt từ một số tổng; ghi kiểm tra duy nhất hoặc đầu vào thất bại và chuyển đúng bên phụ trách xử lý. Không sửa dữ liệu, đảo ngày hoặc mở rộng quyền để ép kết quả khớp.

Nếu người chạy chỉ được phép thấy một phần phạm vi kỳ vọng, đây là hồ sơ **khác ngữ cảnh**, chưa phải bằng chứng nguồn mất dòng. Xác nhận lại ma trận quyền với người phụ trách; không dùng tài khoản rộng quyền hay thay cấu hình bảo vệ khi chưa được cho phép.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi công ty trên prompt nhưng vẫn thấy C110 | Mapping thiếu hoặc nguồn giữ hằng C110; đầu vào hiển thị không đến logic lọc | So T01/T02, ghi giá trị có hiệu lực ở nguồn và sửa đúng mapping trong môi trường được phép |
| Coi Mandatory hay value help là bộ chặn mọi đường gọi | Metadata/client có thể chỉ hướng dẫn nhập; giá trị thiếu hoặc sai vẫn đi qua một đường khác | Thử thiếu/rỗng/sai trên từng đường gọi được duyệt, chốt lớp chịu trách nhiệm từ chối; không suy từ ảnh prompt |
| Đặt DOCUMENT_CURRENCY bằng tiền tệ đích để thay chuyển đổi | Dòng USD bị loại nên chỉ còn 470 EUR và ba dòng, dù nhãn EUR có vẻ hợp lệ | Giữ năm dòng, chuyển từng dòng theo chính sách rồi kiểm currency đầu ra; không lọc tiền gốc để làm sạch tổng |
| Dùng một tỷ giá cho cả kỳ sau khi đã tổng hợp | Mất ngày tra cứu từng dòng; dùng 0.9 cho cả hai dòng USD tạo tổng 614 thay 608 EUR | Tính ở hạt dòng trước aggregation và đối chiếu riêng L03/L08 với hai ngày tỷ giá |
| AVG hoặc SUM các tỷ lệ biên | Tỷ lệ không cộng được; các dòng có doanh thu khác nhau bị cho trọng số sai | Tính lại SUM biên / SUM doanh thu ở đúng nhóm; mẫu 0 trả chưa xác định theo hợp đồng |
| Cộng grand total 5 EA với 5 KG thành lượng 10 | Bỏ UOM làm hai đại lượng khác đơn vị bị ghép thành số không có nghĩa | Giữ hai nhóm đơn vị hoặc có quy tắc chuyển đổi được duyệt; không sửa nhãn đơn vị để hợp thức hóa |
| Dùng inner join, COALESCE 0 hoặc DISTINCT để làm biến mất lỗi tỷ giá | Mất L08, che số chưa biết hoặc che fan-out mà chưa chứng minh đúng khóa | Dùng bằng chứng khóa/số dòng/thiếu tỷ giá/duy nhất; không nghiệm thu tổng khi kiểm soát chưa đạt |
| So preview toàn quyền với báo cáo hạn quyền rồi kết luận mất dữ liệu | Hai lần đọc khác danh tính, ngữ cảnh hoặc snapshot; chênh lệch chưa quy được cho mô hình | Khóa cùng version, snapshot, connector và phạm vi quyền được duyệt; so tập khóa trước công thức, không tự cấp thêm quyền |

## Bài thực hành

### Bài 1 (A): đọc hợp đồng và tìm lỗi

Một view học tập có bốn tham số như mục 2. Người phát triển ghi chú:

- `IP_TARGET_CURRENCY` chỉ đổi nhãn `REPORT_CURRENCY`.
- Nhánh nguồn lọc công ty bằng hằng C110.
- Tỷ giá lấy theo `IP_DATE_TO` cho mọi dòng.
- `QUANTITY` được cộng ở grand total dù có cả EA và KG.
- `MARGIN_RATE` là AVG của tỷ lệ biên từng dòng.

Hãy nêu lỗi ở từng dòng ghi chú và chọn ít nhất một ca trong ma trận để chứng minh. Không cần sửa hay triển khai bất kỳ object nào.

### Bài 2 (B): đối chiếu ba kết quả

Ba bản xuất cùng tự nhận là ca cơ sở:

1. Bản X: doanh thu 608, giá vốn 372, currency EUR, 5 dòng.
2. Bản Y: doanh thu 614, giá vốn 375.50, currency EUR, 5 dòng.
3. Bản Z: doanh thu 470, giá vốn 290, currency EUR, 3 dòng.

Bản nào phù hợp với fixture? Với hai bản còn lại, hãy đề xuất giả thuyết và bằng chứng cần kiểm tra thêm. Tính biên tương ứng nhưng không dùng việc biên “có vẻ hợp lý” làm tiêu chí nhận.

### Bài 3 (C): thay đổi đầu vào

Giữ công ty C110 và tiền tệ đích EUR. Lấy khoảng từ 01/12 đến 02/12, bao gồm cả hai ngày. Tự lập:

- Danh sách dòng chứng từ.
- Doanh thu, giá vốn, biên và lượng theo đơn vị.
- Tỷ lệ biên của khoảng ngày, tính từ tổng.
- Một lỗi có thể xảy ra nếu người kiểm tra dùng doanh thu tuyệt đối của dòng điều chỉnh thay cho doanh thu có dấu.

### Bài 4 (D): thiếu dữ liệu chuyển đổi

Trong biến thể T09, tỷ giá 31/12 không có. Một người đề nghị dùng inner join để kết quả không còn NULL. Hãy giải thích vì sao cách này không giải quyết yêu cầu đối chiếu, và nêu tối thiểu ba trường bằng chứng phải lưu.

<details>
<summary>Đáp án gợi ý cho Bài 1–4 (A–D)</summary>

**Bài 1 (A).** Chỉ đổi nhãn không chuyển đổi tiền: so L03, L08 và T01/T11. Công ty hard-code: T02 phải trả C220 nhưng lỗi vẫn lấy C110. Lấy tỷ giá theo cuối kỳ làm sai ngày nghiệp vụ: L03 sẽ dùng 0.8 thay vì 0.9 trong fixture. Cộng lượng khác đơn vị: T07 phải tách 5 EA và 5 KG. AVG tỷ lệ dòng: so tỷ lệ của ngày 01/12 với `156/420`, và toàn kỳ với `236/608`.

Lưu ý hai lỗi tỷ giá khác nhau: dùng 0.9 cố định tạo tổng 614; dùng tỷ giá ngày cuối kỳ 0.8 cho cả hai dòng USD tạo tổng `470 + 160×0.8 = 598`. Không gộp hai lỗi thành một dấu vết.

**Bài 2 (B).** X phù hợp với số kỳ vọng nhưng vẫn cần kiểm tra khóa dòng, không chỉ tổng. Y có biên `614 - 375.50 = 238.50`; phù hợp giả thuyết dùng 0.9 cho cả hai dòng USD. Kiểm tra rate ở L08: nếu là 0.9 thì giả thuyết được củng cố. Z có biên `470 - 290 = 180`; phù hợp giả thuyết chỉ giữ các dòng vốn EUR là L02, L04, L06. Kiểm tra L03 và L08 bị loại ở đâu, thay vì vội kết luận chúng không có trong nguồn.

**Bài 3 (C).** Các dòng L02, L03, L04. Doanh thu `330 + 90 - 110 = 310 EUR`; giá vốn `210 + 54 - 70 = 194 EUR`; biên `116 EUR`; lượng `3 + 2 - 1 = 4 EA`. Tỷ lệ biên `116/310 = 37.41935484...%`. Nếu lấy trị tuyệt đối doanh thu dòng L04, doanh thu sẽ bị nâng từ 310 lên 530 EUR, sai 220 EUR. Xử lý giá vốn và biên cũng phải nhất quán với hợp đồng dấu, không tự sửa một cột đơn lẻ.

**Bài 4 (D).** Inner join làm mất L08, khiến tổng phạm vi bị thu hẹp mà không nêu lỗi. Cần giữ ít nhất đầu vào có hiệu lực, khóa dòng chưa chuyển đổi, ngày/nguồn/đích tra tỷ giá và số dòng thiếu. Có thể báo “chưa đủ dữ liệu chuyển đổi”, không công bố tổng đủ kỳ. Trong fixture, bốn dòng còn lại cộng được 560 EUR doanh thu nhưng đó không phải tổng hợp lệ của toàn bộ ca cơ sở.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên và kiểu dữ liệu của hai tham số giống nhau chưa chứng minh chúng được mapping đúng?
2. Một WHERE trên PRODUCT_ID có thể thay thế mọi tác dụng của input parameter không? Nêu ranh giới cần phân biệt.
3. Vì sao gán semantic type tiền tệ hoặc đơn vị không tự tạo phép chuyển đổi số?
4. Khi bỏ một chiều khỏi truy vấn CUBE, cần kiểm tra thêm điều gì ngoài danh sách cột đang hiển thị?
5. COUNT(*) bằng số dòng kỳ vọng có đủ để chứng minh không thiếu tỷ giá hay không trùng khóa không?
6. Không có dòng, số 0 và NULL khác nhau thế nào trong báo cáo kiểm thử?
7. Vì sao kết quả đúng dưới tài khoản kỹ thuật không tự xác nhận kết quả của người dùng cuối?

<details>
<summary>Gợi ý trả lời câu hỏi 1–7</summary>

1. Tên/kiểu chỉ mô tả khai báo; phải có liên kết mapping và biểu thức tiêu thụ đúng. Cần lần theo giá trị truyền đến nơi dùng, vì hằng số hoặc default ở tầng con có thể khiến đầu vào ngoài không có hiệu lực.
2. Không. WHERE đó chỉ chọn attribute theo hợp đồng truy vấn; input parameter còn có thể chọn tỷ giá, ngày hiệu lực hay nhánh tính ở bên trong. Chỉ coi hai cách tương đương sau khi đối chiếu logic và kết quả trong phạm vi đã chốt.
3. Metadata mô tả ý nghĩa để client sử dụng; nó không tự nhân hệ số hay cung cấp dữ liệu tham chiếu. Phải kiểm phép tính, chính sách và đơn vị của giá trị đã tạo ra.
4. Kiểm grain và hàm tổng hợp thực tế cùng vị trí calculated column. Truy vấn có GROUP BY và hàm tổng hợp có thể chọn hành vi khác Semantics; tỷ lệ phải tính lại từ các thành phần phù hợp, không chỉ ẩn cột chiều.
5. Không. Có thể mất một khóa và nhân một khóa khác, hoặc vẫn đủ dòng nhưng có EFFECTIVE_RATE NULL. Cần so tập khóa hai chiều, tần suất từng khóa, tính đủ tỷ giá và giá trị từng dòng.
6. Không có dòng nghĩa là truy vấn không trả nhóm/dòng thuộc phạm vi; số 0 là giá trị đã xác định; NULL trong ca thiếu tỷ giá là chưa xác định. Cần ghi cả phạm vi, số dòng và kiểm soát lỗi thay vì quy cả ba về 0.
7. Tài khoản có thể có phạm vi truy cập khác và đường tiêu thụ có ngữ cảnh khác. Chỉ xác nhận theo danh tính/phạm vi đã được phê duyệt, không dùng tài khoản rộng quyền thay cho kiểm chứng người dùng cuối.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi bốn tham số, giá trị thực truyền, giá trị có hiệu lực và nhánh logic tiêu thụ từng giá trị.
- [ ] Đã kiểm mapping nguồn dữ liệu và value help riêng; không suy từ tên hoặc ảnh prompt.
- [ ] Đã chốt lớp xử lý đầu vào thiếu/rỗng/sai, default và ngày đảo ngược trên từng đường gọi được phép.
- [ ] Đã xác nhận cùng phiên bản mô hình, snapshot, connector và phạm vi quyền trước khi so kết quả.
- [ ] Ca cơ sở chỉ có năm khóa L02/L03/L04/L06/L08, mỗi khóa đúng một lần sau tra tỷ giá.
- [ ] Hai dòng USD dùng đúng ngày và hệ số; kiểm tra riêng thiếu/trùng tỷ giá trước khi nhận tổng.
- [ ] Tiền gốc còn currency nguồn; NET_REPORT/COST_REPORT cùng EUR và khớp 608/372, biên 236.
- [ ] Chi tiết, drill-down theo sản phẩm và tổng kỳ đối chiếu được; không chỉ so một grand total.
- [ ] Lượng giữ 5 EA và 5 KG, không tạo grand total chéo đơn vị chưa chuyển đổi.
- [ ] Tỷ lệ kỳ được tính từ 236/608; đã chốt xử lý mẫu 0 và làm tròn hiển thị.
- [ ] Ca biên ngày cuối, công ty khác, không có dòng và thiếu/trùng tỷ giá có bằng chứng riêng, không cộng dồn.
- [ ] Prompt, filter hay cột ẩn không được dùng làm bằng chứng thay cho kiểm soát quyền dữ liệu.
- [ ] Hồ sơ phân biệt số kỳ vọng với kết quả thực thi; chỉ ghi PASS sau khi có đối chiếu sandbox được phép.

## Ghi nhớ

**Điểm cốt lõi:** một calculation view đáng tin không chỉ nhận đúng giá trị ở prompt. Nó phải đưa các giá trị đó đến đúng logic, giữ đúng hạt tính toán và công bố một đầu ra có ngữ nghĩa đủ rõ để phía tiêu thụ không hiểu sai số liệu.

## Tài liệu tham khảo

Các liên kết sau hỗ trợ khái niệm và hành vi sản phẩm; thiết kế fixture, số kiểm soát, ma trận và tiêu chí chấp nhận trong bài là ví dụ học tập tự dựng. Tên tab, khả năng connector và tùy chọn cụ thể cần đối chiếu với phiên bản triển khai, không sao chép thao tác giữa SAP HANA Platform và SAP HANA Cloud một cách máy móc.

- [Implementing Input Parameters, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-input-parameters_d9107a0d-57a2-46a9-9d9c-97136a4ab3a6): mục đích input parameter và cách truyền khi gọi view.
- [Implementing Variables, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-variables_f5eec29a-e2a4-49f8-a748-f3330edc8a1d): lựa chọn động trên attribute.
- [Create Input Parameters, Modeling Guide cho SAP Business Application Studio](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/e1861b1610e544cc993b4fb4b619e0d2.html): cấu hình và giới hạn biểu thức của tham số.
- [Create Input Parameters, Modeling Guide cho SAP Web IDE Full-Stack](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/create-input-parameters): tham khảo lưu ý về Mandatory và default trong ngữ cảnh tài liệu này.
- [Mapping Variables and Input Parameters, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/mapping-variables-and-input-parameters_b5d42f5c-9915-4e6e-b071-b91fe5c9da41): phân biệt đường mapping nguồn dữ liệu và value help.
- [Working with Common Features of Calculation Views, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-common-features-of-calculation-views_db0c1ca5-73de-43c3-943b-31af594e6dde): Semantics và ý nghĩa cột cho client.
- [Working with Aggregation Nodes, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/working-with-aggregation-nodes_d65e2943-eab2-44a7-ab7b-fdf446a0ed14): tổng hợp và ảnh hưởng của truy vấn phía tiêu thụ.
- [Generating Calculated Columns, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/generating-calculated-columns_ade323bc-6ab2-4667-aded-3db6c32f6586): vị trí tính toán và granularity.
- [Implementing Currency Conversion, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/implementing-currency-conversion_b9e42abd-1708-467d-a6d7-8a61912202f7): ngữ cảnh và dữ liệu tham chiếu cho đổi tiền.
- [Defining Analytic Privileges, SAP Learning](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/defining-analytic-privileges_a481fe68-1d01-4eec-bcb9-27e2c1c48724): tách giới hạn truy cập dữ liệu khỏi lựa chọn báo cáo.
