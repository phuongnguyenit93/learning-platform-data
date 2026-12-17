# Đối chiếu số dư khách hàng, chứng từ mở và sổ cái

## 1. Kết quả cần đạt và phạm vi bài học

Đối chiếu công nợ phải thu là chứng minh một số dư bằng các chứng từ cấu thành, rồi nối số dư đó với tài khoản đối chiếu trên sổ cái trong cùng phạm vi kế toán. Một con số bằng nhau chưa đủ: người kiểm tra phải giải thích được khách hàng nào, chứng từ nào, ngày chốt nào, loại tiền nào và phần điều chỉnh cuối kỳ nào tạo nên con số ấy.

Trong vai trò SAP Functional, bạn cần làm được bốn việc:

- Tính số dư cuối kỳ từ đầu kỳ và phát sinh Nợ/Có, đồng thời dựng lại số dư từ các khoản mục mở tại ngày chốt.
- Tổng hợp nhiều khách hàng theo tài khoản đối chiếu thực tế đã hạch toán để so với G/L.
- Phân biệt chênh lệch do bộ lọc, clearing, special G/L, tiền tệ và góc nhìn báo cáo với sai sót nghiệp vụ thực sự.
- Lập bằng chứng đối chiếu đủ để người khác chạy lại và kiểm tra kết luận.

Bài tập trung vào công nợ khách hàng trong FI-AR và liên kết với FI-GL. Chứng từ bán hàng trong SD, thanh toán ngân hàng và dữ liệu chủ được dùng để truy nguyên; bài không hướng dẫn toàn bộ cấu hình bán hàng, thu tiền hay khóa sổ. Các mã công ty, khách hàng, tài khoản và số chứng từ dưới đây đều là dữ liệu minh họa, không phải chuẩn bắt buộc của SAP hay hệ thống tài khoản của một quốc gia.

SAP cập nhật tài khoản đối chiếu G/L khi ghi nhận nghiệp vụ vào sổ phụ khách hàng. Vì vậy, quy trình kiểm tra thông thường không phải cộng công nợ rồi hạch toán thủ công một tổng sang G/L mỗi ngày. Tài liệu [Managing Accounts Receivable của SAP Learning](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-accounts-receivable_af769af4-e265-4bd5-8a46-7bda1ba03b38) giải thích quan hệ giữa dữ liệu khách hàng, hóa đơn, thanh toán và cập nhật sổ cái.

### Ranh giới phiên bản

Nguyên tắc đối chiếu có thể áp dụng cho SAP ERP và SAP S/4HANA, nhưng tên ứng dụng, bộ lọc, quyền truy cập và cơ chế định giá phụ thuộc edition, release và phạm vi kích hoạt.

| Môi trường | Cách tiếp cận trong bài | Điều cần xác nhận tại hệ thống |
|---|---|---|
| SAP ERP hoặc S/4HANA on-premise/private có SAP GUI | Có thể dùng báo cáo số dư khách hàng, line items khách hàng và báo cáo G/L tương ứng | Transaction thực tế được cấp quyền, New G/L hay cấu hình khác, ledger và loại tiền báo cáo |
| SAP S/4HANA có Fiori | Dùng ứng dụng quản lý line items khách hàng, số dư G/L và line items G/L phù hợp | App/version, biến thể, trường mở rộng và giới hạn xuất dữ liệu |
| SAP S/4HANA Cloud Public Edition | Chọn ứng dụng có trong business catalog của tenant | Không giả định có một app số dư khách hàng giống hệt app số dư G/L |
| Hệ thống dùng Advanced Foreign Currency Valuation | Đối chiếu số liệu vận hành và bút toán định giá G/L thành hai lớp có cầu nối | Ledger, ngày định giá, loại bút toán và kết quả job thực tế |

SAP mô tả riêng vấn đề thiếu app Customer/Vendor Balance tương đương G/L Account Balances trong Public Edition tại [KBA 3690550](https://userapps.support.sap.com/sap/support/knowledge/en/3690550). Do đó, hướng dẫn trong bài dùng tên chức năng; người thực hành cần chọn công cụ tương ứng trong edition của mình. Không coi việc không thấy một tile là bằng chứng hệ thống thiếu số liệu.

## 2. Ba góc nhìn phải nối được với nhau

### 2.1. Số dư tài khoản khách hàng

Số dư khách hàng trả lời: tại ngày chốt, khách hàng đang có số dư kế toán bao nhiêu trong company code và phạm vi nghiệp vụ đã chọn?

Trong bài quy ước Nợ dương, Có âm:

~~~
Số dư cuối = Số dư đầu + Phát sinh Nợ − Phát sinh Có
~~~

Đây là phép tính theo dòng thời gian. Số dư đầu phải chứa ảnh hưởng của các kỳ trước; phát sinh kỳ hiện tại chỉ là phần thay đổi. Nếu báo cáo hiển thị cột Có dưới dạng số dương, công thức dùng phép trừ. Nếu dữ liệu xuất đã mang dấu âm cho Có, chỉ cộng cột có dấu một lần.

Ví dụ, số dư đầu Nợ 20, phát sinh Nợ 40 và phát sinh Có 27 tạo số dư cuối Nợ 33. Không lấy 40 − 27 = 13 rồi kết luận số dư phải thu là 13, vì cách đó bỏ phần đầu kỳ 20.

### 2.2. Các khoản mục mở tại ngày chốt

Khoản mục mở là đơn vị theo dõi cần được xử lý clearing. Tập khoản mục mở có thể gồm hóa đơn Nợ, credit memo Có, khoản thu chưa phân bổ, partial payment và phần dư sau residual payment. Vì vậy, danh sách hóa đơn chưa thu tiền chỉ là một phần của tập cần đối chiếu.

Trong điều kiện phạm vi thống nhất, chỉ xét nghiệp vụ thực hạch toán và chưa đưa các điều chỉnh chỉ có trên G/L vào phép so sánh:

~~~
Số dư vận hành khách hàng tại K
  = Tổng có dấu các khoản mục mở tại K
  = Tổng khoản mục Nợ mở − Tổng khoản mục Có mở
~~~

Số dư bằng 0 không chứng minh mọi khoản mục đã được clearing. Một hóa đơn Nợ 10 và một khoản thu Có 10 có thể cùng còn mở; tổng bằng 0 nhưng vẫn cần đối chiếu tham chiếu và thực hiện clearing đúng quy trình. SAP trình bày clearing, số chứng từ clearing và ngày clearing trong [Performing Open Item Clearing](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/performing-open-item-clearing).

### 2.3. Số dư tài khoản đối chiếu trên G/L

Tài khoản đối chiếu là cầu nối giữa sổ phụ và G/L. Nhiều khách hàng có thể dùng chung một tài khoản; một khách hàng cũng có thể có khoản mục liên quan đến nhiều tài khoản do lịch sử hạch toán hoặc special G/L.

Vì thế, không lấy số dư riêng khách hàng C-A so với toàn bộ tài khoản 131100 rồi gọi phần chênh là lỗi. Trước hết phải biết tài khoản 131100 còn chứa C-B, C-C hoặc các khách hàng khác nào.

Mô hình dùng để làm việc:

~~~
Tổng số dư vận hành của các khoản mục thuộc tài khoản R
  + Các điều chỉnh G/L hợp lệ thuộc R và cùng phạm vi
  = Số dư G/L của R

Chênh lệch chưa giải thích
  = Số dư G/L thực tế
    − Số dư vận hành
    − Điều chỉnh G/L đã kiểm chứng
~~~

Nếu cơ chế đóng sổ hạch toán điều chỉnh vào tài khoản khác, không cộng chúng vào riêng R. Chỉ mở rộng phạm vi khi đối chiếu nhóm tài khoản hoặc chỉ tiêu báo cáo tài chính tương ứng. Nếu cơ chế định giá nâng cao hạch toán trực tiếp vào R, phải nhận diện phần chỉ có trên G/L trước khi kết luận.

| Góc nhìn | Đơn vị kiểm tra chính | Dùng để trả lời | Sai lầm thường gặp |
|---|---|---|---|
| Số dư khách hàng | Khách hàng + company code + ngày/kỳ | Đầu kỳ, phát sinh và cuối kỳ có nối được không? | Chỉ lấy phát sinh năm nay |
| Khoản mục mở khách hàng | Khóa chứng từ và dòng khách hàng | Những khoản nào tạo số dư còn lại? | Chỉ cộng hóa đơn Nợ |
| Số dư G/L | Company code + ledger + tài khoản + loại tiền + kỳ | Sổ cái đang ghi nhận tổng bao nhiêu? | So một khách hàng với tài khoản dùng chung |
| Line items G/L | Dòng hạch toán theo góc nhìn báo cáo | Tài khoản và điều chỉnh nào tạo tổng đó? | Nhân số tiền khi nối dòng bị tách |

## 3. Chốt phạm vi trước khi cộng số

Một hồ sơ đối chiếu nên bắt đầu bằng một bảng tham số. Nếu hai báo cáo không cùng phạm vi, kết quả khác nhau chưa phản ánh lỗi ghi sổ.

| Tham số | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Hệ thống và dữ liệu | Cùng tenant/client, cùng môi trường và thời điểm trích xuất chưa? | Môi trường thực hành duy nhất |
| Company code | Có bao gồm cùng pháp nhân kế toán không? | V100 |
| Tập khách hàng | Một khách hàng, một nhóm hay toàn bộ khách hàng thuộc tài khoản? | C-A và C-B |
| Tài khoản G/L | Theo tài khoản thực tế trên chứng từ hay theo master hiện tại? | 131100 đã hạch toán |
| Ngày chốt K | Đang xét mở tại ngày nào? | 31/03/2026 |
| Ngày/kỳ hạch toán | Báo cáo số dư có chứa đủ đầu kỳ và phát sinh đến K không? | Năm tài chính trùng năm dương lịch trong ví dụ |
| Ledger | Đang đọc ledger nào, có extension ledger hay không? | 0L trong ví dụ |
| Loại tiền | Document currency, company code currency hay group currency? | Company code currency VND |
| Trạng thái chứng từ | Chỉ chứng từ đã hạch toán, hay trộn parked/held/proposal? | Chỉ posted |
| Loại khoản mục | Normal, special G/L thực hạch toán, noted item? | Normal trong ca cơ sở |
| Chiều phân tích | Có lọc profit center, segment, business area, WBS không? | Không lọc trong ca cơ sở |
| Góc nhìn | Entry/operational view hay G/L reporting view? | Ghi rõ trên mỗi nguồn |
| Điều chỉnh cuối kỳ | Đã chạy định giá, regrouping hoặc bút toán ledger riêng chưa? | Chưa có trong ca cơ sở |
| Phạm vi xuất | Có giới hạn dòng, subtotal, bộ lọc ẩn hoặc dòng trùng không? | Kiểm đủ số dòng và tổng |

Cần phân biệt mã tiền với loại tiền. Hai cột đều ghi VND vẫn có thể thuộc hai loại tiền khác nhau hoặc hai cách quy đổi khác nhau. Chỉ cộng số khi biết cột đó có ý nghĩa kế toán gì. Ngược lại, không cộng 100 USD với 100 EUR thành “200 tiền chứng từ”; phải nhóm theo currency hoặc dùng một loại tiền chung đã được hệ thống ghi nhận.

Cùng ngày hạch toán cũng chưa chắc cùng kỳ trong mọi báo cáo: hệ thống có fiscal year variant và có thể có kỳ đặc biệt. Nếu số dư G/L gồm bút toán điều chỉnh kỳ đặc biệt nhưng danh sách đối chiếu chỉ lấy một khoảng kỳ khác, cần giải thích và đồng bộ lựa chọn. Không chuyển mọi trường hợp thành lọc ngày chứng từ vì document date không quyết định kỳ hạch toán.

### 3.1. Khóa nhận dạng và mức độ chi tiết

Để lần từ tổng đến chi tiết, lưu tối thiểu company code, fiscal year, accounting document và line item. Số chứng từ đứng riêng không phải khóa đủ để đối chiếu xuyên công ty hoặc xuyên năm. Mã billing SD và accounting document FI cũng không được giả định giống nhau.

Dữ liệu G/L có thể có thêm ledger và dòng báo cáo khác với dòng nhập liệu ban đầu. Khi nối dữ liệu, phải giữ khóa đầy đủ và hiểu quan hệ một-nhiều. Không sao chép nguyên số tiền dòng khách hàng vào mỗi dòng revenue hoặc mỗi dòng split rồi cộng lại.

Một bộ cột thực hành có thể gồm:

| Nhóm cột | Nội dung nên giữ | Giá trị kiểm tra |
|---|---|---|
| Khóa | Company code, fiscal year, accounting document, item | Tránh trùng và tìm đúng chứng từ |
| Phân loại | Customer, posted G/L account, document type, special G/L indicator | Biết thuộc tài khoản và nhóm nào |
| Thời gian | Posting date, document date, clearing date, clearing document | Dựng trạng thái tại ngày chốt |
| Số tiền | Debit/credit, signed amount, currency type, currency | Kiểm dấu và tránh cộng sai tiền |
| Tham chiếu | Assignment, reference, invoice reference, source document | Ghép hóa đơn, thu tiền, credit memo |
| G/L mở rộng | Ledger, profit center/segment nếu dùng, loại bút toán | Nối với góc nhìn sổ cái và closing |

Đây là danh sách yêu cầu nghiệp vụ đối với dữ liệu, không khẳng định mọi ứng dụng đều có cùng tên cột hoặc cho xuất mọi trường. Khi thiếu trường quan trọng, dùng drill-down hoặc báo cáo khác được cấp quyền để bổ sung bằng chứng.

## 4. Ngày chốt và trạng thái clearing

“Đang mở hôm nay” và “mở tại ngày K” là hai câu hỏi khác nhau. Đối chiếu số dư cuối tháng trước phải dùng chức năng open on key date hoặc phương pháp lịch sử được ứng dụng hỗ trợ, không lọc danh sách đang mở hiện tại rồi đổi tiêu đề thành cuối tháng trước.

Ví dụ độc lập:

| Chứng từ | Ngày hạch toán | Ngày clearing | Mở tại 31/03/2026? | Mở tại 30/04/2026? |
|---|---|---|---|---|
| Hóa đơn Nợ 8 | 20/03/2026 | 05/04/2026 | Có | Không |
| Hóa đơn Nợ 6 | 25/03/2026 | Chưa clearing | Có | Có |
| Hóa đơn Nợ 4 | 02/04/2026 | Chưa clearing | Không | Có |
| Hóa đơn Nợ 3 | 10/03/2026 | 28/03/2026 | Không | Không |

Giả sử không có thay đổi clearing phức tạp, quy tắc đọc trực quan là: khoản mục đã hạch toán không muộn hơn K, và chưa được clearing đến hết K. Khi đã phát sinh reset clearing hoặc xử lý đặc biệt, ưu tiên logic lịch sử của báo cáo và chứng từ thay vì dựng một bộ lọc tự chế chỉ dựa vào trạng thái hiện tại.

Trong Public Edition, một khoản mục có thể xuất hiện là mở tại ngày quá khứ dù cột Clearing Journal Entry đã có số. Nếu ngày clearing sau ngày chốt, đây là hành vi dự kiến, được giải thích tại [SAP KBA 3169351](https://userapps.support.sap.com/sap/support/knowledge/en/3169351). Không xóa dòng ấy khỏi tổng chỉ vì nhìn thấy số clearing.

### 4.1. Ba loại ngày không được thay thế cho nhau

- Posting date quyết định thời điểm ghi sổ theo cấu hình kế toán.
- Document date phản ánh ngày trên chứng từ; hóa đơn ngày 31/03 nhưng hạch toán 02/04 không tự động trở thành phát sinh tháng 3.
- Clearing date dùng để xét trạng thái đã đối trừ tại ngày chốt.

Ngày đến hạn phục vụ thu nợ và aging; nó không quyết định khoản phải thu đã tồn tại trên sổ hay chưa. Một hóa đơn chưa đến hạn vẫn thuộc số dư phải thu. Ngược lại, một chứng từ quá hạn nhưng chưa được hạch toán không thể được cộng như một khoản phải thu FI đã ghi nhận.

### 4.2. Thời điểm trích xuất cũng là bằng chứng

Hai báo cáo cùng ngày chốt có thể được chạy trước và sau một lần hạch toán lùi ngày hoặc trước và sau một lần điều chỉnh. Hồ sơ cần ghi ngày giờ chạy, variant và người chạy hoặc job liên quan.

Ví dụ: báo cáo G/L chạy sáng 02/04 cho ngày 31/03; buổi chiều có chứng từ được hạch toán với posting date 31/03; danh sách khách hàng chạy tối cùng ngày đã chứa chứng từ đó. Việc cả hai ghi “31/03” không có nghĩa chúng là cùng một ảnh chụp dữ liệu. Cách xử lý là chạy lại có kiểm soát và ghi nhận lý do thay đổi, không tự bổ sung một số tiền vào bản xuất cũ mà bỏ mất dấu vết.

## 5. Ca số cơ sở: từ từng khách hàng đến tài khoản dùng chung

### 5.1. Giả định và dữ liệu

Công ty V100 chốt ngày 31/03/2026. Hai khách hàng C-A và C-B sử dụng tài khoản đối chiếu thông thường 131100 trên các chứng từ trong ca này. Chọn ledger 0L, company code currency VND, đơn vị trình bày triệu VND. Năm tài chính trùng năm dương lịch. Không có ngoại tệ, thuế/chênh lệch thanh toán phát sinh thêm, special G/L hoặc bút toán định giá trong bảng cơ sở.

Các giá trị hóa đơn dưới đây là số tiền dòng phải thu khách hàng đã hạch toán; không phải riêng doanh thu chưa thuế. Chứng từ đầu kỳ 20 đã được hạch toán trong năm trước và còn mở đầu năm nay.

| Mã dòng minh họa | Khách hàng | Nội dung | Ngày hạch toán | Nợ | Có | Tình trạng tại 31/03 |
|---|---|---|---|---:|---:|---|
| A-01 | C-A | Hóa đơn năm trước chuyển sang | 15/12/2025 | 20 | 0 | Mở |
| A-02 | C-A | Hóa đơn tháng 3 | 03/03/2026 | 30 | 0 | Mở |
| A-03 | C-A | Credit memo | 10/03/2026 | 0 | 5 | Mở |
| A-04 | C-A | Khoản thu chưa clearing | 20/03/2026 | 0 | 12 | Mở |
| A-05 | C-A | Hóa đơn đã được thanh toán | 08/03/2026 | 10 | 0 | Cleared ngày 25/03 |
| A-06 | C-A | Thu tiền đối trừ A-05 | 25/03/2026 | 0 | 10 | Cleared ngày 25/03 |
| B-01 | C-B | Hóa đơn tháng 3 | 12/03/2026 | 15 | 0 | Mở |
| B-02 | C-B | Khoản thu chưa clearing | 26/03/2026 | 0 | 18 | Mở |

Mã A-01 chỉ giúp đọc bảng. Khi thao tác thật phải dùng khóa chứng từ đầy đủ. Giả sử không còn khoản mục nào khác thuộc 131100 và phạm vi trên.

### 5.2. Cách thứ nhất: đầu kỳ cộng phát sinh

| Đối tượng | Đầu kỳ Nợ/(Có) | Phát sinh Nợ tháng 1–3 | Phát sinh Có tháng 1–3 | Cuối 31/03 |
|---|---:|---:|---:|---:|
| C-A | 20 | 30 + 10 = 40 | 5 + 12 + 10 = 27 | 33 |
| C-B | 0 | 15 | 18 | −3 |
| Tổng | 20 | 55 | 45 | 30 |

C-A còn số dư Nợ 33. C-B có số dư Có 3; phải giữ dấu âm khi tính tổng phải thu thuần. Nếu đổi −3 thành +3, tổng sẽ thành 36 và tạo chênh lệch giả 6 so với G/L 30.

Cặp A-05/A-06 vẫn thuộc phát sinh kỳ dù đã clearing. Cả hai cùng làm tăng doanh số Nợ/Có 10 nhưng triệt tiêu trong số dư cuối. Vì vậy, tổng phát sinh Nợ 55 không cần bằng tổng Nợ đang mở 65.

### 5.3. Cách thứ hai: tổng các khoản mục mở

| Khách hàng | Nợ đang mở | Có đang mở | Số dư mở thuần |
|---|---:|---:|---:|
| C-A | 20 + 30 = 50 | 5 + 12 = 17 | 33 |
| C-B | 15 | 18 | −3 |
| Tổng | 65 | 35 | 30 |

Có sáu khoản mục mở trong ca cơ sở. A-05 và A-06 đã clearing trước ngày chốt nên không thuộc tập này.

Ba số 65, 35 và 30 có ý nghĩa khác nhau:

- 65 là tổng các khoản Nợ mở, hữu ích để xem quy mô hóa đơn hoặc khoản ghi Nợ còn mở.
- 35 là tổng các khoản Có mở, bao gồm credit memo và tiền thu chưa clearing.
- 30 là số dư thuần cần nối với số dư kế toán của phạm vi thông thường.

Một báo cáo aging chỉ chọn hóa đơn Nợ có thể hiển thị 65. Báo cáo đó có thể đúng với mục đích thu nợ nhưng chưa đủ để đối chiếu số dư thuần 30. Cần bổ sung khoản Có và giải thích cách phân bổ của chính báo cáo aging, thay vì khẳng định G/L thiếu 35.

### 5.4. Cách thứ ba: tài khoản G/L 131100

Số dư đầu G/L là Nợ 20. Phát sinh Nợ trong kỳ 55, phát sinh Có 45. Khi không có yếu tố mở rộng ngoài giả định:

~~~
G/L 131100 cuối kỳ = 20 + 55 − 45 = 30
Tổng số dư khách hàng = 33 + (−3) = 30
Tổng khoản mục mở có dấu = 65 − 35 = 30
Chênh lệch chưa giải thích = 30 − 30 = 0
~~~

Kết luận đủ là: trong V100, ledger 0L, loại tiền company code currency VND, tại 31/03/2026, các khoản mục thông thường của C-A và C-B đã nối với tài khoản 131100 ở mức tổng và mức khách hàng.

Kết luận chưa được suy ra từ các phép tính này: mọi hóa đơn đã thu đủ, mọi khoản thu đã được phân bổ đúng, không có hóa đơn trùng hay doanh thu đúng kỳ. Đối chiếu số dư giúp khoanh vùng; các kiểm soát về tính có thật, thời điểm ghi nhận và chất lượng clearing vẫn cần bằng chứng nghiệp vụ.

### 5.5. Một tổng bằng nhau vẫn có thể che sai lệch

Giả sử người nhập ghi nhầm khoản thu 12 của C-A sang C-B. Tổng G/L 131100 vẫn là 30 vì cả hai cùng tài khoản. Tuy nhiên:

| Đối tượng | Số dư đúng | Số dư khi thu 12 bị chuyển nhầm khách hàng | Sai lệch |
|---|---:|---:|---:|
| C-A | 33 | 45 | +12 |
| C-B | −3 | −15 | −12 |
| Tổng | 30 | 30 | 0 |

Do đó, quy trình cần kiểm ở hai mức: tài khoản G/L và từng khách hàng/chứng từ trọng yếu. Không dùng tổng chênh lệch 0 làm bằng chứng rằng mọi khoản phân bổ giữa khách hàng đều đúng.

## 6. Clearing, partial payment và residual item

Hai phương pháp nhận thiếu tiền có thể tạo cùng số dư nhưng tập khoản mục mở khác nhau. SAP mô tả khác biệt này tại [Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US). Khi đọc danh sách, phải nhận diện phương pháp đã dùng thay vì áp một cấu trúc duy nhất.

Ví dụ riêng, cùng loại tiền và bỏ qua mọi khoản chiết khấu, phí hoặc chênh lệch tỷ giá: hóa đơn 50, khách hàng trả 20.

| Phương pháp | Khoản mục mở sau xử lý | Tổng mở có dấu | Dấu vết cần xem |
|---|---|---:|---|
| Partial payment | Hóa đơn Nợ 50 và khoản thu Có 20 cùng mở | 30 | Liên kết hoặc tham chiếu khoản thu với hóa đơn |
| Residual item | Hóa đơn gốc đã clearing; còn khoản mục phần dư Nợ 30 | 30 | Clearing chứng từ gốc và tham chiếu của residual item |

Nếu lấy hóa đơn gốc 50 cộng phần dư 30, người đối chiếu đếm hai lần nghĩa vụ đã được thay thế. Nếu chỉ chọn hóa đơn Nợ trong trường hợp partial payment, người đối chiếu thấy 50 thay vì số dư thuần 30.

Không xem mọi khoản Có chưa clearing là khoản trả thừa. Khoản đó có thể chờ remittance advice, thiếu reference, liên quan hóa đơn khác hoặc chưa được phân bổ. Cần xem chứng từ ngân hàng, nội dung thanh toán và dữ liệu khách hàng trước khi kết luận.

### 6.1. Phí, chiết khấu và chênh lệch thanh toán

Một ca thanh toán thực tế có thể không chỉ có hóa đơn và tiền vào ngân hàng. Ví dụ độc lập: hóa đơn 100, ngân hàng nhận 98, doanh nghiệp chấp nhận chiết khấu 2 và hệ thống hạch toán clearing đúng cấu hình. Số dư công nợ sau xử lý có thể bằng 0; phần 2 phải có dòng giải thích phù hợp, không phải một hóa đơn còn mở bị mất.

Ngược lại, nếu 2 được để thành residual item thì vẫn còn khoản phải thu Nợ 2. Vì vậy, bảng đối chiếu cần phân biệt:

| Tình huống | Tác động cần tìm | Bằng chứng |
|---|---|---|
| Khoản thiếu được giữ để thu tiếp | Khoản mở còn lại hoặc partial payment | Open item và tham chiếu hóa đơn |
| Khoản thiếu được ghi nhận là chiết khấu | Clearing và dòng chiết khấu/thuế liên quan nếu có | Chứng từ clearing đầy đủ |
| Khoản thiếu được xử lý theo reason code | Dòng chênh lệch theo quyết định nghiệp vụ | Reason code, tài khoản và hồ sơ phê duyệt |
| Chênh lệch tỷ giá khi thu tiền | Ghi nhận chênh lệch theo loại tiền và cấu hình | Các số tiền trên chứng từ và tài khoản chênh lệch |

Không sửa reason code hay tolerance chỉ để danh sách mở “đẹp hơn”. Trước hết phải xác định phần chênh là khoản còn phải thu, chi phí/chiết khấu được chấp nhận hay lỗi dữ liệu.

## 7. Tách normal items, special G/L và noted items

SAP cho phép special G/L dùng tài khoản đối chiếu thay thế, còn noted item như down payment request mang tính thông tin và không cập nhật số dư G/L. Quan hệ này được giải thích trong [Managing the Application View for Special General Ledger Transactions](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/managing-the-application-view-for-special-general-ledger-transactions).

Mở rộng riêng ca cơ sở bằng hai nghiệp vụ của C-A:

| Nghiệp vụ bổ sung | Giá trị triệu VND | Nhóm | Ảnh hưởng sổ cái trong ví dụ |
|---|---:|---|---|
| Đã nhận tiền đặt trước | Có 4 | Special G/L thực hạch toán | Có tài khoản thay thế 219100 |
| Yêu cầu khách hàng đặt trước chưa nhận | 6 | Noted item | Không tăng/giảm số dư G/L |

Tài khoản 219100 chỉ là mã minh họa cho khoản nhận trước; không dùng mã này như chỉ dẫn cấu hình cho mọi doanh nghiệp. Special G/L indicator cụ thể phải đọc từ hệ thống, không mặc định một ký tự luôn có cùng cấu hình.

Đối chiếu theo từng nhóm:

| Phạm vi | Số dư vận hành | G/L so sánh | Số dư G/L |
|---|---:|---|---:|
| Normal C-A + C-B | 30 | 131100 | 30 |
| Khoản nhận trước special G/L | −4 | 219100 | −4 |
| Hai nhóm thực hạch toán cộng chung | 26 | 131100 + 219100 | 26 |
| Yêu cầu đặt trước | Theo dõi riêng 6 | Không cộng vào số dư thực hạch toán | 0 tác động |

Nếu báo cáo khách hàng đang chọn cả normal và special thực hạch toán, nó có thể cho tổng thuần 26. So 26 với riêng 131100 bằng 30 sẽ thấy chênh 4 do phạm vi, không chứng minh thiếu bút toán.

Ngược lại, nếu giao diện hiển thị yêu cầu đặt trước 6 trong một danh sách nghiệp vụ, người dùng không được cộng 6 đó vào 26 để “ra tổng công nợ”. Cần giữ nhãn noted item và tách cột không ảnh hưởng số dư.

Trong hồ sơ đối chiếu, dùng ba dòng kiểm soát riêng: normal, special thực hạch toán, noted item. Khi khoản nhận trước được xử lý với hóa đơn, theo dõi chứng từ chuyển/clearing thực tế và ngày hiệu lực để không đếm vừa khoản nhận trước cũ vừa khoản thanh toán đã áp vào hóa đơn.

## 8. Đối chiếu theo tài khoản đã hạch toán và góc nhìn G/L

### 8.1. Không dựng lịch sử chỉ bằng master hiện tại

Giả sử khách hàng C-X có hóa đơn Nợ 12 được hạch toán khi dùng 131100. Sau đó master được đổi sang 131200 và một hóa đơn mới Nợ 7 được hạch toán vào 131200. Không có nghiệp vụ nào khác.

Số dư khách hàng 19 phải được phân bổ theo dấu vết thực tế:

| Tài khoản trên chứng từ | Khoản mục còn mở | Số dư |
|---|---|---:|
| 131100 | Hóa đơn cũ | 12 |
| 131200 | Hóa đơn mới | 7 |
| Tổng C-X | Hai hóa đơn | 19 |

Lấy master hiện tại rồi gán toàn bộ 19 sang 131200 tạo sai lệch giả: thiếu 12 ở 131100 và thừa 12 ở 131200. Chỉ có thể kết luận khác khi tồn tại chứng từ hoặc cơ chế điều chỉnh có bằng chứng phù hợp.

Tài liệu [Changes to Reconciliation Account](https://help.sap.com/docs/SAP_ERP/17ec785ed2294431b933daf9a926af80/05d0d45398184308e10000000a174cb4.html) trình bày việc đổi tài khoản đối chiếu trong phạm vi SAP ERP. Khi áp dụng cho S/4HANA, phải kiểm tra cơ chế chuyển đổi/điều chỉnh của release thực tế; thay đổi trường master không tự chứng minh rằng mọi chứng từ lịch sử đã được hạch toán lại.

### 8.2. Operational view và G/L reporting view

Một khoản phải thu khách hàng 110 có thể bắt nguồn từ doanh thu 100 và thuế 10. So số phải thu 110 với riêng doanh thu 100 đương nhiên khác 10. Khi lần từ SD billing sang FI, mở accounting document và xác định đúng dòng khách hàng, các dòng doanh thu, thuế và các dòng điều chỉnh liên quan.

Ngoài ra, một hóa đơn có thể liên quan nhiều sales order hoặc có phân bổ theo nhiều chiều kế toán. Không ép một mã sales order hay profit center đại diện cho cả hóa đơn nếu quan hệ thực tế là một-nhiều.

Theo [Manage Customer Line Items: FAQ, tài liệu Public Edition 2608](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/3b675ddaf93a47f395e64dfbcd2b03b3.html), ứng dụng khách hàng phục vụ góc nhìn vận hành; profit center, WBS và segment cần xem trong ứng dụng G/L phù hợp. Vì thế, không đối chiếu số dư toàn khách hàng với G/L chỉ lọc một profit center mà thiếu bảng phân bổ.

Ví dụ: dòng phải thu Nợ 110 được trình bày trên G/L reporting view thành phần thuộc profit center P1 là 66 và P2 là 44. Tổng vẫn là 110. Nếu phép nối dữ liệu gắn số 110 cho cả P1 và P2 rồi cộng thành 220, lỗi nằm ở cách xử lý mức độ chi tiết, không phải có thêm một hóa đơn.

### 8.3. Bộ lọc open items trên G/L không thay cho AR open items

Tài khoản đối chiếu khách hàng không được quản lý clearing theo cùng cách một tài khoản G/L clearing thông thường. SAP lưu ý sự khác biệt giữa reconciliation account và open item management tại [tài liệu hỗ trợ về Resident G/L Account Indicator](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878546.html).

Để kiểm số dư tài khoản đối chiếu, dùng số dư hoặc toàn bộ dòng G/L thuộc phạm vi kế toán cần kiểm; để kiểm khoản nào còn mở, dùng báo cáo khách hàng theo key date. Không bật lọc “G/L open items” rồi kỳ vọng nhận đúng danh sách hóa đơn khách hàng đang mở.

Cũng không suy từ một cột Customer trống trên một dòng G/L rằng chứng từ chắc chắn không liên quan khách hàng. Mở cả chứng từ và xác định các bên hạch toán, reference và loại bút toán trước khi phân loại.

## 9. Tiền tệ và điều chỉnh cuối kỳ: dựng cầu nối có bằng chứng

### 9.1. Không tự quy đổi lại để thay số đã hạch toán

Với hóa đơn ngoại tệ, cần giữ đồng thời tiền chứng từ và các số tiền kế toán tương ứng. Một hóa đơn 1.000 USD có thể được ghi nhận ban đầu 25 triệu VND; đến cuối kỳ không được tự nhân tỷ giá mới rồi thay cột amount gốc trong dữ liệu xuất mà không giữ phần điều chỉnh riêng.

Nếu mục tiêu là đối chiếu sổ, dùng số tiền theo currency type được báo cáo kế toán cung cấp. Nếu mục tiêu là kiểm định giá, lập bảng tính đối chiếu độc lập về tỷ giá/phương pháp và nối kết quả với chứng từ định giá. Hai bước có liên quan nhưng không thay thế nhau.

### 9.2. Phân biệt định giá cổ điển và định giá nâng cao

Trong cơ chế định giá cổ điển được SAP trình bày, chênh lệch đánh giá khoản mục ngoại tệ có thể được hạch toán vào tài khoản điều chỉnh; số tiền ban đầu của khoản mở không bị thay bằng giá trị mới trên danh sách vận hành. Xem [Managing the Foreign Currency Valuation](https://learning.sap.com/courses/configuring-the-financial-closing-in-sap-s-4hana/managing-the-foreign-currency-valuation). Khi đó, kiểm riêng tài khoản đối chiếu và kiểm chỉ tiêu báo cáo tài chính có cả tài khoản điều chỉnh là hai phạm vi khác nhau.

Advanced Foreign Currency Valuation có thể hạch toán trực tiếp vào tài khoản được định giá, bao gồm tài khoản đối chiếu, và dùng logic delta theo ledger. SAP mô tả tại [Revaluating Advanced Foreign Currency](https://learning.sap.com/courses/detailing-advanced-valuation/revaluating-advanced-foreign-currency_b3f1e76c-8ad1-4e30-9e64-940d042480ba). Không áp mặc định quy tắc “mọi định giá đều đi tài khoản điều chỉnh” cho hệ thống đã dùng cơ chế này.

Trong Public Edition, các dòng định giá nâng cao trên reconciliation account có thể chỉ hiện ở journal entry/G/L và không hiện trong Manage Customer Line Items. [SAP KBA 3679438](https://userapps.support.sap.com/sap/support/knowledge/en/3679438) ghi nhận tình huống này và từ khóa Journal Entry Category U. Đây là lý do phải kiểm loại bút toán và log định giá trước khi quy chênh lệch cho thiếu công nợ.

### 9.3. Ca ngoại tệ độc lập

Ca sau độc lập với các hóa đơn VND ở mục 5. Không cộng số liệu của hai ca.

Công ty có company code currency VND. Một khách hàng có hóa đơn mở 1.000 USD, giá trị ghi nhận ban đầu 25 triệu VND. Ngày chốt áp dụng tỷ giá minh họa 26.000 VND/USD; kết quả định giá được kiểm chứng là 26 triệu VND. Không có clearing, lần định giá trước hay nghiệp vụ khác. Chênh lệch tăng giá trị phải thu là Nợ 1 triệu VND.

| Lớp số liệu | Ca dùng tài khoản điều chỉnh riêng | Ca dùng Advanced FCV ghi trực tiếp |
|---|---:|---:|
| Khoản mục vận hành: tiền chứng từ | 1.000 USD | 1.000 USD |
| Khoản mục vận hành: giá trị gốc company code currency | 25 triệu VND | 25 triệu VND |
| G/L tài khoản đối chiếu | 25 triệu VND | 26 triệu VND |
| G/L tài khoản điều chỉnh riêng của ví dụ | +1 triệu VND | Không dùng trong ca này |
| Giá trị phải thu sau định giá trong phạm vi báo cáo phù hợp | 26 triệu VND | 26 triệu VND |

Trong cột Advanced FCV, cầu nối là 25 + 1 = 26. Không thêm một hóa đơn khách hàng Nợ 1 để ép danh sách vận hành thành 26. Trong cột cổ điển, so riêng tài khoản đối chiếu với khoản mở gốc vẫn là 25 = 25; chỉ cộng tài khoản điều chỉnh khi đối chiếu chỉ tiêu đã định giá.

Số Nợ 1 là giả định kết quả của ca minh họa, không phải công thức tự động đúng cho mọi phương pháp định giá. Khi thực hành phải đọc phương pháp, loại tiền, ledger, tỷ giá, các lần định giá trước và kết quả job. Với delta logic, chỉ lấy lần chạy mới nhất có thể không bằng tổng điều chỉnh còn hiệu lực.

### 9.4. Regrouping và trình bày báo cáo tài chính

Phân loại lại số dư Có của khách hàng, phân nhóm theo thời hạn và đổi tài khoản đối chiếu có thể ảnh hưởng cách trình bày báo cáo. Cần phân biệt chứng từ điều chỉnh với phép phân loại ngay trong báo cáo.

SAP mô tả cả regrouping có hạch toán điều chỉnh và lựa chọn reclassification theo hierarchy không cần adjustment postings trong [Regrouping Receivables and Payables](https://learning.sap.com/courses/configuring-the-financial-closing-in-sap-s-4hana/regrouping-receivables-and-payables). Không kết luận mọi thay đổi dòng trên bảng cân đối đều tạo một dòng mới trong customer open items.

Bảng cầu nối cuối kỳ nên có ít nhất: số dư vận hành, số điều chỉnh còn hiệu lực, tài khoản ghi nhận, ledger, loại tiền, mã job/chứng từ và số dư sau điều chỉnh. Chênh lệch chỉ được xem là đã giải thích khi tìm thấy bằng chứng cụ thể; tên “valuation” hoặc “reclassification” ghi tay không đủ.

## 10. Quy trình đối chiếu thực hành từ tổng đến chứng từ

Quy trình dưới đây dùng cho một kỳ đóng sổ hoặc một yêu cầu điều tra chênh lệch. Không cần bắt đầu bằng thay đổi cấu hình; trước hết phải tái hiện được dữ liệu đang so sánh.

### Bước 1 — Viết câu hỏi kiểm tra thành một câu đủ phạm vi

Ví dụ: “Đối chiếu toàn bộ normal customer items thuộc 131100, V100, ngày 31/03/2026, với G/L ledger 0L bằng company code currency VND, chưa bao gồm special G/L và có phân loại riêng các điều chỉnh cuối kỳ.”

Câu này ngăn việc thay mục tiêu giữa chừng. Nếu người yêu cầu cần số phải thu trình bày trên bảng cân đối sau định giá và phân loại lại, bổ sung phạm vi đó ngay từ đầu; đừng giữ tiêu đề “công nợ khách hàng” rồi trộn mọi tài khoản điều chỉnh vào mà không ghi chú.

### Bước 2 — Lấy số dư và phát sinh làm tổng kiểm soát

Dùng chức năng số dư khách hàng nếu edition hỗ trợ, hoặc nguồn báo cáo chi tiết phù hợp để dựng đầu kỳ, phát sinh và cuối kỳ. Với G/L, chọn tài khoản, company code, fiscal year/kỳ, ledger và loại tiền tương ứng.

Tài liệu [Display G/L Account Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/7a0c8054747b053de10000000a441470.html) mô tả góc nhìn số dư G/L trong phạm vi sản phẩm tương ứng. Khi dùng ứng dụng khác, vẫn phải kiểm các tham số kế toán thay vì chỉ dựa vào tên báo cáo.

Giữ riêng số dư đầu kỳ. Nếu G/L thể hiện số dư chuyển năm trong một dạng bản ghi khác với phát sinh thông thường, dùng logic số dư của báo cáo và kiểm cơ chế carryforward theo edition. Không cộng cả tổng carryforward và toàn bộ hóa đơn đầu năm trước lần thứ hai vào cùng phép tính.

### Bước 3 — Lấy khoản mục mở đúng ngày chốt

Trên ứng dụng line items khách hàng, chọn đúng company code, tập khách hàng, trạng thái Open Items và Open on Key Date hoặc chức năng tương đương. Giữ cả khoản Nợ và Có. Chọn normal/special/noted theo kế hoạch đối chiếu.

Tên ứng dụng tham khảo là [Manage Customer Line Items, tài liệu Public Edition 2602](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/37e57e54279c2457e10000000a44176d.html?locale=en-US&state=PRODUCTION&version=2602.00). Các lựa chọn thực tế cần kiểm tại tenant; tên phiên bản của tài liệu không bảo đảm giao diện của mọi hệ thống giống nhau.

Trước khi xuất dữ liệu, kiểm cột số tiền, loại tiền, tổng báo cáo và số lượng dòng. Sau khi xuất, kiểm có dòng total/subtotal lẫn trong dữ liệu không. Nếu báo cáo có giới hạn dòng, chia phạm vi theo khóa không chồng lấn và có tổng kiểm soát cho từng phần.

### Bước 4 — Chuẩn hóa dấu và nhóm nghiệp vụ

Thêm cột có dấu theo quy ước thống nhất nếu bản xuất chưa có. Không đổi dữ liệu nguồn; giữ cột gốc để người khác kiểm tra.

~~~
Nếu số tiền gốc chưa mang dấu:
  signed_amount = amount đối với Nợ
  signed_amount = −amount đối với Có

Nếu cột nguồn đã có dấu đúng:
  signed_amount = cột nguồn, không đảo dấu Có thêm lần nữa
~~~

Nhóm riêng normal, special thực hạch toán và noted. Ghi nhận số lượng khoản mục Nợ/Có cùng tổng tiền. Tổng đúng nhưng số dòng thay đổi bất thường là dấu hiệu cần kiểm tiếp.

### Bước 5 — Nối tổng mở với số dư từng khách hàng

Với mỗi khách hàng, đối chiếu:

~~~
A = Số dư cuối từ đầu kỳ + phát sinh
B = Tổng mở có dấu tại ngày K trong cùng nhóm
Sai lệch khách hàng = A − B
~~~

Nếu A và B khác nhau, kiểm key date, opening balance, nhóm special, bộ lọc trạng thái và loại tiền trước. Khi có điều chỉnh mà một nguồn bao gồm còn nguồn kia không bao gồm, bổ sung cầu nối có chứng từ thay vì sửa tay B.

Ở bước này, kiểm thêm vài khoản trọng yếu: hóa đơn lớn, số dư Có, khoản tồn lâu, khoản vừa clearing sau ngày chốt. Điều này giúp phát hiện sai lệch phân bổ bị triệt tiêu ở mức tổng.

### Bước 6 — Nhóm theo tài khoản thực tế đã ghi sổ

Lập tổng theo company code, posted reconciliation account, loại tiền và phạm vi ledger đã chọn. Nếu nguồn khách hàng không cung cấp đầy đủ tài khoản đã hạch toán, mở journal entry hoặc lấy báo cáo G/L thích hợp để xác nhận.

Không lấy danh sách khách hàng từ master hiện tại làm bằng chứng duy nhất về toàn bộ lịch sử tài khoản. Với khách hàng đã đổi tài khoản hoặc có special G/L, kiểm cả tài khoản cũ, tài khoản mới và tài khoản thay thế liên quan.

### Bước 7 — Drill-down G/L và phân loại các dòng ngoài lớp vận hành

Từ số dư G/L, đi xuống toàn bộ line items thuộc phạm vi. Nhận diện các dòng nghiệp vụ khách hàng, dòng định giá, điều chỉnh ledger riêng và các nhóm có cơ chế đặc biệt.

Đối chiếu tổng G/L lines với số dư báo cáo trước khi nối với khách hàng. Nếu hai nguồn G/L đã không nối được, kiểm kỳ đầu, loại bản ghi, loại tiền và phạm vi ledger; chưa cần đổ lỗi cho sổ phụ.

Với định giá, ghi số job/run, ngày định giá, ngày hạch toán, ledger, chứng từ kết quả và số điều chỉnh còn hiệu lực. Đọc cả các lần chạy trước hoặc reversal nếu chúng tác động vào số dư đang kiểm.

### Bước 8 — Tách chênh lệch theo nhóm có thể hành động

Một bảng theo dõi nên có cấu trúc như sau:

| Mã chênh lệch | Đối tượng/phạm vi | Số tiền có dấu | Nhóm nguyên nhân | Bằng chứng | Hành động và người phụ trách |
|---|---|---:|---|---|---|
| D01 | Khách hàng/tài khoản cụ thể | Giá trị xác định | Bộ lọc ngày chốt | Variant và ngày clearing | Chạy lại nguồn thống nhất |
| D02 | Dòng G/L cụ thể | Giá trị xác định | Định giá G/L-only | Run và journal entry | Ghi vào cầu nối closing |
| D03 | Khoản thu cụ thể | Giá trị xác định | Phân bổ sai khách hàng | Bank reference, FI document | Xử lý theo quy trình điều chỉnh |
| D04 | Dòng chưa xác định | Giá trị còn lại | Chưa có kết luận | Danh sách khóa đang điều tra | Tiếp tục phân tích, không đóng hồ sơ |

Không dùng một dòng “khác” với số tiền bằng đúng phần lệch để làm cho bảng cân. Mỗi nhóm phải có tập chứng từ hoặc tham số cụ thể và không chồng lấn với nhóm khác.

### Bước 9 — Xác minh nguyên nhân trước khi xử lý

Nếu chỉ sai phạm vi báo cáo, sửa lựa chọn và trích xuất lại. Nếu ghi sai khách hàng, sai số tiền hoặc sai kỳ, điều chỉnh nghiệp vụ theo quyền hạn và quy trình của doanh nghiệp, giữ liên kết với chứng từ ban đầu.

Không gỡ thuộc tính tài khoản đối chiếu hoặc tạo bút toán G/L bù tổng để ép hai số bằng nhau. Nguyên tắc cập nhật tự động và hạn chế ghi trực tiếp được SAP nêu trong [Maintaining General Ledger Accounts](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts). Các bút toán hệ thống của cơ chế closing hợp lệ phải được phân biệt với việc người dùng tự ghi một khoản bù.

Nếu nghi ngờ vấn đề kỹ thuật, lưu bằng chứng có thể tái hiện: hệ thống/release, tham số, khóa chứng từ, số tiền theo loại tiền, kết quả kỳ vọng và kết quả thực tế. Chuyển nhóm hỗ trợ phù hợp; không sửa trực tiếp dữ liệu kế toán ở tầng bảng.

### Bước 10 — Chạy lại và kết luận bằng số còn lại

Sau một thay đổi nghiệp vụ hoặc một lần chạy lại báo cáo, đối chiếu lại phạm vi bị ảnh hưởng. Lưu dấu vết phiên bản dữ liệu và giải thích tổng kiểm soát đã thay đổi thế nào.

Kết quả nên thuộc một trong ba dạng:

| Kết quả | Điều kiện | Cách diễn đạt |
|---|---|---|
| Khớp trong phạm vi | Đầu kỳ/phát sinh, tổng mở và G/L nối được; không còn khoản chưa giải thích | Nêu rõ phạm vi và số tiền |
| Có chênh lệch được giải thích | Chênh lệch có chứng từ/cơ chế hợp lệ và cầu nối đầy đủ | Nêu số vận hành, điều chỉnh và số G/L |
| Chưa hoàn tất | Còn phần lệch hoặc thiếu bằng chứng | Nêu số còn lại, đối tượng và bước tiếp theo |

Một ngưỡng làm tròn được doanh nghiệp chấp nhận không biến sai lệch không rõ nguyên nhân thành sai lệch đã giải thích. Khi áp dụng ngưỡng, ghi đơn vị, số tiền chưa làm tròn và chính sách thực tế.

## 11. Bảng chẩn đoán các chênh lệch thường gặp

| Dấu hiệu | Khả năng cần kiểm trước | Cách kiểm cụ thể | Kết luận/hướng xử lý phù hợp |
|---|---|---|---|
| Tổng hóa đơn mở lớn hơn số dư G/L | Chỉ chọn khoản Nợ, bỏ credit memo và khoản thu | Lấy cả Nợ/Có normal tại cùng K | Dựng tổng mở thuần |
| Riêng C-A khác toàn G/L nhưng tổng khách hàng khớp | Tài khoản dùng chung | Liệt kê các khách hàng có khoản mục trên tài khoản | Đối chiếu đúng tập khách hàng |
| Hai nguồn lệch đúng số đầu kỳ | Bỏ carryforward hoặc khoản mở năm trước | Kiểm đầu kỳ, năm tài chính và invoice cũ | Bổ sung đúng lớp đầu kỳ, tránh đếm đôi |
| Quá khứ khớp G/L nhưng danh sách mở hiện tại không khớp | Khoản đã clearing sau K bị bỏ | Chạy open on key date, xem clearing date | Giữ khoản còn mở tại K |
| Danh sách mở có số chứng từ clearing | Clearing diễn ra sau K | So clearing date với K | Không loại chỉ vì có số clearing |
| Số dư bằng 0 nhưng còn nhiều item mở | Nợ/Có triệt tiêu nhưng chưa clearing | Xem reference, assignment và trạng thái | Hoàn tất phân bổ/clearing đúng nghiệp vụ |
| Tổng G/L khớp nhưng khách hàng có số dư sai | Thu tiền/credit memo ghi sai khách hàng | Đối chiếu chứng từ và remittance theo từng customer | Xử lý sai phân bổ, không chỉ kiểm tổng |
| Số dư khách hàng lệch riêng tài khoản trade AR | Trộn special G/L | Nhóm theo indicator và posted G/L | So từng tài khoản thay thế |
| Tổng danh sách tăng sau khi bật noted items | Cộng khoản yêu cầu mang tính thông tin | Tách noted khỏi số thực hạch toán | Giữ theo dõi riêng |
| Một customer bị lệch giữa tài khoản cũ và mới | Đổi recon account trong master | Đọc tài khoản trên các chứng từ lịch sử | Phân bổ theo actual posted account |
| G/L theo profit center khác toàn customer | Phạm vi chiều phân tích không đồng nhất | So reporting view và bảng phân bổ | Đồng bộ phạm vi hoặc lập cầu nối |
| Tổng tiền tăng sau khi nối dữ liệu | Quan hệ một-nhiều, dòng split hoặc subtotal | Kiểm khóa, số dòng và tổng trước/sau join | Sửa cách tổng hợp dữ liệu |
| G/L khác khoản mở sau job cuối kỳ | G/L-only valuation hoặc điều chỉnh hợp lệ | Xem loại bút toán, ledger, run và chứng từ | Dựng cầu nối, không thêm hóa đơn bù |
| Chỉ khác khi đổi loại tiền hiển thị | Currency type/cách chuyển đổi khác nhau | Giữ cột tiền gốc, loại tiền và tham số | So cùng cơ sở tiền tệ |
| Hai báo cáo cùng K nhưng chạy khác thời điểm | Hạch toán lùi ngày hoặc dữ liệu mới | So ngày giờ trích xuất và chứng từ mới | Chạy lại cùng ảnh chụp dữ liệu |
| Thiếu đúng một nhóm chứng từ trong bản xuất | Giới hạn dòng hoặc bộ lọc ẩn | So tổng màn hình, số dòng và file xuất | Trích xuất đủ rồi tính lại |

Các dấu hiệu chỉ định hướng điều tra. Một trường hợp có thể đồng thời chứa nhiều nguyên nhân. Ví dụ, chênh 15 có thể gồm sai bộ lọc +20 và điều chỉnh hợp lệ −5; không dừng ngay khi tìm thấy một chứng từ có cùng trị tuyệt đối 15 nếu chưa chứng minh tập còn lại.

### Minh họa khoanh vùng theo thời gian

Nếu cuối tháng 2 khớp và cuối tháng 3 lệch, ưu tiên phát sinh tháng 3 cùng các thay đổi cuối kỳ. Nếu mở rộng từng tuần cho thấy lệch bắt đầu từ tuần chạy định giá, drill-down nhóm chứng từ của tuần đó. Cách khoanh vùng này giảm phạm vi kiểm mà vẫn giữ tổng kiểm soát.

Tuy nhiên, nếu nguyên nhân là bỏ đầu kỳ hoặc gán lại master hiện tại, việc chỉ xem phát sinh tháng 3 sẽ không đủ. Trước khi khoanh thời gian, phải xác nhận định nghĩa đầu kỳ và cách nhóm tài khoản là đúng.

## 12. Bài thực hành độc lập

### 12.1. Đề bài và giả định

Đối chiếu công ty V200 tại 30/06/2026, ledger 0L, company code currency VND. Đơn vị trong các bảng là triệu VND; Nợ dương, Có âm. Năm tài chính trùng năm dương lịch. Chỉ có hai khách hàng D-1 và D-2 trong tài khoản đối chiếu normal 131500. Không có nghiệp vụ nào khác ngoài những dòng được nêu.

Các khoản VND không có chênh lệch tỷ giá. Riêng hóa đơn N02 của D-1 là 1.200 USD, được ghi nhận ban đầu với tỷ giá minh họa 30.000 VND/USD thành 36 triệu VND. Hóa đơn này còn mở toàn bộ tại ngày chốt; không có khoản thu nào trong đề đã phân bổ vào N02.

| Mã | Khách hàng | Nội dung | Posting date | Nợ | Có | Clearing |
|---|---|---|---|---:|---:|---|
| N01 | D-1 | Hóa đơn VND đầu kỳ | 15/12/2025 | 24 | 0 | Chưa clearing |
| N02 | D-1 | Hóa đơn 1.200 USD | 04/06/2026 | 36 | 0 | Chưa clearing |
| N03 | D-1 | Credit memo VND | 12/06/2026 | 0 | 6 | Chưa clearing |
| N04 | D-1 | Khoản thu VND chưa phân bổ | 20/06/2026 | 0 | 14 | Chưa clearing |
| N05 | D-1 | Hóa đơn VND | 05/06/2026 | 9 | 0 | Cleared 25/06 |
| N06 | D-1 | Thu tiền VND cho N05 | 25/06/2026 | 0 | 9 | Cleared 25/06 |
| N07 | D-2 | Hóa đơn VND | 10/06/2026 | 18 | 0 | Cleared 03/07 |
| N08 | D-2 | Khoản thu VND chưa phân bổ | 28/06/2026 | 0 | 20 | Chưa clearing |
| N09 | D-2 | Khoản thu VND cho N07 | 03/07/2026 | 0 | 18 | Cleared cùng N07 ngày 03/07 |

Thông tin bổ sung:

- D-1 có khoản đã nhận trước Có 5 vào tài khoản special G/L thay thế 219500, hạch toán 22/06 và chưa xử lý với hóa đơn.
- D-1 có down payment request 7 ngày 23/06, là noted item; chưa phát sinh khoản nhận tiền tương ứng.
- Hệ thống dùng Advanced Foreign Currency Valuation. Tỷ giá ngày chốt cho N02 là 31.000 VND/USD. Không có lần định giá trước. Job đã tạo bút toán Nợ 131500 là 1,2, ledger 0L, ngày 30/06, được xác nhận là G/L-only; giá trị này không hiện như một customer open item mới.
- Số dư G/L 131500 ngày 30/06 là Nợ 39,2. Số dư G/L 219500 là Có 5. Không có các điều chỉnh khác.
- Người sử dụng đưa một bảng “hóa đơn mở” tổng 78 và cho rằng sổ cái thiếu 38,8. Bảng này chỉ cộng khoản Nợ mở, không chứa khoản Có.
- Một bản xuất khác chạy ngày 04/07 lấy trạng thái đang mở hiện tại, chỉ normal items; không có nghiệp vụ phát sinh thêm sau N09.

### 12.2. Yêu cầu tự làm

1. Xác định các normal items phải đưa vào tập mở tại 30/06. Giải thích N07 và N09.
2. Tính số dư vận hành của từng khách hàng bằng tổng mở có dấu.
3. Dựng phép tính đầu kỳ + phát sinh Nợ − phát sinh Có đến 30/06 cho toàn tài khoản normal.
4. Giải thích tổng Nợ mở 78 so với số dư vận hành và G/L 39,2. Dựng cầu nối đủ số.
5. Đối chiếu riêng special G/L và xử lý noted item. Nếu xét hai nhóm thực hạch toán chung, tổng là bao nhiêu trước và sau điều chỉnh định giá?
6. Tính tổng normal items đang mở hiện tại vào 04/07. Vì sao không dùng tổng đó thay cho số dư vận hành tại 30/06?
7. Viết kết luận ngắn cho hồ sơ, nêu bằng chứng cần giữ và chỉ rõ có cần hạch toán bù công nợ hay không.

Hãy lập bảng tính riêng trước khi đọc phần dưới. Phép tính phải ghi rõ đơn vị và dấu; chỉ viết một số cuối cùng sẽ không đủ để chứng minh cách phân loại.

## 13. Đáp án và diễn giải để tự đối chiếu

### 13.1. Tập mở tại 30/06

Normal items mở tại K gồm N01, N02, N03, N04, N07 và N08.

- N05 và N06 đã clearing ngày 25/06, không còn mở tại K.
- N07 còn mở tại 30/06 dù dữ liệu hiện tại đã có clearing ngày 03/07.
- N09 có posting date 03/07 nên không thuộc phát sinh hay tập mở tại 30/06.

Tập này có sáu dòng: ba khoản Nợ và ba khoản Có. Không có một customer item Nợ 1,2 bổ sung cho job định giá trong giả định đề bài.

### 13.2. Số dư vận hành theo khách hàng

| Khách hàng | Nợ mở | Có mở | Số dư thuần |
|---|---:|---:|---:|
| D-1 | 24 + 36 = 60 | 6 + 14 = 20 | 40 |
| D-2 | 18 | 20 | −2 |
| Tổng normal | 78 | 40 | 38 |

D-2 có số dư Có 2. Giữ dấu âm khi tổng hợp; không chuyển thành khoản phải thu dương.

### 13.3. Kiểm tra bằng phát sinh

| Đối tượng | Đầu kỳ | Nợ đến 30/06 trong năm 2026 | Có đến 30/06 trong năm 2026 | Cuối kỳ vận hành |
|---|---:|---:|---:|---:|
| D-1 | 24 | 36 + 9 = 45 | 6 + 14 + 9 = 29 | 40 |
| D-2 | 0 | 18 | 20 | −2 |
| Tổng normal | 24 | 63 | 49 | 38 |

Phép tính toàn phạm vi là 24 + 63 − 49 = 38. N05/N06 nằm trong phát sinh vì được hạch toán trong kỳ; chúng không xuất hiện trong tập mở vì đã clearing. N09 không nằm trong phát sinh tháng 6.

### 13.4. Cầu nối từ hóa đơn mở đến G/L

~~~
Tổng khoản Nợ mở                                   78,0
Trừ credit memo và các khoản thu Có mở             (40,0)
Số dư normal vận hành                              38,0
Cộng định giá Advanced FCV đã kiểm chứng             1,2
Số dư G/L 131500                                    39,2
Chênh lệch chưa giải thích                           0,0
~~~

Kiểm tính định giá trong phạm vi giả định:

~~~
Giá trị ban đầu N02 = 1.200 × 30.000 = 36.000.000 VND
Giá trị tại ngày chốt = 1.200 × 31.000 = 37.200.000 VND
Điều chỉnh tăng = 1.200.000 VND = 1,2 triệu VND
~~~

Chênh 78 − 39,2 = 38,8 không phải số sổ cái “thiếu”. Nó là kết quả so tổng Nợ mở với số dư thuần đã định giá: 40 khoản Có mở làm giảm số dư, còn 1,2 định giá làm tăng G/L, nên chênh quan sát là 40 − 1,2 = 38,8.

Cần giữ chứng từ G/L-only và kết quả job 1,2 làm bằng chứng; không coi phép tính tỷ giá riêng lẻ là đủ thay thế bằng chứng rằng hệ thống đã hạch toán đúng ledger/ngày.

### 13.5. Special G/L và noted item

| Phạm vi | Trước điều chỉnh G/L-only | Điều chỉnh | Sau điều chỉnh |
|---|---:|---:|---:|
| Normal thuộc 131500 | 38 | +1,2 | 39,2 |
| Khoản nhận trước thuộc 219500 | −5 | 0 | −5 |
| Hai nhóm thực hạch toán cộng chung | 33 | +1,2 | 34,2 |

Down payment request 7 được theo dõi riêng; không tăng hoặc giảm các tổng trên. Nếu báo cáo khách hàng chứa cả normal và khoản nhận trước, tổng vận hành là 33; so riêng số đó với 39,2 là trộn tài khoản và trộn lớp định giá.

### 13.6. Danh sách đang mở ngày 04/07

Sau khi N07 và N09 clearing ngày 03/07, cả hai không thuộc danh sách normal đang mở. D-1 vẫn có số dư mở thuần 40; D-2 chỉ còn khoản Có 20 của N08.

~~~
Tổng normal đang mở ngày 04/07 = 40 − 20 = 20
Số dư vận hành tại 30/06 = 38
Chênh do thu/clearing sau ngày chốt = 18
~~~

Không đưa khoản thu N09 lùi về 30/06. Muốn kiểm cuối tháng 6, chạy lại open on key date 30/06 và giữ N07 trong tập lịch sử.

### 13.7. Kết luận mẫu

“Đã đối chiếu normal customer items của D-1 và D-2, company code V200, tại 30/06/2026, ledger 0L, company code currency VND. Số dư vận hành là Nợ 38 triệu; định giá Advanced FCV G/L-only có bằng chứng là Nợ 1,2 triệu; tổng nối với G/L 131500 Nợ 39,2 triệu, phần chưa giải thích bằng 0. Khoản nhận trước Có 5 triệu đã nối riêng với 219500. Noted item 7 triệu không cộng vào số dư. Không có căn cứ tạo bút toán bù công nợ trong dữ kiện này.”

Bằng chứng cần giữ gồm tham số và thời điểm chạy báo cáo, danh sách mở lịch sử có khóa chứng từ, đầu kỳ/phát sinh, tài khoản G/L đã hạch toán, chứng từ định giá và kết quả job, cùng chứng từ clearing N07/N09. Những khoản thu chưa phân bổ vẫn cần được xử lý nghiệp vụ dù đối chiếu số dư đã nối được.

## 14. Hồ sơ đối chiếu cần bàn giao

Một hồ sơ tốt cho phép người nhận tái hiện phép tính và lần đến từng khoản chưa rõ. Có thể dùng bảng sau làm cấu trúc tài liệu làm việc:

| Thành phần | Nội dung tối thiểu |
|---|---|
| Phạm vi | Hệ thống, company code, ngày chốt, ledger, currency type/currency, nhóm khách hàng/tài khoản |
| Nguồn | Tên app/report, release liên quan, variant, thời điểm trích xuất, tổng và số dòng |
| Số dư vận hành | Đầu kỳ, phát sinh Nợ/Có, cuối kỳ theo khách hàng |
| Chi tiết mở | Khoản Nợ/Có có dấu, khóa FI, ngày clearing, normal/special/noted |
| Cầu nối G/L | Tổng theo tài khoản đã hạch toán và các điều chỉnh có bằng chứng |
| Chênh lệch | Nhóm nguyên nhân, chứng từ, số tiền còn lại và việc phải làm |
| Kết luận | Phần đã khớp, phần được giải thích, phần chưa hoàn tất và giới hạn phạm vi |

Trước khi ký xác nhận, người thực hiện phải trả lời được: đã giữ số dư Có chưa; đã đưa đủ khoản mở đầu kỳ chưa; đã xét ngày clearing theo K chưa; đã tách special/noted chưa; đã nhóm theo posted account chưa; đã kiểm ledger/currency type chưa; đã giải thích bút toán closing và tránh đếm đôi chưa.

Kỹ năng cốt lõi của đối chiếu FI-AR là nối được tổng với chứng từ trong một phạm vi có thể kiểm chứng. Khi còn lệch, hãy xác định chính xác lớp dữ liệu và tập chứng từ tạo chênh lệch; chỉ chọn hành động điều chỉnh sau khi nguyên nhân được chứng minh.
