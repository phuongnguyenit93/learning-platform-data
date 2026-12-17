# Phân tích profit center và profitability theo giải pháp đang sử dụng

## 1. Kết quả cần đạt và phạm vi bài học

Một báo cáo cho biết bộ phận A có kết quả tốt hơn bộ phận B; báo cáo khác lại cho biết khách hàng C1 tạo nhiều đóng góp hơn C2. Hai kết luận này có thể cùng đúng. Báo cáo thứ nhất nhìn theo trách nhiệm tổ chức, báo cáo thứ hai nhìn theo thị trường. Nhiệm vụ của người làm SAP Functional là xác định mỗi góc nhìn lấy dữ liệu nào, sử dụng định nghĩa lợi nhuận nào và có thể truy ngược đến chứng từ, tài khoản, đối tượng chịu chi phí hay không.

Bài học thuộc phần **Kiểm soát chi phí** của SAP Functional, tập trung vào cấu hình có liên quan và cách kiểm chứng nghiệp vụ giữa tài chính, kiểm soát chi phí, bán hàng và logistics. Sau khi học, người học cần thực hiện được các việc sau:

- Phân biệt profit center, cost center và profitability segment bằng câu hỏi kinh doanh mà mỗi đối tượng phục vụ.
- Xác định doanh nghiệp đang dùng Margin Analysis, costing-based CO-PA hay vận hành song song trong phạm vi được sản phẩm hỗ trợ.
- Đọc báo cáo theo profit center và đặc tính thị trường mà không cộng trùng cùng một doanh thu hoặc chi phí.
- Lập cầu nối từ doanh thu, giá vốn và chi phí trong báo cáo quản trị đến số liệu kế toán cùng phạm vi.
- Khoanh vùng sai lệch tại bộ lọc, dữ liệu chủ, dẫn xuất, định nghĩa chỉ tiêu hoặc chứng từ nguồn trước khi đề xuất thay đổi.

Các mã tổ chức, chứng từ và số liệu dưới đây đều là **giả định phục vụ học tập**. Không có dữ liệu thực hành riêng của một doanh nghiệp được cung cấp cho bài này. Các bảng kết quả là kết quả tính theo giả định, không phải kết quả đã quan sát trên hệ thống SAP. Khi áp dụng, phải ghi lại sản phẩm, edition, release, cấu hình và quyền truy cập của hệ thống thực tế.

## 2. Hai góc nhìn bổ sung cho nhau

### 2.1. Profit center trả lời câu hỏi về trách nhiệm tổ chức

Profit center là đơn vị kế toán phản ánh cấu trúc tổ chức phục vụ kiểm soát nội bộ. Có thể xem kết quả hoạt động của một profit center theo cách tiếp cận giá vốn hoặc theo kỳ. Tên, controlling area, thời hạn hiệu lực, người chịu trách nhiệm và vị trí trong phân cấp là những thông tin cần kiểm tra trên dữ liệu chủ. [SAP Help — Profit Center](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/64dbd35339874308e10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001)

Ví dụ doanh nghiệp quy định PC-A chịu trách nhiệm hoạt động kinh doanh một nhóm sản phẩm, PC-B chịu trách nhiệm một nhóm khác và PC-S theo dõi chi phí trung tâm. Khi một chi phí xuất hiện tại PC-S, câu hỏi đầu tiên là chi phí đó có thuộc trách nhiệm trung tâm theo thiết kế hay không. Chỉ nhìn thấy số âm tại PC-S chưa đủ để kết luận dẫn xuất sai.

Không nên thiết kế profit center bằng cách sao chép mọi tổ hợp khách hàng và sản phẩm. Cấu trúc trách nhiệm phải ổn định đủ để giải thích ai quản lý kết quả; đặc tính thị trường có thể cung cấp chiều phân tích chi tiết hơn mà không cần tăng số profit center theo từng giao dịch.

### 2.2. Profitability segment trả lời câu hỏi về thị trường

Một profitability segment là tổ hợp giá trị của các đặc tính trong operating concern, tương ứng một market segment. Ví dụ tổ hợp khách hàng C1, sản phẩm X, kênh bán trực tiếp và vùng miền Nam là một lát cắt phân tích thị trường. [SAP Help — Profitability Characteristics in Journal Entries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f308b841637d48cd90a199065a5a993c.html)

Trong ngôn ngữ nghiệp vụ, “phân khúc khách hàng” đôi khi chỉ một nhóm thương mại. Trong SAP, profitability segment có ý nghĩa dữ liệu cụ thể; cần nhìn vào toàn bộ đặc tính liên quan thay vì suy từ một tên nhóm. Cũng cần phân biệt profitability segment với trường **Segment** dùng cho báo cáo tài chính. Không dùng hai khái niệm này thay thế nhau trong yêu cầu hoặc bằng chứng kiểm thử.

### 2.3. Chọn chiều phân tích theo quyết định cần đưa ra

| Đối tượng hoặc chiều | Câu hỏi điển hình | Bằng chứng cần xem |
|---|---|---|
| Cost center | Bộ phận nào phát sinh và kiểm soát chi phí này? | Đối tượng hạch toán, dữ liệu chủ, tài khoản, kỳ |
| Profit center | Đơn vị chịu trách nhiệm đạt kết quả bao nhiêu? | Doanh thu, chi phí và profit center trên các dòng liên quan |
| Khách hàng | Khách hàng nào tạo đóng góp sau các khoản chi phí đã xác định? | Doanh thu thuần, giá vốn, chi phí phục vụ và mức phân bổ |
| Sản phẩm được bán | Sản phẩm nào tạo doanh thu và biên lợi nhuận? | Sản phẩm được bán, số lượng, cơ sở giá vốn, giảm trừ |
| Kênh hoặc vùng | Cách tiếp cận thị trường nào hiệu quả? | Đặc tính thị trường và quy tắc phân loại |
| Segment báo cáo tài chính | Kết quả theo đơn vị báo cáo được thiết kế là bao nhiêu? | Trường tổ chức tương ứng và quy định báo cáo áp dụng |

Một khách hàng có thể mua sản phẩm thuộc nhiều profit center. Một profit center cũng có thể bán cho nhiều khách hàng. Vì vậy quan hệ giữa hai chiều không nhất thiết là một-một.

Giả sử dòng doanh thu 90 đồng thời mang PC-A, khách hàng C1 và sản phẩm X. Khi xem theo profit center, dòng này đóng góp 90 vào PC-A; khi xem theo khách hàng, nó đóng góp 90 vào C1. Đó là hai cách nhóm cùng một dữ liệu. Không được cộng 90 của PC-A với 90 của C1 để tạo “tổng doanh thu” 180.

## 3. Xác định giải pháp đang sử dụng trước khi chọn báo cáo

### 3.1. Lập hồ sơ phạm vi hệ thống

Trước khi điều tra một chênh lệch, ghi rõ các thông tin dưới đây. Tên màn hình tương tự nhau không đủ để chứng minh hai hệ thống dùng cùng mô hình dữ liệu.

| Nội dung cần ghi | Ý nghĩa đối với phân tích |
|---|---|
| Sản phẩm, edition, release | Xác định tài liệu và tính năng có áp dụng hay không |
| Company code, controlling area | Khoanh phạm vi pháp nhân và quản trị |
| Operating concern hoặc nội dung chuẩn tương ứng | Xác định bộ đặc tính profitability đang sử dụng |
| Phương án CO-PA đang hoạt động | Chọn đối chiếu theo tài khoản hay theo value field |
| Ledger, loại tiền và cơ sở định giá | Tránh so sánh các giá trị không cùng cơ sở |
| Actual, plan hoặc predictive | Tránh coi dự báo và thực tế là cùng một tập dữ liệu |
| Công cụ báo cáo và biến thể | Xác định bộ lọc, tài khoản và công thức chỉ tiêu |
| Trạng thái xử lý cuối kỳ | Biết chi phí hoặc điều chỉnh nào đã xuất hiện |
| Quyền người dùng | Phát hiện phạm vi dữ liệu bị giới hạn khi xem báo cáo |

Nếu chưa biết phương án đang hoạt động, không lấy việc một giao dịch hoặc ứng dụng mở được làm bằng chứng duy nhất. Cần xác nhận bằng thông tin cấu hình, tài liệu triển khai và các dòng dữ liệu mẫu trong đúng môi trường.

### 3.2. Margin Analysis và costing-based CO-PA

Thuật ngữ **Margin Analysis** thay thế tên **account-based profitability analysis**, dù tên cũ có thể còn xuất hiện trong giao diện hoặc tài liệu. Cơ sở phân tích là các dòng thu nhập, chi phí của journal entry, với tài khoản và các chiều profitability liên quan. [SAP Help — Account Based Profitability Analysis](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361881946.html)

Trong costing-based CO-PA, doanh thu và chi phí được tổ chức bằng **value field** và các cách định giá phục vụ costing. Tài liệu S/4HANA on-premise cho phép dùng phương án này song song với Margin Analysis; việc đối chiếu với FI cần xét cả chuyển đổi từ tài khoản/cost element sang value field. [SAP Help — Costing-Based Profitability Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9e33b3533ebb823de10000000a4450e5.html)

SAP S/4HANA Cloud Public Edition không hỗ trợ costing-based profitability analysis. Tài liệu của edition này mô tả operating concern chuẩn A000 và các quy tắc dẫn xuất được cung cấp sẵn; các khả năng substitution phải được kiểm tra trong phạm vi ứng dụng hỗ trợ. Không áp dụng nguyên xi cách cấu hình operating concern của một hệ on-premise vào Public Edition. [SAP Help — Sales Accounting: FAQ](https://help.sap.com/docs/PRODUCT_ID/e6175604fc874bfe84aa14d2f9ae1fbd/d203ea70c9a44640aebd43d0ea92f574.html?locale=en-US&state=PRODUCTION&version=2602.500)

| Giải pháp đã xác nhận | Trọng tâm khi đọc số | Cầu nối cần chuẩn bị |
|---|---|---|
| Margin Analysis | Tài khoản, journal line, đặc tính, phạm vi báo cáo | Từ dòng kế toán đến chỉ tiêu và chiều quản trị |
| Costing-based CO-PA trong hệ có hỗ trợ | Value field, loại dữ liệu, định giá và chứng từ CO-PA | Từ tài khoản/nguồn nghiệp vụ đến value field, cộng các khác biệt có căn cứ |
| Vận hành song song trong hệ có hỗ trợ | Mục tiêu và thời điểm cập nhật của từng báo cáo | Bảng chuyển đổi giữa hai mô hình; không mặc định mọi ô phải bằng nhau |
| Báo cáo hoặc kho dữ liệu tùy chỉnh | Nguồn trích xuất, thời điểm tải, phép nối, công thức | Từ báo cáo tùy chỉnh về nguồn chuẩn và phạm vi gốc |

Có cùng nền tảng journal không có nghĩa mọi báo cáo đã lọc theo khách hàng sẽ tự bằng toàn bộ P&L công ty. Muốn so sánh cần cùng phạm vi tài khoản, ledger, loại tiền, kỳ và những dòng có hoặc chưa có đặc tính thị trường. Phải giải thích chênh lệch bằng danh sách dòng và quy tắc lựa chọn thay vì dùng tên giải pháp làm bằng chứng rằng số chắc chắn đúng.

## 4. Chuẩn hóa chỉ tiêu trước khi giải thích lợi nhuận

### 4.1. Viết công thức bằng ngôn ngữ nghiệp vụ

Trong bài này, sử dụng các định nghĩa sau:

~~~text
Doanh thu thuần = Doanh thu trước giảm trừ − Giảm trừ doanh thu

Lãi gộp theo định nghĩa bài = Doanh thu thuần − Giá vốn

Đóng góp sau vận chuyển trực tiếp
    = Doanh thu thuần − Giá vốn − Vận chuyển trực tiếp

Kết quả sau chi phí chung trong phạm vi bài
    = Đóng góp sau vận chuyển trực tiếp − Chi phí chung

Tỷ lệ đóng góp (%) = Đóng góp / Doanh thu thuần × 100
~~~

Các tên gọi trên là quy ước của ví dụ, không phải khẳng định mọi báo cáo SAP dùng cùng công thức. Một doanh nghiệp có thể theo dõi thêm chi phí bán hàng trực tiếp khác, marketing, bảo hành hoặc phân bổ quản lý. Khi đó phải bổ sung rõ vào từng tầng chỉ tiêu.

Không so “margin” ở hai báo cáo chỉ bằng nhãn cột. Cần hỏi giá vốn là giá tiêu chuẩn hay đã bao gồm các điều chỉnh cuối kỳ, chi phí vận chuyển nằm trong giá vốn hay nằm riêng, và chỉ tiêu đã chứa chi phí chung đến mức nào.

### 4.2. Quy tắc dấu và mẫu số

Trong các bảng tính học tập, doanh thu, giảm trừ và chi phí đều trình bày bằng số dương; công thức sẽ trừ giảm trừ và chi phí. Đây là **dạng trình bày quản trị**. Khi trích dòng kế toán, phải ghi rõ quy tắc dấu của công cụ; doanh thu có thể được thể hiện bằng dấu khác với chi phí.

Ví dụ một khoản giảm trừ 10 không thể vừa làm giảm doanh thu thuần qua công thức, vừa bị trừ thêm lần nữa như chi phí bán hàng. Nếu báo cáo đã trả doanh thu thuần 90, người dùng không lấy 90 trừ tiếp giảm trừ 10 chỉ vì vẫn thấy một dòng giảm trừ trong phần chi tiết.

Với tỷ lệ đóng góp:

- Mẫu số trong bài là doanh thu thuần cùng phạm vi với tử số.
- Nếu doanh thu thuần bằng 0, hiển thị “không xác định theo công thức này”; không tự gán 0%.
- Nếu doanh thu thuần âm do hoàn trả hoặc điều chỉnh, phải giải thích ý nghĩa trước khi xếp hạng.
- Tỷ lệ tổng phải tính từ tổng đóng góp chia tổng doanh thu; không lấy trung bình cộng tỷ lệ của các dòng.

### 4.3. Từ điển chỉ tiêu tối thiểu

Một đặc tả có thể triển khai cần có bảng sau, kể cả khi báo cáo chuẩn đã được chọn:

| Chỉ tiêu | Nội dung cần thống nhất |
|---|---|
| Doanh thu | Tài khoản hoặc value field nguồn; trước hay sau giảm trừ; billed hay recognized |
| Giá vốn | Cơ sở định giá; tài khoản nguồn/đích; điều chỉnh; phạm vi COGS split |
| Chi phí bán hàng trực tiếp | Loại chi phí, đối tượng gốc và bằng chứng liên hệ giao dịch |
| Chi phí chung | Chi phí thực tế nào được giữ tại trung tâm, chi phí nào được phân bổ |
| Lợi nhuận hoặc đóng góp | Công thức, thứ tự tầng và các khoản bị loại trừ |
| Tỷ lệ | Tử số, mẫu số, cách xử lý 0 và số âm |
| Số lượng | Đơn vị tính, quy đổi và các dòng không có số lượng |

Phần “nguồn” cần đủ cụ thể để một người khác truy lại được. Ghi “lấy từ SAP” không giải thích được vì sao tài khoản mới mở trong tháng có hoặc không có trong chỉ tiêu.

## 5. Truy vết luồng nghiệp vụ từ nguồn đến báo cáo

### 5.1. Kiểm tra doanh thu và giá vốn bằng hai nhánh

Một chuỗi bán hàng có thể gồm đơn bán, giao hàng, xuất hàng, hóa đơn và các điều chỉnh liên quan. Khi điều tra biên lợi nhuận, nên lập hai nhánh truy vết:

~~~text
Nhánh doanh thu:
Nguồn bán hàng / ghi nhận doanh thu
    → chứng từ kế toán liên quan
    → tài khoản hoặc value field doanh thu, giảm trừ
    → đặc tính báo cáo

Nhánh giá vốn:
Nguồn xuất hàng / ghi nhận chi phí / điều chỉnh giá vốn
    → chứng từ kế toán liên quan
    → tài khoản hoặc value field giá vốn
    → đặc tính báo cáo
~~~

Không giả định sự kiện lập hóa đơn luôn đồng thời hạch toán giá vốn. Trong một quy trình bán hàng từ tồn kho cụ thể, người học phải tìm chứng từ xuất hàng liên quan; với dự án, dịch vụ hoặc quy trình khác, phải dùng cơ chế ghi nhận phù hợp của chính quy trình đó.

Ngày chứng từ, ngày hạch toán và kỳ báo cáo có thể khác nhau. Một giao dịch bán hàng có hai nhánh nằm ở hai kỳ cần được ghi nhận như một vấn đề phạm vi thời gian để điều tra, không tự thay ngày hoặc loại dòng chỉ để tạo một tỷ lệ đẹp.

### 5.2. Bằng chứng nên giữ ở cấp dòng

| Nhóm thông tin | Trường hoặc dấu vết cần có |
|---|---|
| Định danh kế toán | Company code, năm tài chính, số chứng từ, dòng và ledger liên quan |
| Nguồn nghiệp vụ | Chứng từ tham chiếu, item nguồn, liên hệ giữa các chứng từ |
| Giá trị | Tài khoản/value field, số tiền, loại tiền và dấu |
| Thời gian | Ngày hạch toán, kỳ; ngày nguồn khi cần giải thích |
| Trách nhiệm | Profit center, cost center/order/WBS hoặc đối tượng chịu chi phí |
| Thị trường | Khách hàng, sản phẩm được bán, kênh, vùng và đặc tính cần phân tích |
| Điều chỉnh | Chứng từ đảo, hoàn trả, credit/debit memo, phân bổ hoặc điều chỉnh cuối kỳ |

Không dùng riêng số chứng từ làm khóa duy nhất khi ghép dữ liệu từ nhiều pháp nhân hoặc nhiều năm. Khóa phải đủ định danh dòng trong chính nguồn đang dùng. Khi đưa hai nhánh dữ liệu vào một bảng, kiểm tra quan hệ một-nhiều; một hóa đơn có nhiều item hoặc nhiều dòng kế toán có thể làm doanh thu bị nhân lên nếu nối chỉ bằng số header.

### 5.3. Chi phí liên quan chưa chắc có sẵn mọi đặc tính

Hóa đơn vận chuyển có thể được ghi vào cost center hoặc đối tượng khác; thông tin khách hàng và sản phẩm có thể không đầy đủ như ở dòng bán hàng. Vì vậy phải kiểm tra đồng thời:

1. Chi phí đã được hạch toán vào đúng phạm vi tài khoản chưa?
2. Đối tượng chịu chi phí có đúng mục đích nghiệp vụ không?
3. Profit center của dòng đó có phù hợp trách nhiệm không?
4. Đặc tính thị trường có đủ và có bằng chứng để xác định không?
5. Báo cáo đang chọn những đối tượng và những dòng nào?

Việc gán một khoản chi phí trung tâm cho một khách hàng để xóa cột trống làm thay đổi ý nghĩa quản trị. Nếu chưa có cơ sở nghiệp vụ, giữ khoản đó ở nhóm chưa quy thuộc và đưa vào cầu nối; sau đó xác định quy tắc phân bổ nếu doanh nghiệp thực sự cần nhìn kết quả sau phân bổ.

## 6. Kiểm tra profit center: nguồn gốc, hiệu lực và lịch sử

### 6.1. Lần theo đối tượng tạo ra giá trị

Profit center có thể được duy trì tại đối tượng gốc hoặc được kế thừa. Ví dụ sales order item thường kế thừa profit center từ product; purchase order item có thể nhận từ product hoặc đối tượng quản trị như cost center/WBS. Trường hợp có logic tùy chỉnh phải được nhận diện riêng. [SAP Help — Profit Center Derivation for Objects](https://help.sap.com/docs/PRODUCT_ID/3cb1182b4a184bdd93f8d62e3f1f0741/977f77ca8b2041448156a55c404dee2b.html)

Đó là điểm khởi đầu để truy vết, không phải một thứ tự ưu tiên duy nhất áp dụng cho mọi bút toán. Với một dòng cụ thể, cần xác định quy trình nguồn, đối tượng đã có trên dòng, thời điểm dữ liệu được xác định và các quy tắc liên quan trong hệ thống thực tế.

| Tình huống quan sát | Hướng kiểm tra có ích |
|---|---|
| Doanh thu ở PC-A, giá vốn ở PC-B | So nguồn của hai nhánh, item, thời điểm và master liên quan |
| Chi phí cost center vào PC-S | Kiểm tra quan hệ trách nhiệm và hiệu lực của đối tượng chịu chi phí |
| Giá trị đi vào một profit center ngoài dự kiến | Kiểm tra dữ liệu nguồn, kế thừa, substitution hoặc logic triển khai |
| Báo cáo một node thiếu một profit center | Kiểm tra thành viên, hiệu lực và phiên bản phân cấp dùng để đọc |
| Master hiện tại đúng nhưng kỳ trước khác | Kiểm tra dữ liệu tại thời điểm phát sinh và các chứng từ đã ghi |

Không bắt đầu bằng việc sửa master hiện tại rồi kết luận các chứng từ lịch sử đã được sửa. Cần phân biệt kiểm soát cho giao dịch phát sinh mới với xử lý dữ liệu đã hạch toán.

### 6.2. Phát hiện sai lệch trách nhiệm bằng cầu nối

Giả sử một chi phí 6 thuộc PC-A theo yêu cầu quản trị nhưng đã vào PC-S. Tổng công ty có thể vẫn đúng vì số tiền và tài khoản đúng, trong khi PC-A được trình bày có lợi hơn 6 và PC-S kém hơn 6. Nếu chỉ kiểm tổng công ty, lỗi trách nhiệm này sẽ bị bỏ sót.

Ngược lại, nếu chi phí thực sự do PC-S chịu trách nhiệm, việc chuyển sang PC-A chỉ vì doanh thu ở PC-A có thể làm sai thiết kế quản trị. Cần văn bản hoặc bằng chứng nghiệp vụ xác định trách nhiệm trước khi đề xuất phương án điều chỉnh.

### 6.3. Thay đổi tổ chức và realignment là hai việc phải phân biệt

Realignment có thể điều chỉnh các đặc tính profitability đủ điều kiện. Tuy nhiên trong dữ liệu actual ACDOCA, những trường liên quan G/L như profit center, Segment và functional area không được thay đổi bằng cơ chế realignment này. Các quy tắc với CE4XXXX khác với ACDOCA; không suy việc đổi đặc tính ở một nơi thành việc đã đổi profit center của journal thực tế. [SAP Help — Realignment](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/5850cd57bb4a9254e10000000a441470.html)

Với yêu cầu sửa lịch sử, cần nêu rõ muốn điều chỉnh chiều thị trường để phân tích lại hay cần sửa trách nhiệm kế toán đã ghi. Sau đó chọn quy trình được hỗ trợ, kiểm tra phạm vi ảnh hưởng, log và quyền thực hiện. Không đề xuất sửa trực tiếp bảng dữ liệu.

Một thay đổi chưa hoàn tất kiểm chứng không được mô tả là đã “đồng bộ toàn bộ lịch sử”. Bằng chứng phải cho thấy kỳ nào, những chứng từ nào, chiều nào đã thay đổi và phần nào giữ nguyên theo quy tắc sản phẩm.


## 7. Phân biệt true assignment và attributed assignment

Một dòng journal có thể có **true account assignment** hoặc **attributed account assignment** đến profitability segment. True assignment thường được xác định từ ứng dụng nguồn; attributed assignment bổ sung góc nhìn cho báo cáo. Khả năng sử dụng trong xử lý tiếp theo khác nhau, nên việc nhìn thấy khách hàng trên báo cáo chưa chứng minh dòng đó là một khoản chi phí đã chuyển thực sự đến market segment. [SAP Help — Profitability Characteristics in Journal Entries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f308b841637d48cd90a199065a5a993c.html)

Ví dụ độc lập: một chi phí 10 được ghi nhận thực sự trên cost center CC-MKT. Báo cáo có thể cho phép nhìn khoản này theo một khách hàng được dẫn xuất. Trong phạm vi tính toán, vẫn chỉ có một chi phí 10. Không cộng “10 tại cost center” với “10 theo khách hàng” thành tổng chi phí 20.

Cần phân biệt ba câu hỏi:

| Câu hỏi | Cách kiểm tra |
|---|---|
| Chi phí thực sự đang nằm trên đối tượng nào? | Xem account assignment của dòng nguồn |
| Báo cáo đang trình bày chi phí dưới đặc tính nào? | Xem trường thị trường, loại dòng và định nghĩa báo cáo |
| Chức năng xử lý sau có sử dụng dòng đó không? | Đọc quy tắc chọn dữ liệu của đúng chức năng và release |

Không diễn giải quy tắc thành “mọi attributed item đều bị loại khỏi mọi chức năng”. Chẳng hạn tài liệu Universal Allocation mô tả tùy chọn chọn attributed line items làm dữ liệu tham chiếu khi chạy top-down distribution. Phải kiểm tra tùy chọn và quy trình tương ứng thay vì suy từ một báo cáo tổng hợp. [SAP Help — Attributed Line Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/3cbc36ad8d9b4636860755b1cef3085b-2824.html)

Nếu doanh nghiệp yêu cầu phân bổ chi phí, đặc tả cần nói rõ chi phí nguồn, bên nhận, tiêu thức, kỳ và tác động của bút toán. Một bút toán phân bổ nội bộ có dòng ghi giảm bên gửi và ghi tăng bên nhận không tự tạo thêm chi phí toàn công ty. Khi phân tích sau phân bổ, phải chọn đúng tầng số liệu và tránh cộng cả chi phí gốc lẫn toàn bộ chi phí bên nhận mà bỏ qua phần ghi giảm bên gửi.

## 8. Chọn báo cáo và kiểm soát bộ lọc

### 8.1. Bắt đầu từ câu hỏi, sau đó chọn công cụ

Cần phân biệt báo cáo xem tổng quan với công cụ truy vết. Tổng quan giúp phát hiện vị trí sai lệch; danh sách dòng giúp xác nhận số tiền, tài khoản và nguồn. Một báo cáo thị trường có thể phù hợp để so khách hàng nhưng không có nhiệm vụ bao phủ mọi đối tượng chi phí của công ty.

Ví dụ trong SAP Best Practices được dẫn dưới đây, ứng dụng **Display Line Items - Margin Analysis (F4818)** được dùng với bộ lọc ledger, company code, ngày hạch toán và account assignment type EO. EO trong ví dụ phục vụ xem true assignment đến profitability segment; không lấy bộ lọc mẫu đó làm bộ lọc mặc định cho mọi cuộc đối chiếu. [SAP Help — Display Line Items - Margin Analysis](https://help.sap.com/docs/s4hana-cloud-best-practices/margin-analysis-j55-br/display-line-items-margin-analysis?locale=en-US&state=PRODUCTION&version=2608)

Ứng dụng **Product and Service Margins (New Version), F9104** hỗ trợ phân tích doanh thu, chi phí và đóng góp theo các chiều như khách hàng, sản phẩm, dịch vụ. Chỉ tiêu dựa vào semantic tag trong financial statement version hoặc global hierarchy; thiếu gán tài khoản có thể làm hiển thị thiếu. Phạm vi còn phụ thuộc Object Type; tài liệu nêu EO, SV, SC, PR được điền sẵn và loại OR không được hỗ trợ trong ứng dụng này. Phải kiểm tra đúng release. [SAP Help — Product and Service Margins (New Version)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/b2c5969c651f4af5a2e732176ba3a4ad.html)

Các tên ứng dụng trên là ví dụ có tài liệu nguồn, không phải bảo đảm hệ thống đang dùng đã triển khai hoặc cấp quyền. Nếu dùng báo cáo khác, vẫn áp dụng cùng phương pháp kiểm tra nguồn, công thức và phạm vi.

### 8.2. Bộ lọc phải được lưu như một phần của bằng chứng

| Nhóm điều kiện | Câu hỏi cần trả lời |
|---|---|
| Tổ chức | Có cùng company code? Có chọn cùng profit center hoặc node không? |
| Sổ và tiền tệ | Có cùng ledger, currency type và cách quy đổi không? |
| Thời gian | Theo posting date, kỳ hay một trường ngày khác? Có cùng thời điểm chốt không? |
| Dữ liệu | Actual, plan hay predictive? Có loại dòng không phù hợp không? |
| Đối tượng | Có lọc EO hoặc loại đối tượng khác? Có loại mất cost center/order không? |
| Chỉ tiêu | Có cùng tài khoản, value field, semantic tag và công thức không? |
| Đặc tính | Có bỏ dòng trống khách hàng/sản phẩm hoặc chỉ chọn “đã gán” không? |
| Hiển thị | Có node ẩn, dòng tổng trùng, điều kiện top-N hoặc làm tròn không? |

Một báo cáo đã lưu variant có thể giữ điều kiện từ lần sử dụng trước. Khi tổng không khớp, xuất hoặc ghi lại điều kiện đang thực sự có hiệu lực; chỉ chụp vùng số tổng chưa đủ để tái lập.

Khi thêm một chiều drilldown mà tổng thay đổi, điều tra xem hệ thống có lọc bỏ giá trị trống, chuyển phạm vi hoặc dùng một nguồn khác không. Với cùng tập dòng và cùng phép cộng, thay đổi cách nhóm tự nó không tạo hay xóa số tiền.

### 8.3. Kiểm soát dữ liệu trích xuất

Nếu đối chiếu bằng bảng tính hoặc công cụ phân tích, cần giữ bản dữ liệu nguồn có khóa dòng và không cộng các dòng tổng vào dòng chi tiết. Kiểm tra:

- Số lượng dòng trước và sau khi nối với dữ liệu chủ.
- Tổng số tiền trước và sau khi thêm các thuộc tính mô tả.
- Giá trị không tìm được ở bảng phân loại.
- Một khóa nguồn xuất hiện nhiều lần trong kết quả nối.
- Đơn vị tiền, dấu và quy tắc làm tròn.

Ví dụ tổng giá vốn gốc là 174. Sau khi nối mô tả sản phẩm thành 348, trước hết tìm khóa bị nhân đôi; không kết luận giá vốn SAP tăng gấp đôi. Việc giữ tổng khi làm giàu dữ liệu là một kiểm tra kỹ thuật cho phép người làm chức năng tin vào bảng phân tích tiếp theo.

## 9. Ca giả định CO009-EX: cùng dữ liệu, nhiều góc nhìn

### 9.1. Dữ kiện và giả định

Một doanh nghiệp giả định phân tích một company code trong kỳ 11/N, theo một ledger actual và một loại tiền thống nhất. Đơn vị tất cả bảng ở phần này là **triệu VND**. Không xét thuế, chênh lệch tỷ giá, số dư đầu kỳ hay giao dịch nội bộ. Doanh thu và chi phí dưới đây đã thuộc cùng phạm vi kỳ để tập trung vào cách nhóm và đối chiếu.

PC-A và PC-B chịu trách nhiệm hai nhóm hoạt động kinh doanh; PC-S theo dõi chi phí trung tâm. Bốn nhóm dòng bán hàng S1–S4 đã có đặc tính thị trường đầy đủ. Vận chuyển trực tiếp đã được xác định có quan hệ với đúng nhóm bán hàng. Chi phí chung vẫn được giữ tại các profit center, **chưa phân bổ đến khách hàng hoặc sản phẩm**.

Giá vốn trong ca chính là số đã chốt theo giả định. Không cần suy ra thêm điều chỉnh giá, COGS split hoặc settlement ngoài dữ kiện. Các nhánh minh họa sau được đánh dấu riêng và không được cộng thêm vào ca chính.

| Nhóm dòng | Profit center | Khách hàng | Sản phẩm | Doanh thu trước giảm trừ | Giảm trừ | Giá vốn | Vận chuyển trực tiếp |
|---|---|---|---|---:|---:|---:|---:|
| S1 | PC-A | C1 | X | 100 | 10 | 54 | 6 |
| S2 | PC-A | C2 | Y | 60 | 0 | 42 | 3 |
| S3 | PC-B | C1 | Y | 80 | 0 | 48 | 4 |
| S4 | PC-B | C2 | X | 50 | 0 | 30 | 2 |
| **Tổng** | | | | **290** | **10** | **174** | **15** |

Chi phí chung của cùng phạm vi:

| Nhóm chi phí | Profit center | Số tiền | Khách hàng/sản phẩm |
|---|---|---:|---|
| Chi phí chung đơn vị A | PC-A | 12 | Chưa quy thuộc thị trường |
| Chi phí chung đơn vị B | PC-B | 8 | Chưa quy thuộc thị trường |
| Chi phí trung tâm | PC-S | 5 | Chưa quy thuộc thị trường |
| **Tổng** | | **25** | |

Đây là dữ liệu tổng hợp cho bài học, không phải mô tả rằng SAP chỉ tạo một dòng kế toán cho mỗi S1–S4. Trong hệ thống thật, phải mở rộng về các dòng nguồn để kiểm chứng.

### 9.2. Tính các tầng kết quả

| Nhóm dòng | Doanh thu thuần | Giá vốn | Lãi gộp | Vận chuyển trực tiếp | Đóng góp |
|---|---:|---:|---:|---:|---:|
| S1 | 90 | 54 | 36 | 6 | 30 |
| S2 | 60 | 42 | 18 | 3 | 15 |
| S3 | 80 | 48 | 32 | 4 | 28 |
| S4 | 50 | 30 | 20 | 2 | 18 |
| **Tổng** | **280** | **174** | **106** | **15** | **91** |

Cách kiểm một dòng:

~~~text
S1:
Doanh thu thuần = 100 − 10 = 90
Lãi gộp = 90 − 54 = 36
Đóng góp = 36 − 6 = 30
~~~

Cách kiểm tổng:

~~~text
Doanh thu thuần = 290 − 10 = 280
Lãi gộp = 280 − 174 = 106
Đóng góp trước chi phí chung = 106 − 15 = 91
Kết quả sau chi phí chung = 91 − 25 = 66
~~~

Nếu một báo cáo cho 106 và báo cáo khác cho 91, cần xem một bên dừng ở lãi gộp còn bên kia đã trừ vận chuyển. Chênh lệch 15 có thể là khác định nghĩa chỉ tiêu; chưa phải bằng chứng thiếu chứng từ.

### 9.3. Góc nhìn profit center

| Profit center | Doanh thu thuần | Giá vốn | Vận chuyển trực tiếp | Đóng góp | Chi phí chung | Kết quả sau chi phí chung |
|---|---:|---:|---:|---:|---:|---:|
| PC-A | 150 | 96 | 9 | 45 | 12 | 33 |
| PC-B | 130 | 78 | 6 | 46 | 8 | 38 |
| PC-S | 0 | 0 | 0 | 0 | 5 | -5 |
| **Tổng** | **280** | **174** | **15** | **91** | **25** | **66** |

Các phép đối chiếu:

- PC-A nhận S1 và S2: đóng góp 30 + 15 = 45; trừ chi phí chung 12 còn 33.
- PC-B nhận S3 và S4: đóng góp 28 + 18 = 46; trừ chi phí chung 8 còn 38.
- PC-S không có doanh thu trong ca này, nhưng có chi phí trung tâm 5.
- Tổng kết quả bằng 33 + 38 − 5 = 66.

PC-B có doanh thu thấp hơn PC-A nhưng kết quả sau chi phí chung cao hơn. Để giải thích, phải xét kết cấu giá vốn, vận chuyển và chi phí chung; chỉ so tổng doanh thu chưa đủ.

Không bỏ PC-S khỏi báo cáo tổng vì không có doanh thu. Nếu chỉ lấy PC-A và PC-B, kết quả là 71, cao hơn tổng công ty 5. Đây là khác biệt phạm vi có thể giải thích trực tiếp bằng chi phí trung tâm.

### 9.4. Góc nhìn khách hàng

| Khách hàng | Doanh thu thuần | Giá vốn | Vận chuyển trực tiếp | Đóng góp trước chi phí chung | Tỷ lệ đóng góp |
|---|---:|---:|---:|---:|---:|
| C1 | 170 | 102 | 10 | 58 | 34,12% |
| C2 | 110 | 72 | 5 | 33 | 30,00% |
| **Tổng** | **280** | **174** | **15** | **91** | **32,50%** |

C1 gồm S1 và S3; C2 gồm S2 và S4. Số 58 và 33 chưa bao gồm 25 chi phí chung. Vì chưa có quy tắc phân bổ, không gọi 58 là “lợi nhuận cuối cùng của C1” và 33 là “lợi nhuận cuối cùng của C2”.

Tỷ lệ tổng là 91 / 280 = 32,50%, không phải trung bình cộng của 34,12% và 30,00%. C1 và C2 có quy mô doanh thu khác nhau.

### 9.5. Góc nhìn sản phẩm

| Sản phẩm | Doanh thu thuần | Giá vốn | Vận chuyển trực tiếp | Đóng góp trước chi phí chung |
|---|---:|---:|---:|---:|
| X | 140 | 84 | 8 | 48 |
| Y | 140 | 90 | 7 | 43 |
| **Tổng** | **280** | **174** | **15** | **91** |

X và Y có doanh thu bằng nhau nhưng đóng góp khác nhau. Sản phẩm X có giá vốn thấp hơn 6 và vận chuyển cao hơn 1, nên đóng góp cao hơn 5. Phân tích này không tự cho biết đơn vị nào chịu trách nhiệm toàn bộ sản phẩm X vì X xuất hiện ở cả PC-A và PC-B.

### 9.6. Kết hợp trách nhiệm tổ chức với khách hàng

Ma trận dưới đây chỉ trình bày đóng góp trước chi phí chung:

| Profit center | C1 | C2 | Tổng |
|---|---:|---:|---:|
| PC-A | 30 | 15 | 45 |
| PC-B | 28 | 18 | 46 |
| **Tổng** | **58** | **33** | **91** |

Đọc theo hàng trả lời câu hỏi về profit center; đọc theo cột trả lời câu hỏi về khách hàng. Tổng ma trận vẫn là 91. Không cộng tổng hàng 91 với tổng cột 91.

Ma trận còn giúp tránh một kết luận vội vàng: C1 tạo tổng đóng góp cao hơn, nhưng không có nghĩa mọi giao dịch C1 ở mọi profit center đều tốt hơn mọi giao dịch C2. Cần xem tỷ lệ, quy mô và những chi phí đã được đưa vào từng ô.

### 9.7. Cầu nối từ thị trường đến toàn công ty

| Bước cầu nối | Tác động | Số lũy kế |
|---|---:|---:|
| Đóng góp của các dòng có đặc tính thị trường | 91 | 91 |
| Trừ chi phí chung PC-A chưa quy thuộc thị trường | -12 | 79 |
| Trừ chi phí chung PC-B chưa quy thuộc thị trường | -8 | 71 |
| Trừ chi phí trung tâm PC-S chưa quy thuộc thị trường | -5 | 66 |
| **Kết quả sau chi phí chung cùng phạm vi** | | **66** |

Không có 25 bị mất khỏi hệ thống. Nó nằm ngoài tầng đóng góp theo khách hàng/sản phẩm đang trình bày. Cầu nối chỉ ra vị trí của khoản đó và bảo toàn số tổng.

Nếu sau này doanh nghiệp muốn phân bổ 25, phải tạo một phiên bản phân tích sau phân bổ có tiêu thức rõ ràng. Không tiếp tục lấy đóng góp sau phân bổ rồi trừ thêm toàn bộ 25 lần thứ hai.

### 9.8. Một nhánh phân bổ giả định để hiểu tác động

Nhánh này chỉ là phép tính quản trị trên dữ liệu ca chính, không khẳng định một chu kỳ phân bổ SAP đã được cấu hình hoặc thực thi. Giả sử doanh nghiệp quyết định phân bổ toàn bộ 25 theo doanh thu thuần của hai khách hàng.

~~~text
C1 nhận chi phí chung = 25 × 170 / 280 = 15,178571...
C2 nhận chi phí chung = 25 × 110 / 280 =  9,821429...

C1 sau phân bổ = 58 − 15,178571... = 42,821429...
C2 sau phân bổ = 33 −  9,821429... = 23,178571...
Tổng sau phân bổ = 66
~~~

Nếu trình bày hai chữ số thập phân, C1 là 42,82 và C2 là 23,18; tổng vẫn 66,00 trong ví dụ này. Với nhiều dòng hơn, phải quy định cách xử lý phần dư do làm tròn.

Kết quả sau phân bổ phụ thuộc tiêu thức đã chọn. Nó không thay thế thông tin trách nhiệm PC-A, PC-B, PC-S trong bảng gốc. Hai báo cáo có thể cùng cần thiết để người quản lý hiểu cả trách nhiệm phát sinh và hiệu quả thị trường sau phân bổ.

## 10. COGS split: chi tiết hóa giá vốn và tránh cộng trùng

SAP mô tả COGS split là việc tách giá vốn theo cost component vào các tài khoản dựa trên cost splitting profile. Chứng từ split được lưu riêng với chứng từ giá vốn gốc; cần kiểm tra tài khoản nguồn, đích và đối ứng. [SAP Help — Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/2dd0c7548342b109e10000000a423f68.html?q=commitment)

Dưới đây là nhánh minh họa độc lập cho giá vốn 54 của S1. Chỉ dùng tên tài khoản giả định, không dùng làm chỉ dẫn account determination.

| Dòng minh họa | Số tiền chi phí theo dấu quản trị |
|---|---:|
| Giá vốn gốc trên tài khoản nguồn | +54 |
| Dòng đối ứng khi tách, làm giảm tài khoản nguồn | -54 |
| Giá vốn vật liệu trên tài khoản đích | +36 |
| Giá vốn sản xuất trên tài khoản đích | +12 |
| Giá vốn overhead sản xuất trên tài khoản đích | +6 |
| **Giá vốn ròng** | **54** |

Phép kiểm tra là 54 − 54 + 36 + 12 + 6 = 54. Không cộng giá vốn gốc 54 với tổng tài khoản đích 54 rồi kết luận giá vốn bằng 108.

Có thể phân tích theo tổng giá vốn ròng hoặc theo các thành phần 36, 12, 6. Dù chọn cách nào, phạm vi tài khoản phải xử lý đúng cả dòng nguồn và đối ứng. Cũng phải kiểm tra công thức chỉ tiêu không bỏ một tài khoản đích mới hoặc lấy lại nguồn mà thiếu đối ứng.

Các dấu trong bảng là cách quy đổi để dễ đọc chi phí, không thay cho kiểm tra debit/credit và dấu trong công cụ thực tế. Nếu phát sinh đảo hoặc điều chỉnh, cần đưa đủ chuỗi chứng từ vào phạm vi đối chiếu. Không giả định toàn bộ giá trị split luôn phát sinh trong cùng một dòng hay cùng một chứng từ với nguồn.

Để kiểm chứng một trường hợp, giữ ít nhất: chứng từ nguồn, chứng từ split, ledger, tổng trước tách, tổng sau tách và phân bố theo tài khoản. Mục tiêu là chứng minh chi tiết thay đổi nhưng tổng giá vốn được giải thích đầy đủ trong phạm vi đã chọn.


## 11. Nếu vận hành song song với costing-based CO-PA

### 11.1. Không đối chiếu chỉ bằng tên cột

Một báo cáo theo tài khoản và một báo cáo theo value field có thể tổ chức giá trị khác nhau. Cần lập bảng cho từng nhóm nội dung:

| Thành phần đối chiếu | Nội dung phải làm rõ |
|---|---|
| Doanh thu và giảm trừ | Tài khoản nào chuyển vào value field nào; dấu và phạm vi nguồn |
| Giá vốn | Cơ sở định giá và thời điểm giá trị được ghi nhận |
| Chi phí trực tiếp khác | Nguồn vào báo cáo, cách gán đối tượng và thời điểm |
| Chi phí chung | Đã chuyển, phân bổ hoặc được bao phủ đến đâu |
| Điều chỉnh cuối kỳ | Khoản nào đã vào từng hệ báo cáo tại thời điểm trích số |
| Tiền tệ | Cùng loại tiền hay có bước quy đổi cần giải thích |
| Loại dữ liệu | Chỉ actual hay có thêm plan/loại dữ liệu khác |

Không cố ép value field thành tài khoản bằng cách đặt tên giống nhau. Quan hệ cần được chứng minh bằng cấu hình chuyển giá trị và chứng từ mẫu, sau đó kiểm tổng theo phạm vi.

### 11.2. Cầu nối minh họa, tách khỏi ca chính

Giả sử một hệ thống có hỗ trợ hai phương án đang lập bảng so sánh với các giả định sau:

- Doanh thu thuần ở cả hai báo cáo là 280.
- Vận chuyển trực tiếp ở cả hai báo cáo là 15.
- Chi phí chung được đưa vào cả hai là 25.
- Báo cáo value field đang có giá vốn 169.
- Báo cáo theo tài khoản có giá vốn 174.
- Hồ sơ đối chiếu đã xác nhận chênh lệch giá vốn gồm 3 do cơ sở định giá và 2 do một điều chỉnh đã vào báo cáo theo tài khoản nhưng chưa vào phạm vi báo cáo value field tại thời điểm lấy số.

Đây là dữ kiện giả định, không phải quy tắc rằng costing-based CO-PA luôn có giá vốn thấp hơn hoặc luôn thiếu điều chỉnh.

~~~text
Kết quả báo cáo value field = 280 − 169 − 15 − 25 = 71

Cầu nối về báo cáo theo tài khoản:
71
− 3: khác biệt giá vốn do cơ sở định giá đã được xác nhận
− 2: khác biệt do điều chỉnh tại thời điểm báo cáo
= 66

Kết quả báo cáo theo tài khoản = 280 − 174 − 15 − 25 = 66
~~~

Một cầu nối chỉ ghi “chênh lệch CO-PA 5” chưa đủ. Mỗi khoản 3 và 2 phải có nguồn, phạm vi, người xác nhận và hướng xử lý. Nếu số 2 sẽ hết ở lần xử lý sau, cần xác định thời điểm kiểm lại; nếu số 3 là khác biệt có chủ đích, cần giải thích mục tiêu quản trị.

Không nhập thêm bút toán chỉ để làm hai tổng bằng nhau trước khi biết nguyên nhân. Có trường hợp cần sửa lỗi dữ liệu; cũng có trường hợp cần giữ hai cơ sở và công bố cầu nối.

## 12. Các tình huống sai lệch và cách khoanh vùng

Mỗi tình huống dưới đây là một nhánh riêng. Chỉ áp dụng những thay đổi được nêu; không cộng các nhánh với nhau.

### 12.1. Chi phí vận chuyển sai profit center và thiếu khách hàng

Lấy ca CO009-EX làm gốc. Giả sử riêng vận chuyển 6 của S1 bị ghi tại PC-S thay vì PC-A, đồng thời báo cáo thị trường chưa quy thuộc khoản 6 đó cho C1. Tài khoản và số tiền chi phí vẫn thuộc kỳ.

Kết quả theo trách nhiệm:

| Profit center | Kết quả đúng của ca gốc | Kết quả khi sai lệch nêu trên | Chênh lệch |
|---|---:|---:|---:|
| PC-A | 33 | 39 | +6 |
| PC-B | 38 | 38 | 0 |
| PC-S | -5 | -11 | -6 |
| **Tổng** | **66** | **66** | **0** |

Kết quả theo khách hàng trước chi phí chung:

- C1 bị trình bày đóng góp 64 thay vì 58 do thiếu vận chuyển 6.
- C2 vẫn là 33.
- Tổng các khách hàng đang hiển thị là 97.
- Cầu nối phải trừ chi phí vận chuyển chưa quy thuộc 6 và chi phí chung 25: 97 − 6 − 25 = 66.

Tình huống này có hai vấn đề khác nhau: trách nhiệm profit center và phân loại thị trường. Sửa được đặc tính khách hàng chưa chứng minh profit center đã đúng; tổng công ty không đổi cũng chưa chứng minh trách nhiệm từng đơn vị đã đúng.

Bằng chứng cần lấy là dòng vận chuyển 6, đối tượng hạch toán thực sự, profit center trên dòng, các đặc tính thị trường, master liên quan và bộ lọc báo cáo. Không chuyển số bằng tay trong bảng kết quả để che sai lệch.

### 12.2. Báo cáo bỏ một tài khoản chi phí

Trong một nhánh độc lập, giả sử tất cả chứng từ của ca gốc đúng, nhưng báo cáo kết quả sau chi phí chung chưa bao phủ tài khoản chứa chi phí 8 của PC-B. Báo cáo có thể cho kết quả 74 thay vì 66.

Cách khoanh vùng:

1. Xác nhận số 8 có trong journal cùng kỳ và cùng ledger.
2. Kiểm tra tài khoản này có thuộc phạm vi chỉ tiêu của báo cáo hay không.
3. Kiểm tra mapping, node hoặc semantic tag tùy công cụ đang dùng.
4. Sửa định nghĩa báo cáo nếu đã xác nhận thiếu phạm vi.
5. Chạy lại cùng điều kiện và đối chiếu tác động đúng 8.

Nếu nguồn đã có chi phí 8, tạo thêm một chứng từ chi phí 8 sẽ làm nguồn sai. Đây là ví dụ cần sửa lớp biểu diễn sau khi có bằng chứng, không mặc định mọi chênh lệch là lỗi hạch toán.

### 12.3. Giá vốn và doanh thu nằm ở hai kỳ

Ví dụ độc lập: một giao dịch có doanh thu 30 và giá vốn 18. Chứng từ giá vốn thuộc kỳ 11/N, doanh thu thuộc kỳ 12/N theo dữ kiện nguồn của tình huống. Không có giao dịch này trong các bảng CO009-EX.

| Phạm vi | Doanh thu | Giá vốn | Chênh lệch hai khoản đang xét |
|---|---:|---:|---:|
| Kỳ 11/N | 0 | 18 | -18 |
| Kỳ 12/N | 30 | 0 | 30 |
| Hai kỳ cộng lại | 30 | 18 | 12 |

Bảng chỉ chỉ ra tác động của phạm vi thời gian, không kết luận hạch toán đúng hay sai. Cần kiểm tra sự kiện thực tế, ngày hạch toán, quy tắc ghi nhận và xử lý cuối kỳ của quy trình áp dụng. Không đưa doanh thu chưa được ghi nhận vào báo cáo actual kỳ 11 bằng một phép cộng thủ công rồi gọi đó là kết quả kế toán.

Nếu cần báo cáo theo vòng đời giao dịch, ghi rõ đó là một góc nhìn khác với P&L theo kỳ. Cả hai báo cáo phải có thể truy về dữ liệu và tiêu chí lựa chọn.

### 12.4. Hoàn trả và giảm giá có tác động khác nhau

Ví dụ độc lập: doanh nghiệp ghi giảm doanh thu 20 do hoàn trả, đồng thời có chứng từ ghi giảm giá vốn 12 và phát sinh chi phí vận chuyển hoàn trả 2. Các khoản đã thuộc cùng phạm vi giả định.

~~~text
Tác động đến đóng góp = −20 − (−12) − 2 = −10
~~~

Không trình bày giảm giá vốn 12 như một khoản chi phí tăng thêm. Nếu chỉ là giảm giá bán 20 mà không có hàng hoàn và không có dữ kiện ghi giảm giá vốn, không tự tạo phần giá vốn hoàn 12. Phải phân biệt lý do điều chỉnh và kiểm chuỗi chứng từ thực tế.

Đối với báo cáo theo khách hàng hoặc sản phẩm, cần kiểm tra các đặc tính trên dòng điều chỉnh có liên hệ phù hợp với giao dịch gốc không. Một điều chỉnh đi vào nhóm trống có thể làm khách hàng gốc nhìn tốt hơn dù tổng công ty đã đúng.

### 12.5. Dữ liệu chủ hiện tại khác thời điểm phát sinh

Giả sử sản phẩm X chuyển trách nhiệm từ một đơn vị sang đơn vị khác từ đầu tháng mới. Một báo cáo lấy profit center đã ghi trên journal và một bảng tùy chỉnh nối lại toàn bộ giao dịch với master hiện tại có thể nhóm lịch sử khác nhau.

Điều cần quyết định là báo cáo cần phản ánh trách nhiệm tại thời điểm phát sinh hay cần một góc nhìn quản trị được tổ chức lại. Không thể trả lời bằng cách luôn dùng master mới nhất. Đặc tả phải ghi quy tắc thời gian; bằng chứng đối chiếu phải chỉ rõ báo cáo nào dùng dữ liệu đã ghi và báo cáo nào dùng thuộc tính tính lại.

Đây cũng là lý do cần lưu ngày hiệu lực và không dùng thay đổi dữ liệu chủ làm bằng chứng rằng số kế toán của kỳ cũ đã thay đổi.

## 13. Bài thực hành tự đối chiếu

### 13.1. Đề bài

Đây là một ca mới, độc lập với CO009-EX. Toàn bộ dữ kiện ở đơn vị **triệu VND**, cùng company code, ledger actual, loại tiền và kỳ giả định. Không có thuế, tỷ giá, giao dịch nội bộ hoặc khoản nào ngoài bảng.

| Nhóm | Profit center | Khách hàng | Sản phẩm | Doanh thu thuần | Giá vốn | Vận chuyển trực tiếp |
|---|---|---|---|---:|---:|---:|
| T1 | PC-E | CU1 | P1 | 120 | 72 | 8 |
| T2 | PC-W | CU2 | P2 | 80 | 52 | 4 |

Chi phí chung chưa quy thuộc khách hàng/sản phẩm:

| Profit center | Chi phí chung |
|---|---:|
| PC-E | 10 |
| PC-W | 6 |
| PC-C | 4 |

Hãy giải các yêu cầu trước khi mở phần tự đối chiếu:

1. Tính lãi gộp và đóng góp sau vận chuyển của T1, T2 và toàn bộ ca.
2. Tính kết quả từng profit center sau chi phí chung và kết quả tổng.
3. Tính tỷ lệ đóng góp toàn ca theo doanh thu thuần.
4. Lập cầu nối từ tổng đóng góp khách hàng đến kết quả công ty.
5. Trong một nhánh lỗi riêng, chi phí vận chuyển 4 của T2 vẫn có trên tài khoản và đúng PC-W, nhưng báo cáo khách hàng chưa gán khoản này cho CU2. Tính tổng đóng góp khách hàng đang hiển thị và cầu nối về kết quả công ty. Kết quả profit center có nhất thiết đổi không?
6. Với nhánh lỗi đó, liệt kê bằng chứng cần có trước khi đề xuất sửa.
7. Một người đề nghị phân bổ toàn bộ chi phí chung theo doanh thu. Tính kết quả khách hàng sau phân bổ trong ca gốc; giải thích vì sao không trừ chi phí chung lần nữa.

Phần 5–6 chỉ thay trạng thái phân loại thị trường của khoản vận chuyển 4. Không đổi trách nhiệm profit center, không mất chứng từ và không thay tài khoản. Phần 7 quay lại ca gốc, không dùng số liệu của nhánh lỗi.

### 13.2. Tự đối chiếu phép tính

**Yêu cầu 1:**

| Nhóm | Doanh thu thuần | Giá vốn | Lãi gộp | Vận chuyển | Đóng góp |
|---|---:|---:|---:|---:|---:|
| T1 | 120 | 72 | 48 | 8 | 40 |
| T2 | 80 | 52 | 28 | 4 | 24 |
| **Tổng** | **200** | **124** | **76** | **12** | **64** |

**Yêu cầu 2:**

| Profit center | Đóng góp | Chi phí chung | Kết quả |
|---|---:|---:|---:|
| PC-E | 40 | 10 | 30 |
| PC-W | 24 | 6 | 18 |
| PC-C | 0 | 4 | -4 |
| **Tổng** | **64** | **20** | **44** |

**Yêu cầu 3:** Tỷ lệ đóng góp toàn ca = 64 / 200 × 100 = **32%**.

**Yêu cầu 4:** Tổng đóng góp khách hàng 64 − chi phí chung chưa quy thuộc 20 = **44**.

**Yêu cầu 5:** CU1 vẫn có đóng góp 40. CU2 bị trình bày 28 vì thiếu vận chuyển 4, nên tổng khách hàng đang hiển thị là 68. Cầu nối là 68 − vận chuyển chưa quy thuộc 4 − chi phí chung 20 = **44**. Theo dữ kiện, kết quả profit center vẫn là 30, 18 và -4; chỉ phân loại thị trường của khoản 4 đang có vấn đề.

**Yêu cầu 6:** Cần tối thiểu các bằng chứng sau:

- Dòng chi phí vận chuyển 4, tài khoản, kỳ, ledger và loại tiền.
- Đối tượng hạch toán gốc và PC-W trên dòng.
- Quan hệ nghiệp vụ giữa khoản vận chuyển với T2/CU2/P2.
- Các trường thị trường và loại assignment mà công cụ cho phép kiểm tra.
- Bộ lọc, công thức và phạm vi đối tượng của báo cáo khách hàng.
- Dữ liệu và quy tắc liên quan tại thời điểm phát sinh, cùng kết quả mong đợi đã được xác nhận.

Chỉ khi thấy dòng nguồn có đặc tính đúng nhưng báo cáo loại ra mới có căn cứ tập trung vào báo cáo. Nếu dòng nguồn chưa có đặc tính, phải điều tra nguyên nhân tại nguồn/dẫn xuất trong phạm vi hỗ trợ trước khi chọn phương án.

**Yêu cầu 7:** Chi phí chung 20 được phân bổ theo doanh thu 120:80, tức 60%:40%.

~~~text
CU1 nhận 20 × 60% = 12 → sau phân bổ = 40 − 12 = 28
CU2 nhận 20 × 40% =  8 → sau phân bổ = 24 −  8 = 16
Tổng sau phân bổ = 28 + 16 = 44
~~~

Số 44 đã chứa toàn bộ chi phí chung 20. Trừ thêm 20 sẽ tạo kết quả sai 24. Cần giữ nhãn “trước phân bổ” và “sau phân bổ” để người sử dụng nhận biết tầng phân tích.

### 13.3. Nếu thực hành trên một hệ thống học tập

Chỉ thực hiện thao tác phù hợp quyền và môi trường được giao. Bắt đầu bằng các báo cáo đọc dữ liệu; không tạo chứng từ để tái tạo ví dụ nếu chưa có dữ liệu chủ và kịch bản được chuẩn bị cho môi trường đó.

Ghi hai cột riêng:

| Nội dung | Cách ghi |
|---|---|
| Kết quả mong đợi | Tính từ dữ kiện hoặc đặc tả đã xác nhận |
| Kết quả quan sát | Số thực thấy trên hệ thống, kèm bộ lọc và định danh bằng chứng |

Nếu chưa chạy SAP, để kết quả quan sát là “chưa thực hiện”. Không điền số đáp án vào cột quan sát rồi đánh dấu kiểm thử thành công.

## 14. Mẫu hồ sơ phân tích có thể bàn giao

Một hồ sơ tốt cho phép người khác tái lập và xác nhận nguyên nhân, không chỉ biết đã có chênh lệch. Có thể dùng cấu trúc sau:

~~~text
Câu hỏi kinh doanh:
Chỉ tiêu đang so sánh:
Định nghĩa và công thức:
Sản phẩm / edition / release:
Phương án profitability đã xác nhận:
Company code / controlling area:
Ledger / loại tiền / kỳ / thời điểm lấy số:
Báo cáo A và điều kiện chọn:
Báo cáo B và điều kiện chọn:

Kết quả mong đợi:
Kết quả quan sát:
Chênh lệch:

Các dòng nguồn tạo ra chênh lệch:
Phân loại nguyên nhân:
  - Phạm vi / bộ lọc
  - Chỉ tiêu / mapping
  - Thời điểm / cơ sở định giá
  - Dữ liệu chủ / dẫn xuất / trách nhiệm
  - Chứng từ / xử lý nghiệp vụ
  - Trích xuất / ghép dữ liệu
Nguyên nhân đã xác nhận:
Bằng chứng:
Hướng xử lý được đề xuất:
Phạm vi kiểm tra lại:
Trạng thái chưa giải quyết:
~~~

Không coi danh sách nguyên nhân khả dĩ là nguyên nhân đã xác nhận. Ví dụ “có thể do derivation” chỉ là giả thuyết; kết luận cần chỉ ra dòng nào nhận giá trị nào, vì quy tắc nào và khác gì với yêu cầu đã thống nhất.

Sau một sửa đổi, cần kiểm lại đồng thời số tổng và cách phân bố:

1. Tổng theo tài khoản hoặc value field có được giải thích không?
2. Tổng theo profit center và tổng theo thị trường có cầu nối đầy đủ không?
3. Các dòng chưa quy thuộc có còn được nhìn thấy không?
4. Dòng bị tác động và mẫu giao dịch liên quan có nhận đúng đặc tính không?
5. Có xuất hiện cộng trùng, mất dòng hoặc thay đổi ngoài phạm vi không?
6. Người sử dụng có phân biệt được các tầng trước/sau phân bổ và actual/predictive không?

Không mở rộng việc kiểm thử sang một quy trình khác chỉ vì báo cáo cùng tên. Chọn mẫu bổ sung dựa trên nguyên nhân và phạm vi ảnh hưởng thực tế, chẳng hạn một loại nguồn khác cùng chịu một quy tắc dẫn xuất đã sửa.

## 15. Những cách hiểu cần tránh

| Cách hiểu dễ gây sai | Cách đọc có căn cứ |
|---|---|
| Profit center chính là khách hàng hoặc phân khúc thị trường | Xác định riêng trách nhiệm tổ chức và đặc tính thị trường |
| Có số liệu theo khách hàng nghĩa là chi phí đã được chuyển thực sự đến khách hàng | Kiểm tra đối tượng nguồn, assignment và cách báo cáo |
| Cộng tổng profit center với tổng khách hàng sẽ ra tổng công ty | Đây có thể là hai cách nhóm cùng một tập dòng |
| Mọi “margin” có cùng công thức | Ghi tài khoản/nguồn và từng tầng chi phí của chỉ tiêu |
| Báo cáo profitability phải tự bằng toàn bộ P&L | Chuẩn hóa phạm vi và đưa khoản chưa quy thuộc vào cầu nối |
| Tổng công ty đúng thì từng profit center đúng | Kiểm thêm phân bố trách nhiệm |
| Mọi edition cấu hình CO-PA giống nhau | Xác nhận tính năng và tài liệu của đúng sản phẩm |
| Đổi master sẽ sửa mọi journal lịch sử | Kiểm thời điểm hiệu lực và quy trình xử lý lịch sử được hỗ trợ |
| COGS split tạo thêm một lần giá vốn | Đọc cả dòng gốc, đối ứng và tài khoản đích theo số ròng |
| Khoản chênh lệch phải được giải quyết bằng bút toán bổ sung | Tìm nguyên nhân trước; có thể cần sửa bộ lọc hoặc định nghĩa báo cáo |

Người phân tích cần trả lời được ba điều với mỗi con số: **nó thuộc tầng chỉ tiêu nào, đang được nhóm theo chiều nào và có thể truy về những dòng nguồn nào**. Khi ba câu hỏi đó rõ ràng, profit center và profitability trở thành hai góc nhìn có thể đối chiếu để giải thích kết quả nghiệp vụ.
