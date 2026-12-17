# Xác định profit center, cost center và các chiều phân tích quản trị

## Mục tiêu học tập

Khi một khoản chi phí được hạch toán đúng tài khoản nhưng về sai bộ phận, tổng chi phí doanh nghiệp vẫn có thể đúng trong khi báo cáo quản trị sai. Ngược lại, có doanh thu theo sản phẩm chưa đồng nghĩa doanh nghiệp đã biết kết quả của từng đơn vị chịu trách nhiệm. Người làm SAP Functional cần tách câu hỏi về loại chi phí, trách nhiệm phát sinh, đối tượng tạo ra đầu ra và kết quả kinh doanh.

Cost center, profit center và các chiều phân tích khác giúp trả lời những câu hỏi đó. Thiết kế phải đi từ nhu cầu quản trị tới dữ liệu chủ, quy tắc dẫn xuất, chứng từ và báo cáo; không chỉ tạo danh sách mã theo sơ đồ phòng ban.

Sau bài học, bạn có thể:

- Phân biệt cost center với profit center và các đối tượng liên quan.
- Chọn chiều phân tích theo câu hỏi quản trị, tránh tạo quá nhiều đối tượng trùng mục đích.
- Thiết kế cấp tổng hợp, hiệu lực, nguồn dữ liệu và trách nhiệm duy trì.
- Kiểm chứng cách các chiều quản trị đi vào giao dịch FI, MM, SD, PP và logistics.
- Đối chiếu phân bổ và báo cáo mà không cộng trùng cùng một giá trị.

Bài dùng khái niệm ERP truyền thống và ví dụ S/4HANA ở mức nghiệp vụ. Nguồn dẫn xuất, công cụ dữ liệu chủ, cơ chế phân bổ và báo cáo phải được kiểm tra theo SAP ECC hoặc SAP S/4HANA, release và edition thực tế.

## 1. Bắt đầu từ câu hỏi quản trị

Trước khi đề xuất một mã mới, hãy viết rõ người quản lý muốn quyết định điều gì.

| Câu hỏi | Đối tượng hoặc chiều cần đánh giá |
|---|---|
| Chi phí là điện, lương hay khấu hao? | Tài khoản hoặc phân loại chi phí thích hợp |
| Bộ phận nào chịu trách nhiệm phát sinh và sử dụng chi phí? | Cost center |
| Một chiến dịch hoặc hoạt động riêng tốn bao nhiêu? | Internal order, WBS hoặc đối tượng phù hợp với mô hình công việc |
| Sản xuất một lệnh hoặc một sản phẩm tốn bao nhiêu? | Đối tượng chi phí sản xuất và dữ liệu costing |
| Đơn vị kinh doanh nào tạo doanh thu, chi phí và kết quả? | Profit center |
| Khách hàng mua sản phẩm nào ở thị trường nào có hiệu quả? | Các đặc tính phân tích lợi nhuận như khách hàng, sản phẩm, kênh, vùng |
| Số liệu thuộc bộ sổ và đơn vị kế toán nào? | Company code, ledger, tiền tệ và kỳ tương ứng |

Một câu hỏi có thể cần nhiều chiều cùng lúc. Ví dụ “chi phí điện theo nhà máy và bộ phận” có thể dùng tài khoản chi phí điện, plant khi nguồn có ý nghĩa, cost center và cấp tổng hợp. Không nhất thiết cần một tài khoản hoặc một profit center cho mọi tổ hợp nhà máy–bộ phận–loại chi phí.

## 2. Cost center: xác định trách nhiệm đối với chi phí

### 2.1. Cost center là gì?

Cost center là đối tượng tổ chức quản trị dùng để tập hợp, kiểm soát và phân tích chi phí theo trách nhiệm. Có thể thiết kế theo chức năng, địa điểm, loại hoạt động hoặc phạm vi người quản lý, tùy mục tiêu.

Ví dụ: bộ phận hành chính, đội bảo trì, bộ phận công nghệ thông tin, tổ gia công hoặc một nhóm cung cấp dịch vụ nội bộ có thể được biểu diễn bằng cost center nếu cần theo dõi trách nhiệm chi phí riêng.

Không nên coi cost center là một tài khoản. Tài khoản nói về bản chất ghi nhận; cost center nói về trách nhiệm hoặc nơi tập hợp chi phí. Cùng tài khoản điện có thể được dùng ở nhiều cost center, và một cost center có thể nhận nhiều loại chi phí.

### 2.2. Khi nào cần tách cost center?

Nên xem xét tách khi có khác biệt có ý nghĩa về:

- Người chịu trách nhiệm kiểm soát chi phí.
- Loại hoạt động hoặc dịch vụ cung cấp.
- Cách lập kế hoạch, đo thực tế và phân tích chênh lệch.
- Cơ sở phân bổ hoặc tính giá hoạt động.
- Nhu cầu báo cáo và khả năng thu thập dữ liệu đủ tin cậy.

Không tạo cost center chỉ vì tên một nhóm nhân sự xuất hiện trên sơ đồ. Nếu nhóm không có ngân sách, trách nhiệm hoặc dữ liệu cần theo dõi riêng, mã mới có thể chỉ tăng công việc nhập liệu và bảo trì.

### 2.3. Quan hệ và hiệu lực

Cost center cần được xác định trong controlling area, với thông tin company code, profit center khi áp dụng, người chịu trách nhiệm, loại và các thông tin phục vụ vận hành. Các quan hệ phải phù hợp với thời hạn hiệu lực và ngày giao dịch.

SAP mô tả standard hierarchy của cost center là cấu trúc bao phủ các cost center trong controlling area, đồng thời dữ liệu như company code hoặc profit center có yếu tố phụ thuộc thời gian. Vì vậy, thiết kế không chỉ là một danh sách mã không có ngày hiệu lực. [SAP Learning — Managing Master Data](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/managing-master-data-2).

Nếu bộ phận chuyển sang một đơn vị trách nhiệm khác, cần đánh giá thời điểm và giới hạn thay đổi theo hệ thống. Không sửa dữ liệu chủ rồi mặc định mọi chứng từ cũ được phân loại lại theo ý muốn.

## 3. Profit center: xác định trách nhiệm về kết quả

### 3.1. Profit center là gì?

Profit center biểu diễn một khu vực trách nhiệm để phân tích kết quả, thường gắn với doanh thu, chi phí và các giá trị liên quan. Cách chia có thể dựa trên dòng sản phẩm, đơn vị kinh doanh, địa lý hoặc một mô hình kết hợp được doanh nghiệp quản lý thực tế.

Ví dụ: kinh doanh phụ tùng, kinh doanh thiết bị hoặc một vùng kinh doanh có trách nhiệm về kết quả có thể được biểu diễn bằng profit center nếu mô hình dữ liệu và trách nhiệm phù hợp.

Profit center không tự tạo một pháp nhân hay bộ sổ riêng như company code. Cũng không có quy tắc rằng mỗi plant phải có đúng một profit center hoặc mỗi profit center phải tương ứng một phòng ban.

### 3.2. Profit center khác cost center thế nào?

| Tiêu chí | Cost center | Profit center |
|---|---|---|
| Mục đích chủ đạo | Kiểm soát chi phí và hoạt động theo trách nhiệm | Phân tích kết quả theo khu vực trách nhiệm |
| Ví dụ | Bộ phận bảo trì, hành chính, tổ gia công | Dòng kinh doanh phụ tùng, thiết bị |
| Câu hỏi | Chi phí phát sinh ở đâu, ai quản lý, hiệu suất thế nào? | Đơn vị kinh doanh tạo kết quả ra sao? |
| Cách đi vào giao dịch | Đối tượng nhận chi phí hoặc hoạt động theo quy tắc | Thuộc tính được xác định từ đối tượng/dữ liệu nguồn hoặc quy tắc phù hợp |
| Quan hệ thường gặp | Một cost center có profit center liên quan trong khoảng hiệu lực được thiết kế | Một profit center có thể tổng hợp thông tin của nhiều đối tượng |
| Điều không thay thế | Không mặc nhiên thay production order hoặc chiều khách hàng | Không mặc nhiên thay cost center/order khi giao dịch cần đối tượng chịu phí |

Một khoản chi có thể đồng thời mang cost center và profit center. Đó là hai cách nhìn vào cùng một khoản, không phải hai lần chi phí để cộng lại.

### 3.3. Cấp tổng hợp và tính nhất quán

Trong mô hình profit center tiêu chuẩn, profit center thuộc controlling area và được tổ chức vào standard hierarchy. Có thể có các nhóm hoặc hệ thống phân cấp khác phục vụ tổng hợp phù hợp với công cụ đang dùng. [SAP Learning — Creating Profit Center Master Data](https://learning.sap.com/courses/profit-center-accounting-in-sap-s-4hana/creating-profit-center-master-data).

Cần chốt:

- Người chịu trách nhiệm kết quả của từng profit center.
- Nguyên tắc chia theo sản phẩm, vùng hoặc chức năng.
- Company code được sử dụng theo thiết lập của profit center và hệ thống.
- Ngày hiệu lực và các quan hệ dữ liệu chủ.
- Các cấp tổng hợp dùng cho kế hoạch, thực tế và báo cáo.

Tránh chia tầng trên theo địa lý, tầng dưới theo sản phẩm mà không có quy tắc phân biệt và tổng hợp rõ. Một mã cần có ngữ nghĩa ổn định để người dùng biết giao dịch nào thuộc về nó.

### 3.4. Có profit center chưa đủ để có bảng cân đối theo profit center

Báo cáo kết quả từ các dòng doanh thu và chi phí khác với việc biểu diễn đầy đủ tài sản, công nợ và số dư theo profit center. Nếu cần báo cáo các khoản mục cân đối theo chiều này, phải thiết kế cách gán, phân tách và kiểm tra số dư cho các dòng liên quan.

Document splitting có thể phân tách các dòng như phải thu theo profit center và hỗ trợ cân bằng theo các chiều đã chọn. Cơ chế và phạm vi phải được xác minh ở hệ thống đích; không chỉ tạo profit center rồi mặc định mọi khoản mục cân đối có đủ chi tiết. [SAP Help — Document Splitting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4911c9cc2a934a18e10000000a42189b.html).

## 4. Các chiều phân tích khác và cách dùng cùng nhau

### 4.1. Segment khác profitability segment

Hai cụm từ có chữ “segment” dễ bị dùng lẫn:

- **Segment** trong mô hình kế toán là một chiều báo cáo có định nghĩa và nguồn dẫn xuất theo thiết kế; có thể liên hệ với profit center.
- **Profitability segment** trong phân tích lợi nhuận là tổ hợp giá trị đặc tính, chẳng hạn khách hàng, sản phẩm, plant hoặc kênh phân phối.

Chúng không phải cùng một đối tượng. Không dùng một mã segment kế toán để thay cho mọi phân tích khách hàng–sản phẩm.

### 4.2. Phân tích lợi nhuận theo thị trường

Nếu câu hỏi là “khách hàng nào mua sản phẩm nào ở vùng nào mang lại kết quả tốt”, cần thiết kế các đặc tính thị trường. Trong Margin Analysis, profitability segment là tổ hợp các đặc tính phục vụ phân tích, không phải một cost center mới cho mỗi khách hàng. [SAP Learning — Explaining Profitability Segments and Characteristics](https://learning.sap.com/courses/detailing-margin-analysis/explaining-profitability-segments-and-characteristics_b224a087-b743-48ec-a687-2828ee618082).

Với ECC hoặc mô hình CO-PA khác, nguồn và cách cập nhật giá trị có thể khác. Cần xác định rõ hệ thống đang dùng costing-based CO-PA, account-based/margin analysis hay kết hợp nào, thay vì sao chép quy tắc cập nhật từ một mô hình sang mô hình khác.

### 4.3. Những chiều thường phối hợp

| Chiều | Trả lời câu hỏi | Điều phải xác định |
|---|---|---|
| Tài khoản | Bản chất doanh thu/chi phí hoặc tài sản/nợ là gì? | Ngữ nghĩa và cách chọn tài khoản |
| Company code | Giá trị thuộc đơn vị kế toán nào? | Ranh giới kế toán và quan hệ tổ chức |
| Cost center | Ai chịu trách nhiệm chi phí? | Người quản lý, nguồn gán và hiệu lực |
| Profit center | Khu vực trách nhiệm tạo kết quả nào? | Nguyên tắc phân chia và dẫn xuất |
| Plant | Nghiệp vụ vận hành ở đơn vị nào? | Nguồn trên vật tư/chứng từ và mục đích phân tích |
| Internal order/WBS | Chi phí cho hoạt động hoặc công việc riêng nào? | Vòng đời, đối tượng nhận và xử lý kết quả |
| Khách hàng/sản phẩm/kênh/vùng | Kết quả theo thị trường nào? | Nguồn đặc tính và cách xử lý dữ liệu thiếu |
| Functional area | Chi phí theo chức năng nào trong mô hình trình bày liên quan? | Quy tắc phân loại được hỗ trợ |
| Kỳ, ledger, tiền tệ | Đang xem số liệu theo thời điểm và góc kế toán nào? | Bộ lọc và biểu diễn giá trị |

Không phải chiều nào cũng có ý nghĩa hoặc dữ liệu đầy đủ trên mọi loại dòng. Chi phí hành chính chung chưa được phân bổ có thể chưa có khách hàng hoặc sản phẩm cụ thể. Muốn phân tích tiếp cần quy tắc phân bổ có cơ sở; không tự điền một khách hàng bất kỳ để báo cáo hết ô trống.

## 5. Thiết kế dữ liệu chủ và cấp tổng hợp

### 5.1. Một ma trận tối thiểu

| Trường thiết kế | Câu hỏi cần chốt |
|---|---|
| Mã và tên | Mã có ổn định, tên có phản ánh trách nhiệm thực tế không? |
| Loại đối tượng | Cần cost center, profit center, order hay một đặc tính báo cáo? |
| Controlling area/company code | Phạm vi tổ chức có hợp lệ và phù hợp giao dịch không? |
| Người phụ trách | Ai giải thích số liệu và xử lý chênh lệch? |
| Hiệu lực | Có hiệu lực từ ngày nào đến ngày nào; nguồn dữ liệu dùng ngày nào? |
| Cấp tổng hợp | Thuộc nhánh nào, phục vụ báo cáo nào? |
| Quan hệ dẫn xuất | Dữ liệu nào quyết định mã trên giao dịch? |
| Quy tắc thiếu/sai dữ liệu | Chặn, báo lỗi, xử lý tạm hay chuyển người phụ trách thế nào? |
| Nguồn và trách nhiệm duy trì | Ai tạo, xác nhận và cập nhật dữ liệu? |

Không mã hóa quá nhiều thông tin có thể thay đổi vào mã. Ví dụ, mã chứa tên trưởng bộ phận sẽ nhanh lỗi thời khi nhân sự đổi; mô tả và thuộc tính quản lý có thể phù hợp hơn.

### 5.2. Standard hierarchy và nhóm phục vụ báo cáo

Cần phân biệt hệ thống phân cấp chuẩn với các nhóm hoặc hierarchy dùng cho mục đích khác. Một nhóm để chọn đối tượng phân bổ không nhất thiết là cây trách nhiệm chính.

Khi báo cáo tổng hợp, kiểm tra:

- Các đối tượng cần có đã được bao phủ chưa.
- Có đối tượng nằm ngoài nhánh người dùng chọn không.
- Các nhóm thay thế có phần giao nhau khiến cộng thủ công bị trùng không.
- Báo cáo dùng phiên bản hierarchy và ngày hiệu lực nào.

Cấu trúc nhóm không tự thay đổi dữ liệu gốc trên chứng từ. Di chuyển cost center sang nhánh báo cáo khác có thể thay đổi cách tổng hợp hiển thị; phải giải thích khác biệt giữa thay đổi phân loại báo cáo và thay đổi hạch toán gốc.

### 5.3. Hiệu lực và tái tổ chức

Profit center và cost center có dữ liệu liên quan thời gian. Một giao dịch trước và sau ngày chuyển trách nhiệm có thể cần được phân loại khác nhau. Cần thiết kế cả dữ liệu mới, chứng từ đang mở và báo cáo lịch sử.

Không mặc định rút ngắn hiệu lực hoặc thay profit center của cost center là thao tác luôn được phép khi đã có phát sinh. Hãy xác minh giới hạn dữ liệu chủ và công cụ tái tổ chức của release, lập kế hoạch xử lý phụ thuộc và kiểm tra theo ngày trước/sau thay đổi.

## 6. Dẫn xuất các chiều quản trị qua quy trình

### 6.1. Không có một nguồn duy nhất cho mọi giao dịch

Profit center có thể được xác định từ các đối tượng nguồn như cost center, vật tư, order, dự án hoặc dữ liệu giao dịch theo quy tắc. SAP nhấn mạnh quan hệ của các đối tượng phát sinh với profit center; với vật tư, quan hệ được duy trì ở mức plant trong mô hình được mô tả. [SAP Learning — Assigning Profit Centers to Account Assignment Objects](https://learning.sap.com/courses/profit-center-accounting-in-sap-s-4hana/assigning-profit-centers-to-account-assignment-objects).

Vì vậy, chỉ sửa profit center trong cost center chưa đủ sửa mọi dòng mua, bán hoặc sản xuất. Cần xác định điểm nguồn nào thực sự quyết định giá trị ở từng bước.

### 6.2. Bản đồ kiểm tra theo nghiệp vụ

| Nghiệp vụ | Nguồn hoặc đối tượng cần xem | Kết quả phải kiểm chứng |
|---|---|---|
| Hóa đơn chi phí trực tiếp cho bộ phận | Đối tượng chịu phí, tài khoản, cost center và quan hệ hiệu lực | Chi phí đúng bộ phận, profit center và thời điểm |
| Mua và nhận tồn kho | Vật tư/plant, dữ liệu định giá, giao dịch và quy tắc nguồn liên quan | Lượng, giá trị tồn và profit center theo mô hình; không đòi chi phí cost center nếu mới là tồn kho |
| Xuất vật tư cho cost center | Chứng từ xuất, vật tư, đối tượng nhận | Giảm tồn đúng và chi phí về cost center/profit center đúng |
| Xuất dùng và hoạt động cho lệnh sản xuất | Lệnh, thành phần, cost center cung cấp hoạt động, nguồn lực | Lệnh nhận đúng chi phí; các chiều liên quan đúng thiết kế |
| Nhận thành phẩm | Lệnh, vật tư thành phẩm/plant, định giá | Tồn và giá trị đầu ra được phân loại phù hợp |
| Bán hàng và lập hóa đơn | Đơn, vật tư/plant, đối tác, nguồn đặc tính thị trường | Doanh thu, giá vốn, phải thu và chiều phân tích nhất quán với phạm vi |
| Phân bổ nội bộ | Bên gửi, bên nhận, cơ sở và quy tắc dẫn xuất | Đúng giá trị, đúng đối tượng và không cộng trùng |

Đây là bản đồ điểm kiểm tra, không phải thứ tự dẫn xuất bắt buộc cho mọi hệ thống. Nếu thiết kế có substitution, default hoặc mở rộng, phải mô tả điều kiện và ưu tiên của chúng theo từng trường hợp.

### 6.3. Cẩn thận với giá trị mặc định

Một profit center mặc định có thể giúp thu thập giá trị chưa phân loại trong một cơ chế được thiết kế. Nhưng dùng mặc định để mọi giao dịch lưu được có thể che dữ liệu nguồn thiếu hoặc sai.

Cần chốt khi nào được dùng mặc định, ai theo dõi số dư, cách chuyển về trách nhiệm đúng và điều kiện đóng kỳ. Báo cáo không còn ô trống chưa chứng minh phân loại đã đúng.

### 6.4. Thay dữ liệu chủ không tự sửa toàn bộ lịch sử

Một số giá trị đã được sao chép hoặc xác định trong chứng từ nguồn. Khi dữ liệu chủ thay đổi, chứng từ mới, chứng từ đang mở và bút toán đã ghi có thể có cách xử lý khác nhau.

Phải kiểm tra trạng thái và cơ chế cập nhật. Không tự sửa số liệu báo cáo ở cuối chuỗi để giấu nguồn dẫn xuất sai, và không giả định mở lại chứng từ sẽ tự lấy toàn bộ giá trị mới.

## 7. Ví dụ thiết kế hai dòng kinh doanh và chi phí hỗ trợ

### 7.1. Dữ kiện và cấu trúc

Doanh nghiệp giả lập có một company code VN01 trong controlling area VNCO, quản lý hai dòng kinh doanh A và B cùng bộ phận hỗ trợ. Cần nhìn kết quả từng dòng và chi phí từng bộ phận.

| Đối tượng | Vai trò trong ví dụ |
|---|---|
| PC-A | Profit center dòng kinh doanh A |
| PC-B | Profit center dòng kinh doanh B |
| PC-SUP | Profit center dùng cho trách nhiệm hỗ trợ trong mô hình này |
| CC-A | Cost center của bộ phận nhận chi phí thuộc A, gắn PC-A theo hiệu lực |
| CC-B | Cost center của bộ phận nhận chi phí thuộc B, gắn PC-B theo hiệu lực |
| CC-SUP | Cost center hỗ trợ, gắn PC-SUP theo hiệu lực |

Việc có PC-SUP là lựa chọn minh họa để quản lý giá trị hỗ trợ chưa phân bổ, không phải yêu cầu mọi doanh nghiệp phải tạo một profit center cho bộ phận hỗ trợ. Phương án thực tế phụ thuộc cách doanh nghiệp muốn giữ và phân bổ kết quả.

Các đối tượng có hiệu lực trong cùng kỳ được xét. Đơn vị tiền tệ báo cáo là VND; số liệu dưới đây trình bày theo **triệu VND**. Không có thuế, tỷ giá, chiết khấu, biến động tồn hoặc điều chỉnh khác trong tập phân tích.

### 7.2. Số liệu trước phân bổ

| Khoản mục | PC-A | PC-B | PC-SUP | Tổng |
|---|---:|---:|---:|---:|
| Doanh thu | 200 | 150 | 0 | 350 |
| Giá vốn | 120 | 100 | 0 | 220 |
| Chi phí hỗ trợ chưa phân bổ | 0 | 0 | 30 | 30 |
| Kết quả quản trị đơn giản | 80 | 50 | -30 | 100 |

Doanh thu và giá vốn được phân loại từ các giao dịch liên quan; không giả định tất cả dòng doanh thu và giá vốn đều gắn CC-A hoặc CC-B. Chi phí hỗ trợ 30 triệu được tập hợp ở CC-SUP và PC-SUP trong ca này.

Doanh nghiệp chốt cơ sở phân bổ chi phí hỗ trợ: **60% cho A, 40% cho B**, dựa trên dữ kiện quản trị đã được xác nhận. Bài không suy ra tỷ lệ này từ doanh thu và không khẳng định đó là tỷ lệ tối ưu cho mọi doanh nghiệp.

### 7.3. Phân bổ và kết quả mong đợi

Giá trị nhận:

```text
A nhận: 30 × 60% = 18 triệu VND
B nhận: 30 × 40% = 12 triệu VND
Tổng nhận: 18 + 12 = 30 triệu VND
```

Giả định cơ chế phân bổ được lựa chọn ghi Có CC-SUP 30 triệu, ghi Nợ CC-A 18 triệu và CC-B 12 triệu, đồng thời phản ánh đúng các profit center nhận theo thiết kế đã xác nhận.

| Khoản mục sau phân bổ | PC-A | PC-B | PC-SUP | Tổng |
|---|---:|---:|---:|---:|
| Doanh thu | 200 | 150 | 0 | 350 |
| Giá vốn | 120 | 100 | 0 | 220 |
| Chi phí hỗ trợ còn lại hoặc đã nhận | 18 | 12 | 0 | 30 |
| Kết quả quản trị đơn giản | 62 | 38 | 0 | 100 |

Tổng kết quả vẫn là **100 triệu VND**: 350 − 220 − 30. Phân bổ làm thay đổi nơi chịu trách nhiệm cho 30 triệu, không tạo thêm 30 triệu chi phí bên ngoài.

Nếu cộng 30 triệu chi phí gốc ở CC-SUP với 18 và 12 triệu nhận mà không tính dòng ghi Có, báo cáo thủ công sẽ cộng trùng. Cũng không cộng báo cáo theo cost center và báo cáo theo profit center như hai tập chi phí độc lập.

### 7.4. Bằng chứng cần có

- Chi phí gốc 30 triệu thuộc đúng CC-SUP, PC-SUP, company code và kỳ.
- Cơ sở phân bổ có phiên bản, tỷ lệ và thời điểm đúng.
- Chứng từ phân bổ có bên gửi và các bên nhận đúng.
- Tổng ghi Có gửi bằng tổng ghi Nợ nhận trong cùng phạm vi tiền tệ của ca.
- Báo cáo cost center và profit center phản ánh cùng giao dịch theo đúng góc nhìn.
- Doanh thu và giá vốn không thay đổi ngoài điều đã thiết kế.

Nếu PC-SUP còn 30 triệu đồng thời PC-A và PC-B nhận thêm 30 triệu, cần xem báo cáo có bỏ sót dòng ghi Có, lọc sai tài khoản hoặc phân bổ chưa cập nhật đúng chiều. Không kết luận phương pháp phân bổ sai chỉ từ một bảng tổng thiếu ngữ cảnh.

## 8. Khi cần phân tích theo khách hàng hoặc sản phẩm

Sau ví dụ trên, quản lý hỏi: “38 triệu kết quả của B đến từ khách hàng nào?” Profit center B chưa tự trả lời được câu hỏi này.

Cần xác định:

1. Doanh thu và giá vốn đã mang các đặc tính khách hàng, sản phẩm hoặc thị trường nào.
2. Chi phí hỗ trợ 12 triệu được phân bổ cho B có cần phân tích tiếp theo khách hàng không.
3. Nếu cần, cơ sở phân bổ tiếp là gì và ai xác nhận.
4. Phần chi phí chưa thể gắn trực tiếp sẽ được giữ ở cấp chung hay phân bổ theo quy tắc nào.
5. Báo cáo gọi “kết quả theo khách hàng” bao gồm những khoản mục nào.

Có thể trình bày lãi gộp theo khách hàng và giữ chi phí hỗ trợ ở cấp dòng kinh doanh nếu đó là mức dữ liệu đáng tin được chốt. Không gắn nhãn “lợi nhuận đầy đủ theo khách hàng” cho chỉ tiêu mới có doanh thu trừ giá vốn mà chưa bao phủ các chi phí theo định nghĩa yêu cầu.

## 9. Trình tự thực hiện thiết kế

### Bước 1 — Thu câu hỏi và người chịu trách nhiệm

Với mỗi báo cáo hoặc quyết định, ghi ai sử dụng, cần cấp chi tiết nào, tần suất và hành động sau khi nhìn số liệu. Tách nhu cầu kiểm soát chi phí, đánh giá kết quả và phân tích thị trường.

### Bước 2 — Chọn đối tượng và chiều phù hợp

Dùng cost center cho trách nhiệm chi phí, profit center cho phạm vi kết quả, đối tượng chi phí riêng khi cần quản lý một công việc hoặc lệnh, và đặc tính thị trường cho khách hàng/sản phẩm/kênh. Đánh giá dữ liệu chuẩn trước khi thêm chiều tùy chỉnh.

### Bước 3 — Chốt cấu trúc và dữ liệu chủ

Lập ma trận mã, controlling area, company code, hiệu lực, người phụ trách, hierarchy và quan hệ giữa các đối tượng. Tạo hoặc duy trì bằng công cụ được hỗ trợ của edition đích.

Nếu dữ liệu cost center cần profit center liên quan, phải chuẩn bị profit center phù hợp trước. Mỗi thay đổi đều cần được đọc lại cùng ngày hiệu lực và trạng thái có thể sử dụng.

### Bước 4 — Mô tả quy tắc dẫn xuất theo sự kiện

Với từng loại giao dịch, ghi trường nguồn, thời điểm xác định, điều kiện ngoại lệ và cách xử lý khi thiếu dữ liệu. Nếu có nhiều nguồn, xác minh ưu tiên thực tế.

Không ghi một câu “profit center tự lấy từ master” cho mọi quy trình. Phải biết đó là dữ liệu chủ nào và trên đối tượng nào.

### Bước 5 — Thiết kế phân bổ nếu cần

Chốt bên gửi/nhận, loại giá trị, tài khoản hoặc phương pháp, cơ sở tỷ lệ/đại lượng, thời điểm và cách xử lý chạy lại. Kiểm tra tổng trước/sau và cách báo cáo dòng nội bộ để không cộng trùng.

### Bước 6 — Kiểm thử và đối chiếu xuyên phân hệ

Dùng giao dịch đại diện từ FI, mua hàng, bán hàng và sản xuất theo phạm vi. Đối chiếu từ chứng từ nguồn tới dòng kế toán/quản trị và báo cáo. Kiểm tra cả chiều phân tích và giá trị, không chỉ một trong hai.

### Bước 7 — Bàn giao trách nhiệm quản lý

Chốt ai duy trì dữ liệu, ai xem giá trị chưa phân loại, ai giải thích chênh lệch và ai quyết định tái tổ chức. Có cách xử lý dữ liệu theo thời gian, chứng từ đang mở và báo cáo lịch sử.

## 10. Các phép kiểm quan trọng

| Tình huống | Điều cần chứng minh |
|---|---|
| Hóa đơn chi phí cho CC-A | Đúng tài khoản, cost center, PC-A, company code, kỳ và tiền tệ |
| Giao dịch ngày trước/sau thay đổi hiệu lực | Quy tắc và dữ liệu có hiệu lực được dùng đúng; lịch sử được xử lý theo thiết kế |
| Mua tồn kho có định giá | Đúng giá trị tồn và chiều liên quan; không ghi nhầm toàn bộ mua tồn thành chi phí bộ phận |
| Xuất dùng cho lệnh hoặc cost center | Đối tượng nhận và profit center đúng theo nguồn thực tế |
| Bán hai sản phẩm thuộc hai khu vực trách nhiệm | Doanh thu và giá vốn được phân loại nhất quán với thiết kế; xem cả quan hệ chứng từ |
| Một hóa đơn có nhiều profit center nếu trong phạm vi | Dòng kế toán và biểu diễn công nợ/chiều được xử lý đúng theo mô hình splitting liên quan |
| Thiếu hoặc không hợp lệ cost center/profit center | Phản ứng hệ thống đúng thiết kế; không âm thầm đẩy mọi giá trị về mặc định ngoài chủ đích |
| Phân bổ và chạy lại/đảo | Bên gửi/nhận, giá trị và tổng hợp đúng; không tạo tác động trùng |
| Báo cáo hierarchy | Đúng tập đối tượng, ngày/phiên bản hierarchy và phạm vi tổng hợp |
| Báo cáo nhiều tiền tệ/ledger | So sánh cùng biểu diễn; không cộng trùng các góc nhìn của cùng giao dịch |

Bằng chứng nên có định danh chứng từ, dòng liên quan, dữ liệu nguồn, giá trị thực tế và bộ lọc báo cáo. Một ảnh bảng tổng không có nguồn không đủ để chứng minh quy tắc dẫn xuất.

## 11. Khoanh vùng sai lệch quản trị

| Hiện tượng | Những điểm nên kiểm tra |
|---|---|
| Tổng chi phí đúng nhưng bộ phận sai | Đối tượng chịu phí trên chứng từ, dữ liệu cost center và nguồn mặc định |
| Cost center đúng nhưng profit center sai | Quan hệ hiệu lực, nguồn dẫn xuất thực sự, dữ liệu đã sao chép vào chứng từ trước |
| Tồn kho về profit center khác doanh thu/giá vốn như kỳ vọng | Vật tư/plant, đơn/lệnh liên quan, quy tắc chuyển và mô hình nghiệp vụ |
| Báo cáo theo profit center không đủ công nợ | Góc nhìn báo cáo, cơ chế gán/splitting và phạm vi đã triển khai |
| Khách hàng/sản phẩm trống trên chi phí chung | Bản chất nguồn chi phí và phạm vi phân bổ; không mặc định đó là lỗi |
| Báo cáo tổng tăng sau phân bổ | Dòng ghi Có bị bỏ lọc, tổng hợp trùng hoặc chạy lặp chưa được xử lý |
| Đổi hierarchy làm số kỳ cũ khác trước | Ngày/phiên bản cấu trúc dùng để tổng hợp và quy tắc xem lịch sử |
| Có nhiều giá trị về profit center mặc định | Nguồn thiếu, quy tắc fallback và quy trình theo dõi giá trị chưa phân loại |

Trước khi điều chỉnh, hãy xác định điểm đầu tiên giá trị hoặc thuộc tính sai. Sửa một tên trên báo cáo có thể làm người xem dễ hiểu hơn nhưng không sửa được đối tượng đã ghi sai trong giao dịch.

## 12. Bài tập tự đối chiếu

### Đề bài

Một quản lý đưa ra ba yêu cầu:

1. Theo dõi chi phí điện và bảo trì của từng bộ phận nhà máy.
2. So sánh kết quả dòng sản phẩm X với Y.
3. Xem biên lợi nhuận theo khách hàng và kênh bán.

Nhóm thiết kế đề xuất tạo một cost center cho từng tổ hợp khách hàng–sản phẩm–kênh, đồng thời tạo một company code cho mỗi nhà máy để “dễ tách báo cáo”. Hãy đánh giá đề xuất và chọn hướng thiết kế phù hợp hơn.

Sau đó tính phân bổ độc lập: một cost center hỗ trợ có 24 triệu VND chi phí, phân bổ 25% cho X và 75% cho Y. Không có chênh lệch làm tròn hoặc giá trị khác. Hãy nêu số gửi/nhận và lỗi cộng trùng cần tránh.

### Tự đối chiếu

Yêu cầu 1 có thể dùng tài khoản cho loại chi phí cùng cost center và cấp tổng hợp phù hợp với trách nhiệm bộ phận. Yêu cầu 2 cần đánh giá profit center theo dòng kinh doanh/sản phẩm hoặc mô hình phân tích kết quả thích hợp, cùng nguồn dẫn xuất từ vật tư và giao dịch. Yêu cầu 3 cần các đặc tính phân tích lợi nhuận và quy tắc bao phủ doanh thu/chi phí theo định nghĩa chỉ tiêu.

Không cần tạo cost center cho mọi tổ hợp thị trường chỉ để có khả năng lọc báo cáo. Company code là ranh giới kế toán, không phải công cụ tách địa điểm cho mọi nhu cầu quản trị. Nếu chưa có nhu cầu bộ sổ riêng, cần đánh giá plant và các chiều quản trị trước khi tăng company code.

Giá trị phân bổ là **6 triệu VND cho X**, **18 triệu VND cho Y**. Bên gửi được ghi Có **24 triệu VND** theo phương pháp đã thiết kế; tổng nhận bằng tổng gửi. Chi phí bên ngoài của ca vẫn là 24 triệu, không phải 24 + 6 + 18 = 48 triệu. Khi đối chiếu báo cáo, phải xét cả dòng ghi Có và không cộng các góc nhìn của cùng một giá trị.

Thiết kế cost center, profit center và chiều phân tích có chất lượng khi mỗi chiều trả lời một câu hỏi quản trị rõ, có nguồn dữ liệu và người chịu trách nhiệm. Kết quả phải truy được qua dữ liệu chủ, chứng từ và các dòng giá trị, để báo cáo đúng cả tổng tiền lẫn nơi chịu trách nhiệm.