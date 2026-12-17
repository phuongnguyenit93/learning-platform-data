# Lập hồ sơ chỉ tiêu với nguồn, công thức và người xác nhận

> Hồ sơ chỉ tiêu phải giúp một người khác tính lại cùng kết quả từ cùng chứng từ, cùng thời điểm và cùng phạm vi quyền. Trước khi dựng measure hoặc story trong SAP, hãy chốt nghĩa nghiệp vụ, đường dẫn đến nguồn và bằng chứng người có trách nhiệm đã xác nhận; tên cột và con số tổng chưa đủ để thay cho ba việc này.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết một định nghĩa chỉ tiêu có mục đích sử dụng, phạm vi và điều kiện loại trừ rõ ràng.
- Nối định nghĩa đó với nguồn chứng từ, trường dữ liệu và đối tượng phân tích cần kiểm chứng.
- Mô tả công thức có dấu, cấp chi tiết, tiền tệ, thời gian và quy tắc tổng hợp.
- Phân công người xác nhận nghiệp vụ, người xác nhận nguồn và người chịu trách nhiệm triển khai.
- Tạo bộ dữ liệu kỳ vọng để nghiệm thu một phiên bản chỉ tiêu và xử lý các trường hợp chưa đủ bằng chứng.

Sản phẩm của bài là **hồ sơ chỉ tiêu có thể kiểm tra được**, không phải danh sách các KPI mang tên hấp dẫn. Bạn chưa cần một tenant SAP để giải ví dụ, nhưng khi triển khai thật phải thay mọi tên logic của ví dụ bằng đối tượng đã xác minh trong landscape được giao.

## 1. Một tên chỉ tiêu có thể che nhiều cách tính

Một yêu cầu như “đưa doanh thu lên SAC” còn bỏ ngỏ nhiều quyết định:

| Câu hỏi | Hai lựa chọn có thể cho kết quả khác nhau |
|---|---|
| Doanh thu là gì? | Giá trị hóa đơn bán hàng hay doanh thu ghi nhận theo kế toán |
| Theo ngày nào? | Ngày hóa đơn, ngày hạch toán hay kỳ tài chính |
| Có thuế không? | Giá trị thuần hay tổng thanh toán gồm thuế |
| Điều chỉnh thế nào? | Có chứng từ giảm giá, trả hàng, đảo hoặc điều chỉnh khác kỳ hay không |
| Tiền tệ nào? | Tiền tệ chứng từ, đồng tiền công ty hay đồng tiền báo cáo |
| Tại thời điểm nào? | Dữ liệu nguồn hiện tại hay bản chốt đã công bố |
| Ai được xem? | Một company code, nhóm công ty hay toàn bộ phạm vi hợp nhất |

Hai báo cáo có thể cùng đúng đối với hai định nghĩa khác nhau. Vấn đề là người dùng tưởng chúng đang đo cùng một thứ. Vì vậy, hồ sơ phải có **mã chỉ tiêu ổn định và phiên bản định nghĩa**, không chỉ có nhãn hiển thị “Revenue”.

Phân biệt ba lớp:

1. **Khái niệm nghiệp vụ:** điều doanh nghiệp muốn đo, chẳng hạn giá trị bán hàng được lập hóa đơn trong một kỳ.
2. **Chỉ tiêu đã đặc tả:** tập dữ liệu, công thức, thời gian, đơn vị và quyền áp dụng cho khái niệm đó.
3. **Đối tượng kỹ thuật:** CDS view, mô hình BW/4HANA, analytic model trong Datasphere hoặc measure trong SAC thực hiện đặc tả.

Một đối tượng kỹ thuật có thể cung cấp nhiều chỉ tiêu; một chỉ tiêu có thể có nhiều cách triển khai đã được kiểm chứng. Đừng lấy tên của một view làm định nghĩa nghiệp vụ hoặc mặc định trường có chữ `Net` đã đáp ứng toàn bộ yêu cầu.

## 2. Khung hồ sơ chỉ tiêu dùng để bàn giao

### 2.1. Thông tin nghiệp vụ và trách nhiệm

| Nhóm trường | Nội dung cần điền | Dấu hiệu chưa đủ |
|---|---|---|
| Định danh | Mã, tên ngắn, phiên bản, trạng thái, ngày áp dụng | Chỉ có tên trên biểu đồ |
| Mục đích | Ai dùng, để quyết định gì, theo tần suất nào | “Phục vụ quản trị” không có hành động cụ thể |
| Định nghĩa | Điều gì được đo và điều gì không được đo | Chỉ lặp lại tên chỉ tiêu |
| Phạm vi | Tổ chức, quy trình, sản phẩm, khách hàng hoặc đối tượng liên quan | “Toàn bộ SAP” |
| Người sở hữu nghiệp vụ | Vai trò quyết định nghĩa chỉ tiêu và chấp nhận kết quả | Chỉ ghi “IT” |
| Người xác nhận nguồn | Vai trò xác nhận trường, dấu, trạng thái và lịch sử của nguồn | Không ai nhận trách nhiệm dữ liệu đầu vào |
| Người triển khai | Vai trò chịu trách nhiệm biến đặc tả thành mô hình và kiểm thử | Nhầm người xây báo cáo với người duyệt nghiệp vụ |
| Bằng chứng chấp nhận | Phiên bản, dữ liệu thử, kết quả kỳ vọng, kết quả thực tế, quyết định | Một tin nhắn “OK” không nêu đang duyệt phần nào |

Một người có thể kiêm nhiều vai trò trong dự án nhỏ, nhưng hồ sơ vẫn phải ghi rõ người đó xác nhận **điều gì**. Người dùng nghiệp vụ có thể duyệt định nghĩa và số kỳ vọng; họ không mặc nhiên chứng nhận view hỗ trợ delta hoặc cấu hình quyền đã đúng.

### 2.2. Thông tin tính toán và kiểm chứng

| Nhóm trường | Nội dung tối thiểu |
|---|---|
| Nguồn gốc | Hệ thống, client hoặc tenant liên quan, quy trình/chứng từ, đối tượng nguồn, phiên bản hoặc ngày kiểm tra |
| Ánh xạ | Trường nghiệp vụ → trường nguồn → biến đổi → measure đầu ra |
| Cấp chi tiết | Một dòng đại diện cho gì; khóa nhận diện và điều kiện không trùng |
| Công thức | Thành phần, dấu, thứ tự tính, điều kiện và mức tổng hợp |
| Bao gồm/loại trừ | Trạng thái, loại chứng từ, ngày, phạm vi tổ chức và dữ liệu thử |
| Tiền tệ/đơn vị | Trường giá trị, mã tiền hoặc đơn vị đi kèm, quy đổi và làm tròn |
| Thời gian | Ngày nghiệp vụ, kỳ, mốc chốt, độ mới và xử lý dữ liệu đến muộn |
| Quyền | Kỳ vọng theo nhóm người dùng, cả tổng và chi tiết |
| Đối chiếu | Nguồn kiểm soát, cùng bộ lọc, cùng thời điểm, ngưỡng sai lệch và cách điều tra |
| Ngoại lệ | Thiếu khóa, thiếu tỷ giá, trạng thái chưa rõ, nguồn chưa đủ hoặc điều chỉnh sau chốt |
| Quản lý thay đổi | Ai duyệt, có tính lại lịch sử không, phiên bản nào còn hiệu lực |

Không bắt buộc gom tất cả vào một bảng rất rộng. Có thể tách một trang định nghĩa, một bảng mapping và một bộ ca kiểm thử, miễn là chúng cùng tham chiếu mã và phiên bản của chỉ tiêu.

## 3. Xác định nguồn chuẩn và đường đi đến kết quả

### 3.1. Nguồn đúng cho câu hỏi đang hỏi

“Nguồn chuẩn” phải gắn với nghĩa chỉ tiêu. Đối với giá trị theo hóa đơn, nguồn kiểm soát có thể là nghiệp vụ lập hóa đơn; đối với doanh thu kế toán, nguồn kiểm soát phải bám quy tắc ghi nhận và sổ được chỉ định. Không dùng báo cáo thứ hai có cùng lỗi biến đổi làm bằng chứng độc lập cho báo cáo thứ nhất.

Hồ sơ cần trả lời:

- Chứng từ gốc thuộc quy trình nào, do ai tạo và trạng thái nào được xem là đủ điều kiện?
- Ngày dùng để lọc kỳ là ngày gì? Có trường hợp ngày hóa đơn khác ngày hạch toán không?
- Giá trị nguồn đã mang dấu hay phải chuẩn hóa dấu? Có thể nhận cả bản gốc và chứng từ đảo không?
- Nguồn có lịch sử thay đổi hoặc chỉ phản ánh trạng thái hiện tại?
- Mốc đối chiếu có cùng phạm vi dữ liệu với mốc nạp vào kho không?

Một báo cáo trên nguồn có thể dùng làm mốc kiểm soát nếu đã ghi đủ bộ lọc và cách tính. Một ảnh màn hình không thể hiện ngày, công ty, tiền tệ và trạng thái sẽ làm việc đối chiếu khó tái hiện.

### 3.2. Bảng mapping phải đủ để người khác truy lại

Ví dụ dưới đây là **tên logic để thiết kế**, không phải tên CDS hoặc trường chuẩn cam kết tồn tại trong mọi hệ thống SAP:

| Vai trò dữ liệu | Tên logic ví dụ | Nội dung cần xác minh tại nguồn |
|---|---|---|
| Khóa nguồn | `SourceSystem`, `DocumentId`, `ItemId` | Phạm vi duy nhất; có cần client, công ty, năm hoặc loại đối tượng không |
| Phạm vi tổ chức | `CompanyCode` | Ý nghĩa và mapping tổ chức có đúng với chỉ tiêu không |
| Mốc nghiệp vụ | `BillingDate` | Có phải ngày đã chọn cho kỳ báo cáo không |
| Giá trị | `SignedNetAmount` | Thuần hay gồm thuế; giá trị đã mang dấu hay chưa |
| Tiền tệ | `CurrencyCode` | Mã tiền đi kèm đúng trường giá trị |
| Điều kiện chọn | `FinalizationStatus` | Mapping trạng thái đủ điều kiện và xử lý trạng thái không biết |
| Quan hệ điều chỉnh | `ReferenceDocument` | Có thể nối chứng từ đảo/giảm giá về nghiệp vụ ban đầu theo khóa nào |

Khi triển khai, bổ sung tên đối tượng thực, trường thực, ngữ nghĩa, kiểu dữ liệu, phiên bản và bằng chứng kiểm tra. Cần xác minh riêng quyền dùng và cách truy cập nguồn; có một CDS phục vụ phân tích không tự chứng minh nguồn đó được hỗ trợ cho mọi cơ chế trích xuất.

Đường đi của một giá trị có thể được ghi như sau:

```text
Chứng từ đủ điều kiện
→ dữ liệu dòng có khóa và dấu đã xác nhận
→ biến đổi được ghi phiên bản
→ measure theo định nghĩa chỉ tiêu
→ kết quả theo bộ lọc và quyền của người dùng
```

Nếu công thức được triển khai ở nhiều lớp, ghi rõ lớp nào là chủ quản. Chẳng hạn, kho tính giá trị thuần còn story chỉ định dạng; tránh một story lại loại chứng từ đảo thêm lần nữa.

### 3.3. Gắn định nghĩa với danh mục dữ liệu

SAP mô tả business glossary là nơi dùng chung để giải thích thuật ngữ và quan hệ với tài sản dữ liệu. Có thể dùng glossary/catalog để gắn định nghĩa và tài sản kỹ thuật, nhưng hồ sơ vẫn cần quyết định nghiệp vụ và bằng chứng kiểm thử riêng. Việc một thuật ngữ được công bố để tìm kiếm không chứng minh số liệu đã được nghiệm thu. Xem [SAP Datasphere: Using the Business Glossary](https://help.sap.com/docs/SAP_DATASPHERE/aca3ccb4b2f84eb8b6154e8fd2812c0e/224f6bf5e5054c0697cbf26ff770358d.html).

## 4. Viết công thức không bỏ sót ngữ nghĩa

### 4.1. Ghi tập đầu vào trước phép tính

Thay vì chỉ ghi `SUM(Amount)`, hãy mô tả tập dòng được chọn:

```text
S = các dòng đủ điều kiện của phạm vi tổ chức đã chốt,
    có ngày nghiệp vụ thuộc kỳ được yêu cầu,
    xuất hiện trong bản dữ liệu tại mốc chốt đã ghi,
    sau chuẩn hóa dấu và nhận diện bản ghi trùng theo khóa nguồn.

Giá trị thuần = tổng SignedNetAmount của S,
               tính riêng theo CurrencyCode trước khi quy đổi.
```

Cụm “sau nhận diện bản ghi trùng” không cho phép loại các dòng tình cờ có cùng số tiền. Hai hóa đơn hợp lệ cùng 60 triệu vẫn là hai giao dịch. Chỉ loại trùng khi có bằng chứng chúng là cùng một bản ghi nguồn hoặc cùng sự kiện bị phát lại theo contract đã thống nhất.

### 4.2. Nêu rõ các quy tắc dễ làm đổi kết quả

- **Dấu:** xác minh loại chứng từ và dấu thực tế. Nếu nguồn đã có số âm, không nhân âm lần nữa chỉ vì loại chứng từ là giảm giá.
- **Chứng từ đảo:** ghi rõ cách đưa cả nghiệp vụ gốc và phần đảo vào phép tính, hoặc quy tắc loại cặp đã được duyệt. Không giữ dòng dương và loại riêng dòng âm.
- **Null và thiếu dữ liệu:** trường tiền rỗng không tự có nghĩa là số 0. Ghi chính sách tạm giữ, cảnh báo hoặc loại có dấu vết; không lặng lẽ báo tổng thấp hơn.
- **Tiền tệ:** tách các mã tiền trước khi quy đổi. Hồ sơ quy đổi phải có đồng tiền đích, loại tỷ giá, ngày tỷ giá và cách xử lý tỷ giá thiếu.
- **Làm tròn:** quy định làm tròn từng dòng hay sau tổng. Hai lựa chọn có thể tạo chênh lệch ở số có phần lẻ; ngưỡng sai lệch phải có cơ sở.
- **Tổng hợp:** doanh số phát sinh, số dư cuối ngày và tỷ lệ có quy tắc khác nhau. Không dùng mặc định cộng cho mọi chỉ tiêu.

Trong SAP Datasphere, measure có thể mang kiểu ngữ nghĩa và tiền tệ/đơn vị; calculated measure tham chiếu các measure khác. Đây là nơi triển khai một phần đặc tả đã thống nhất, không thay thế việc xác định nghĩa nghiệp vụ. Xem [Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html) và [Create a Calculated Measure](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/cf6bd0884d6b4b7b8ace669488941719.html).

### 4.3. Tỷ lệ phải giữ tử số và mẫu số

Với tỷ lệ giao đúng hạn, nếu hai nhóm có 8/10 và 9/30 đơn đúng hạn:

```text
Nhóm A = 80%
Nhóm B = 30%
Toàn phạm vi = (8 + 9) / (10 + 30) = 42,5%
```

Trung bình đơn giản của 80% và 30% là 55%, không phải tỷ lệ toàn bộ 40 đơn. Hồ sơ phải ghi cách tính tổng, mẫu số bằng 0 và điều kiện một đơn thuộc tập đo. Không chỉ lưu phần trăm đã hiển thị rồi yêu cầu hệ thống “tổng hợp hợp lý”.

Với chỉ tiêu tiền tệ, cấu hình chuyển đổi còn phụ thuộc loại model và nguồn. Tài liệu [SAP Analytics Cloud: Learn About Currency Conversion Tables](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html) là nguồn tra cứu cơ chế bảng tỷ giá; hồ sơ nghiệp vụ vẫn phải quyết định dùng tỷ giá nào cho mục đích nào.

## 5. Người xác nhận và bằng chứng chấp nhận

### 5.1. Phân chia câu hỏi xác nhận

| Vai trò trong dự án | Phần phải xác nhận | Ví dụ bằng chứng |
|---|---|---|
| Chủ sở hữu chỉ tiêu | Tên, nghĩa, mục đích, phạm vi, bao gồm/loại trừ | Bản định nghĩa có mã phiên bản và quyết định chấp thuận |
| Chuyên gia quy trình/nguồn | Chứng từ, trường, dấu, trạng thái, quan hệ điều chỉnh | Đối chiếu một tập chứng từ đại diện và mapping đã rà |
| Nhóm mô hình dữ liệu | Grain, khóa, join, công thức kỹ thuật, tổng hợp | Mapping, kết quả truy vết và kiểm thử trước/sau biến đổi |
| Người phụ trách phân quyền | Phạm vi đọc tổng/chi tiết theo nhóm được phép | Kết quả ca thử dương tính và âm tính |
| Người dùng nghiệm thu | Kết quả phục vụ đúng quyết định với bộ lọc đã thống nhất | UAT ghi kết quả kỳ vọng, thực tế và chấp nhận/không chấp nhận |
| Đầu mối vận hành | Mốc chốt, độ mới, cách báo lỗi và trách nhiệm xử lý | Hướng dẫn vận hành, ngưỡng và người nhận cảnh báo |

Đây là phân công công việc đề xuất cho hồ sơ, không phải danh sách role kỹ thuật SAP cần cấp nguyên xi. Quyền phê duyệt phải theo tổ chức dự án; không tự biến người có quyền sửa model thành người có quyền thay đổi nghĩa chỉ tiêu.

### 5.2. Một xác nhận có thể kiểm tra lại

Một bản ghi chấp nhận tốt phải chỉ ra:

1. Mã chỉ tiêu và phiên bản nào được duyệt.
2. Bộ dữ liệu, phạm vi, ngày và mốc chốt được dùng.
3. Giá trị kỳ vọng và giá trị quan sát, cả tổng và các lát cắt quan trọng.
4. Ai xác nhận phần nghiệp vụ, ai xác nhận nguồn, ai nghiệm thu kết quả.
5. Ngoại lệ còn mở, ảnh hưởng và quyết định có chấp nhận có điều kiện hay không.
6. Ngày hiệu lực và điều kiện phải kiểm thử lại.

Ví dụ, câu “đã thấy 130 triệu trên SAC” không đủ nếu chưa biết đó là công ty nào, đồng tiền nào, có quyền xem các công ty trong tổng hay không và có dòng âm bị bỏ sót không.

```mermaid
flowchart TD
    A["Chốt câu hỏi và người sở hữu chỉ tiêu"] --> B["Định nghĩa phạm vi và phiên bản"]
    B --> C["Xác minh chứng từ và mapping nguồn"]
    C --> D["Ghi công thức và quy tắc ngoại lệ"]
    D --> E["Tạo dữ liệu và kết quả kỳ vọng"]
    E --> F["Triển khai và đối chiếu cùng phạm vi"]
    F --> G{"Nguồn, số liệu và quyền đều đạt?"}
    G -- "Chưa đạt" --> H["Ghi sai lệch và người xử lý"]
    H --> C
    G -- "Đạt" --> I["Xác nhận đúng phiên bản và bàn giao"]
```

## 6. Ví dụ hoàn chỉnh: hồ sơ doanh số thuần theo ngày hóa đơn

### 6.1. Bối cảnh và dữ liệu đầu vào

Một nhóm bán hàng muốn so sánh giá trị hóa đơn tháng 11 giữa hai công ty. Họ **chưa yêu cầu doanh thu kế toán**. Cần xem tổng và truy về các dòng chứng từ đủ điều kiện. Mọi mã, trạng thái và số dưới đây là dữ liệu học tập giả lập; `FINAL`/`DRAFT` là nhãn logic của ví dụ, không phải mã trạng thái SAP chuẩn.

Dữ liệu tại mốc chốt 02/12/2026 08:00, giờ Việt Nam:

| Khóa dòng logic | Công ty | Ngày hóa đơn | Loại nghiệp vụ | Trạng thái | Giá trị thuần có dấu, triệu VND |
|---|---|---|---|---|---:|
| S1/A/I01/10 | A | 05/11/2026 | Hóa đơn | FINAL | +100 |
| S1/A/I02/10 | A | 18/11/2026 | Hóa đơn | FINAL | +60 |
| S1/A/R01/10 | A | 20/11/2026 | Đảo toàn bộ I01 | FINAL | -100 |
| S1/A/C01/10 | A | 25/11/2026 | Giảm giá liên quan I02 | FINAL | -10 |
| S1/B/I03/10 | B | 28/11/2026 | Hóa đơn | FINAL | +80 |
| S1/A/D01/10 | A | 29/11/2026 | Bản nháp | DRAFT | +25 |
| S1/A/I04/10 | A | 01/12/2026 | Hóa đơn | FINAL | +30 |

Trong ví dụ, các giá trị đã loại thuế, đã có dấu đúng và cùng tiền tệ VND. Khóa dòng đã duy nhất trong tập S1; triển khai thật phải xác minh khóa đủ cho đối tượng thực tế, không sao chép cấu trúc khóa ví dụ một cách máy móc.

### 6.2. Hồ sơ mẫu được điền

| Trường | Giá trị của hồ sơ mô phỏng |
|---|---|
| Mã và phiên bản | SALES_BILLING_NET / 1.0 |
| Tên | Doanh số thuần theo ngày hóa đơn |
| Mục đích | Quản lý bán hàng so sánh giá trị hóa đơn tháng theo công ty và truy nguyên chênh lệch |
| Định nghĩa | Tổng giá trị thuần có dấu của các dòng hóa đơn và điều chỉnh đủ điều kiện theo ngày hóa đơn trong kỳ |
| Không đại diện cho | Doanh thu được ghi nhận theo kế toán, tiền đã thu hoặc giá trị đơn hàng chưa lập hóa đơn |
| Phạm vi | Nguồn giả lập S1, công ty A và B; tháng 11/2026 |
| Grain và khóa | Một dòng chứng từ; khóa dòng logic như bảng dữ liệu, không trùng trong tập này |
| Điều kiện chọn | Ngày hóa đơn từ 01/11 đến trước 01/12/2026; trạng thái FINAL; công ty thuộc phạm vi yêu cầu |
| Giá trị và dấu | SignedNetAmount; giữ giá trị dương/âm đã chuẩn hóa đúng; không đảo dấu lần hai |
| Tiền tệ và thuế | VND; tiền thuần không gồm thuế; bảng trình bày theo triệu VND, không quy đổi trong case |
| Tổng hợp | Cộng theo công ty và cùng tiền tệ; tổng A+B chỉ cho người được phép xem cả hai |
| Mốc dữ liệu | Bản dữ liệu tại 02/12/2026 08:00, giờ Việt Nam; ghi mốc này cùng bản công bố |
| Nguồn kiểm soát | Bảng chứng từ giả lập ở 6.1; khi triển khai phải thay bằng nguồn và mapping đã xác minh |
| Lớp thực hiện | Một measure dùng chung thực hiện quy tắc; story không cộng/trừ thêm cùng điều chỉnh |
| Chủ sở hữu nghiệp vụ | Trưởng nhóm kiểm soát bán hàng trong tình huống |
| Người xác nhận nguồn | Chuyên gia nghiệp vụ lập hóa đơn và đầu mối dữ liệu nguồn trong tình huống |
| Người xác nhận kết quả | Đại diện bán hàng cùng người kiểm thử dữ liệu trong tình huống |
| Quyền | U-A chỉ A; U-B chỉ B; U-AB cả hai; U-0 không xem tổng lẫn chi tiết |
| Ngoại lệ | Khóa trùng chưa giải thích, số tiền thiếu, trạng thái chưa biết hoặc phạm vi không đủ làm bản chốt chưa đạt |
| Trạng thái mẫu | Định nghĩa và kỳ vọng đã chốt cho bài tập; chưa phải nghiệm thu một hệ thống sản xuất |

Hồ sơ này hoàn chỉnh cho tập dữ liệu giả lập đã cho. Nó **không chứng nhận** tenant, CDS, mô hình Datasphere/BW/4HANA hoặc story thật. Trong dự án, mọi trường mapping và bằng chứng kỹ thuật còn phải được điền bằng đối tượng thực đã kiểm tra.

### 6.3. Kết quả phải bàn giao

Chọn năm dòng FINAL thuộc tháng 11. Loại dòng nháp +25 và dòng tháng 12 +30:

```text
Công ty A = 100 + 60 - 100 - 10 = 50 triệu VND
Công ty B = 80 triệu VND
Toàn phạm vi A+B = 50 + 80 = 130 triệu VND
Số dòng đóng góp: A có 4; B có 1; toàn phạm vi có 5.
```

| Người dùng thử | Tổng được phép thấy | Dòng chi tiết được phép thấy | Điều không được chấp nhận |
|---|---:|---|---|
| U-A | 50 triệu VND | 4 dòng A thuộc kỳ | Lộ tổng 130 hoặc dòng B |
| U-B | 80 triệu VND | 1 dòng B thuộc kỳ | Lộ dòng A |
| U-AB | 130 triệu VND | 5 dòng A và B thuộc kỳ | Chỉ đúng tổng nhưng sai phân bổ A/B |
| U-0 | Không được cấp dữ liệu | Không có chi tiết | Hiển thị tổng 130 dù đã ẩn bảng chi tiết |

“Không được cấp dữ liệu” phải có hành vi từ chối/không có phạm vi theo thiết kế, không tự hiển thị 0 rồi làm người dùng hiểu rằng doanh số bằng 0. Bộ ca thử phải xác minh cả truy vấn trực tiếp/điều hướng được phép dùng, không chỉ ẩn một thành phần giao diện.

**Ba quyết định thiết kế cần được người xác nhận nhìn thấy:**

1. **Dùng ngày hóa đơn:** phục vụ so sánh bán hàng theo kỳ hóa đơn. Nếu kế toán cần ngày hạch toán, tạo định nghĩa khác hoặc một lựa chọn có ngữ nghĩa rõ; không đổi trường ngày trong nền mà giữ tên và phiên bản cũ.
2. **Giữ dòng đảo -100:** cho phép giải thích I01 không còn đóng góp ròng. Nếu loại riêng R01, A sẽ tăng sai từ 50 lên 150. Chỉ đối chiếu tổng có thể bỏ qua lỗi đối ứng hoặc phân bổ.
3. **Một công thức chủ quản, nhiều phạm vi quyền:** tổng cho U-A được tính trên dữ liệu A được phép, không lấy tổng toàn tập rồi chỉ ẩn cột B. Nghiệm thu số và quyền phải đi cùng nhau.

### 6.4. Ngoại lệ đến muộn và ranh giới kế toán

**Điều chỉnh đến sau bản chốt:** ngày 03/12 nhận thêm một chứng từ giảm giá -5 triệu cho A, ngày hóa đơn 30/11. Bản chốt 02/12 vẫn là A=50, B=80, tổng=130. Nếu quy định cho phép bản điều chỉnh, tạo bản công bố mới có tổng 125, trong đó A=45 và B=80, kèm lý do chênh lệch -5. Không thay âm thầm số lịch sử đã được người khác sử dụng. Có thể giữ nguyên phiên bản định nghĩa 1.0 vì công thức chưa đổi, nhưng phải tăng phiên bản bản dữ liệu/bản công bố.

**Hóa đơn và kế toán chưa cùng trạng thái:** giả sử I03 có ngày hóa đơn 28/11 nhưng chỉ được hạch toán theo quy trình vào tháng 12. Chỉ tiêu SALES_BILLING_NET của tháng 11 vẫn bao gồm +80 theo định nghĩa hiện tại. Báo cáo kế toán có thể khác do kỳ hạch toán hoặc quy tắc ghi nhận. Cần lập cầu nối chênh lệch theo chứng từ, không sửa công thức hóa đơn để ép hai tổng bằng nhau. Ví dụ không quy định toàn bộ chính sách ghi nhận doanh thu của doanh nghiệp.

**Còn thiếu dữ liệu:** nếu dòng R01 chưa được đưa vào kho, tổng đang là 230 triệu, không phải 130. Ghi nhận thiếu dòng đảo -100; chỉ chốt đạt khi tập nguồn và đích ở cùng mốc có đủ dòng, hoặc báo rõ bản chốt chưa hoàn chỉnh. Không nâng ngưỡng sai lệch lên 100 triệu để qua nghiệm thu.

### 6.5. Bộ ghi nhận nghiệm thu mẫu

Các kết quả dưới đây là **kỳ vọng của tình huống**, không phải kết quả đã chạy trên SAP:

| Ca thử | Kỳ vọng | Người xác nhận phần liên quan | Bằng chứng cần lưu khi chạy thật |
|---|---|---|---|
| T01: Tập đủ điều kiện | Đúng 5 dòng; loại nháp và tháng 12 | Chuyên gia nguồn | Danh sách khóa nguồn và lý do chọn/loại |
| T02: Giá trị theo công ty | A=50, B=80; U-AB có tổng 130 | Chủ sở hữu chỉ tiêu | Đối chiếu từng công ty, cùng tiền tệ/mốc |
| T03: Đảo và giảm giá | Giữ -100 và -10 đúng một lần | Chuyên gia nguồn, nhóm mô hình | Đường đi từ dòng nguồn đến measure |
| T04: Quyền âm tính | U-0 không có tổng/chi tiết; U-A không thấy B | Đầu mối phân quyền | Kết quả thử theo tài khoản được phê duyệt |
| T05: Dữ liệu đến muộn | Bản gốc 130; bản điều chỉnh 125 có dấu vết | Chủ sở hữu và vận hành | Hai mốc dữ liệu, bảng chênh lệch và quyết định công bố |

Một lần nghiệm thu đạt không cho phép thay đổi công thức tùy ý về sau. Nếu đổi trạng thái đủ điều kiện, cấp chi tiết, nguồn, tỷ giá hoặc phân quyền, phải đánh giá ca thử nào cần chạy lại và người nào cần xác nhận lại.

## 7. Quản lý phiên bản và bất đồng về chỉ tiêu

Tách ba loại thay đổi:

| Loại thay đổi | Ví dụ | Cách ghi nhận |
|---|---|---|
| Định nghĩa | Đổi từ ngày hóa đơn sang ngày hạch toán | Phiên bản định nghĩa mới; đánh giá tính lại lịch sử và tên hiển thị |
| Dữ liệu tại một thời điểm | Có thêm chứng từ đến muộn theo cùng công thức | Phiên bản bản công bố mới; giữ dấu vết bản cũ và chênh lệch |
| Triển khai | Thay đường truy cập nguồn nhưng giữ nguyên nghĩa | Phiên bản mapping/triển khai; chạy kiểm thử tương đương và đánh giá quyền |

Không mặc định mọi thay đổi kỹ thuật đều vô hại. Một join mới có thể nhân số dòng, một hierarchy mới có thể chuyển số giữa nhóm, một kết nối mới có thể có phạm vi quyền khác.

Nếu hai phòng ban không thống nhất về định nghĩa “doanh thu”, hãy ghi hai phương án với dữ liệu minh họa và người có quyền ra quyết định. Không để nhóm phát triển tự chọn một cách rồi mang tên chung ra công bố. Trong thời gian chờ, đánh dấu hồ sơ là chưa được chấp nhận cho mục đích sử dụng đó; phần nào đã rõ vẫn có thể tiếp tục chuẩn bị mapping và ca kiểm thử.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hồ sơ chỉ ghi “doanh thu = SUM(Amount)” | Không tái hiện được kỳ, thuế, dấu và trạng thái | Ghi tập dòng, trường tiền, mã tiền, thời gian và ví dụ chọn/loại |
| Dùng tên CDS làm định nghĩa nghiệp vụ | Chọn nguồn trước khi rõ câu hỏi; field giống tên vẫn sai nghĩa | Chốt nghĩa và nguồn kiểm soát, rồi xác minh đối tượng kỹ thuật phù hợp |
| Cộng nhiều tiền tệ và gắn nhãn VND | Số tổng không có nghĩa | Tách theo mã tiền; chỉ quy đổi với quy tắc và tỷ giá đủ bằng chứng |
| Loại toàn bộ chứng từ có dấu âm | Giá trị bị phóng đại, đảo/giảm giá mất dấu vết | Xác minh loại và dấu; giữ quy tắc chọn/đối ứng được người sở hữu duyệt |
| Nghiệm thu tổng mà không xem công ty và chi tiết | Tổng trùng do bù sai, hoặc phân bổ sai | Chốt ca thử theo lát cắt, khóa dòng và các tài khoản đại diện |
| Ghi tên một quản lý là đã có phê duyệt | Không biết họ duyệt công thức, nguồn hay giao diện | Lưu quyết định gắn phiên bản, phạm vi, bộ dữ liệu và kết quả |
| Thay nguồn hoặc công thức nhưng giữ bản hồ sơ cũ | Người dùng không giải thích được số lịch sử đổi | Phân loại thay đổi, quản lý phiên bản và xác nhận lại ca bị ảnh hưởng |
| Cho null hoặc thiếu tỷ giá thành 0 | Tổng thấp hơn thực tế nhưng trông hợp lệ | Ghi trạng thái chưa đủ dữ liệu, tách lỗi và chặn bản công bố cần hoàn chỉnh |

## 9. Bài thực hành

### Bài 1. Hoàn thiện định nghĩa trước khi tính

Một nhóm yêu cầu: “Doanh thu tháng 11 của A là tổng số tiền chứng từ”. Ba dòng có giá trị lần lượt +90, -15 và +20 triệu VND. Hai dòng đầu là hóa đơn/giảm giá FINAL ngày 12 và 20/11; dòng cuối là DRAFT ngày 25/11. Họ muốn giá trị thuần theo ngày hóa đơn, loại bản nháp, không gồm thuế; các số đã thuần và có dấu đúng.

Hãy viết mã/tên chỉ tiêu đề xuất, tập chọn, công thức, kết quả kỳ vọng và hai vai trò cần xác nhận nghiệp vụ/nguồn. Chỉ rõ vì sao “tổng số tiền chứng từ” chưa đủ.

### Bài 2. Tiền tệ và dữ liệu chưa đủ

Một chỉ tiêu tháng có hai dòng đủ điều kiện: +100 USD và +1.500.000 VND. Quy tắc được giao là đổi sang VND với tỷ giá 25.000 VND/USD tại ngày đã chốt, rồi cộng. Lần chạy thứ hai không tìm thấy tỷ giá hợp lệ cho USD.

Tính kết quả lần thứ nhất. Với lần thứ hai, mô tả trạng thái công bố, thông tin lỗi cần ghi và người cần xử lý/xác nhận; không tự thay USD bằng 0.

### Bài 3. Xác nhận quy tắc tổng tỷ lệ

Hai khu vực có kết quả giao đúng hạn: A đạt 8 trên 10 đơn, B đạt 9 trên 30 đơn. Chỉ tiêu đo tỷ lệ trên toàn bộ các đơn đủ điều kiện; mỗi đơn chỉ thuộc một khu vực.

Lập công thức theo khu vực và toàn phạm vi, chỉ ra kết quả sai nếu lấy trung bình hai tỷ lệ, và nêu quy tắc cần bổ sung nếu mẫu số bằng 0. Kết quả bàn giao phải giữ được tử số/mẫu số để kiểm tra.

### Bài 4. Thay đổi định nghĩa hay bản dữ liệu?

Hồ sơ NET_BILLING/1.0 đo theo ngày hóa đơn; bản chốt tháng 11 là 200 triệu VND. Sau chốt có chứng từ giảm giá -8 triệu có ngày hóa đơn tháng 11. Đồng thời, tài chính yêu cầu mọi báo cáo “doanh thu” chuyển sang ngày hạch toán từ tháng sau. Chưa có bằng chứng họ đã duyệt việc tính lại lịch sử.

Lập bảng ghi nhận cho hai thay đổi, mỗi dòng gồm: loại thay đổi; mã/phiên bản và trạng thái đề xuất của hồ sơ hoặc bản công bố; giá trị kỳ vọng hoặc điều chưa đủ dữ liệu để tính; bằng chứng và người cần xác nhận. Đề xuất kết quả của bản điều chỉnh theo công thức 1.0 và nội dung phải chốt trước khi đổi định nghĩa. Không được khẳng định tháng 11 theo ngày hạch toán cũng là 192 triệu vì chưa có dữ liệu tương ứng.

## 10. Câu hỏi tự kiểm tra

1. Vì sao hai chỉ tiêu đều có tên “doanh thu tháng” vẫn có thể không so sánh trực tiếp được?
2. Người xác nhận nghiệp vụ có tự động chứng nhận CDS hỗ trợ trích xuất hoặc delta không?
3. Nêu khác biệt giữa phiên bản định nghĩa và phiên bản bản công bố.
4. Vì sao đúng tổng 130 triệu chưa đủ để nghiệm thu bộ số liệu của ví dụ?
5. Khi thiếu giá trị tiền hoặc tỷ giá, vì sao không mặc định đưa số 0 vào tổng?

## 11. Đáp án gợi ý

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1:** Có thể đề xuất mã SALES_BILLING_NET_A/1.0, tên “Doanh số hóa đơn thuần công ty A theo ngày hóa đơn”. Chọn FINAL, công ty A, ngày hóa đơn thuộc tháng 11; tiền thuần VND đã mang dấu. Kết quả là 90 - 15 = **75 triệu VND**; loại DRAFT +20. Chủ sở hữu bán hàng xác nhận nghĩa và điều kiện chọn; chuyên gia lập hóa đơn/nguồn xác nhận trạng thái, dấu và trường tiền. Cách ghi ban đầu chưa nói bản nháp có được chọn, số âm xử lý thế nào và trường tiền đã gồm thuế hay chưa.

**Bài 2:** 100 × 25.000 + 1.500.000 = **4.000.000 VND**. Lần hai chưa có tổng VND hoàn chỉnh; ghi rõ dòng/nguồn và mã tiền cần quy đổi, ngày/loại tỷ giá yêu cầu, lý do không tìm thấy và phạm vi bị ảnh hưởng. Đầu mối dữ liệu tỷ giá xử lý dữ liệu; chủ sở hữu chỉ tiêu/vận hành xác nhận cách xử lý và điều kiện công bố. Có thể báo riêng phần VND đã biết nếu quy trình cho phép, nhưng không gắn nhãn đó là tổng toàn bộ.

**Bài 3:** A=80%; B=30%; toàn phạm vi=(8+9)/(10+30)=**42,5%**. Trung bình hai phần trăm cho 55%, sai với yêu cầu cân theo số đơn. Lưu tử số 17, mẫu số 40 và phạm vi đơn để truy lại. Nếu mẫu số bằng 0, hồ sơ phải quy định một trạng thái như “không có tập đo/không áp dụng” đã được duyệt, không tự khẳng định tỷ lệ là 0% hoặc 100%.

**Bài 4:** Một bảng ghi nhận đáp ứng yêu cầu có thể là:

| Thay đổi | Loại, phiên bản và trạng thái đề xuất | Giá trị hoặc khoảng trống | Bằng chứng và người cần xác nhận |
|---|---|---|---|
| Nhận chứng từ giảm giá -8 triệu cho tháng 11 | Giữ định nghĩa NET_BILLING/1.0; tạo bản công bố tháng 11 sửa đổi, ở trạng thái chờ chấp nhận công bố | Bản điều chỉnh **192 triệu VND**; lưu bản gốc 200 và chênh lệch -8 | Danh sách khóa chứng từ, ngày hóa đơn, dấu, mốc nhận và cầu nối 200 - 8 = 192; chuyên gia nguồn xác nhận dòng điều chỉnh, chủ sở hữu chỉ tiêu xác nhận việc công bố theo quy trình |
| Yêu cầu đo theo ngày hạch toán từ tháng sau | Tạo đề xuất định nghĩa NET_BILLING/2.0 theo quy ước phiên bản của dự án, trạng thái dự thảo; không đổi hồ sơ 1.0 trong nền | Chưa đủ dữ liệu tính tháng 11 theo nghĩa mới; yêu cầu chuyển đổi chưa phải quyết định tính lại lịch sử | Đặc tả trường ngày/nguồn, phạm vi hiệu lực, tên hiển thị, quyết định hồi tố, cầu nối khác biệt và bộ kiểm thử; tài chính/chủ sở hữu duyệt nghĩa và hiệu lực, chuyên gia nguồn xác nhận mapping, nhóm triển khai kiểm chứng kết quả |

Tên bản sửa đổi và số phiên bản 2.0 ở đây là đề xuất quản trị, không phải mã SAP được tạo tự động. Giữ hai dòng tách biệt vì dữ liệu thay đổi theo công thức cũ không có nghĩa là tổ chức đã chấp nhận công thức mới. Không ghi yêu cầu chuyển đổi là phê duyệt hồi tố hoặc tự công bố số tháng 11 theo ngày hạch toán.

</details>

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

**Câu 1:** Chúng có thể khác chứng từ, ngày, phạm vi tổ chức, thuế, tiền tệ, dấu hoặc bản chốt. Chỉ so sánh sau khi đã xác nhận chúng cùng nghĩa hoặc đã có cầu nối giải thích chênh lệch.

**Câu 2:** Không. Họ xác nhận phần nghiệp vụ được phân công. Khả năng kỹ thuật của đối tượng phải được nhóm nguồn/kỹ thuật kiểm chứng theo đúng hệ thống, phiên bản và cơ chế kết nối.

**Câu 3:** Phiên bản định nghĩa mô tả cách đo; phiên bản bản công bố xác định tập dữ liệu/mốc đang được công bố theo cách đo đó. Dữ liệu đến muộn có thể đổi bản công bố mà không đổi công thức.

**Câu 4:** Số đúng có thể che phân bổ sai giữa A và B, thiếu dòng âm bù với lỗi khác hoặc lộ dữ liệu qua tổng. Cần A=50, B=80, tập dòng đúng và quyền đúng cho từng người dùng.

**Câu 5:** Thiếu dữ liệu là chưa biết đủ, còn 0 là một giá trị có nghĩa. Đưa 0 vào sẽ làm mất bằng chứng thiếu dữ liệu và có thể công bố một tổng sai như thể đã hoàn chỉnh.

</details>

## 12. Checklist nghiệm thu hồ sơ chỉ tiêu

- [ ] Mã, tên, phiên bản và trạng thái định nghĩa đã rõ, không chỉ có nhãn biểu đồ.
- [ ] Mục đích sử dụng và phần không đại diện đã được ghi bằng ngôn ngữ nghiệp vụ.
- [ ] Nguồn chứng từ và nguồn kiểm soát phù hợp với chỉ tiêu, không trộn hóa đơn với kế toán.
- [ ] Mapping đến đối tượng/trường thực tế có bằng chứng xác minh trong hệ thống được giao.
- [ ] Grain, khóa và quy tắc nhận diện trùng không loại nhầm giao dịch hợp lệ.
- [ ] Công thức nêu rõ tập dòng, dấu, thuế, trạng thái và cách tổng hợp.
- [ ] Tiền tệ/đơn vị, quy đổi, làm tròn và trường hợp thiếu dữ liệu có quy tắc cụ thể.
- [ ] Ngày nghiệp vụ, kỳ, mốc chốt và cách xử lý dữ liệu đến muộn đã thống nhất.
- [ ] Đã có kỳ vọng cả tổng, lát cắt và dòng chi tiết, kể cả đảo hoặc điều chỉnh.
- [ ] Ma trận quyền bao gồm người được phép, ngoài phạm vi và không được cấp dữ liệu.
- [ ] Người xác nhận từng phần cùng bằng chứng chấp nhận được gắn đúng phiên bản.
- [ ] Quy trình thay đổi cho biết khi nào kiểm thử lại và khi nào cần quyết định tính lại lịch sử.

## 13. Ghi nhớ

Một hồ sơ tốt cho phép trả lời liên tục bốn câu: **đang đo gì, lấy từ đâu, tính thế nào, ai đã chấp nhận dựa trên bằng chứng gì**. Các công cụ SAP thực hiện và phân phối cách đo đó; không công cụ nào tự quyết định thay tổ chức về nghĩa chỉ tiêu hoặc làm cho một tổng chưa được đối chiếu trở thành đáng tin.

## 14. Tài liệu tham khảo

1. [SAP Datasphere: Using the Business Glossary](https://help.sap.com/docs/SAP_DATASPHERE/aca3ccb4b2f84eb8b6154e8fd2812c0e/224f6bf5e5054c0697cbf26ff770358d.html): tra vai trò của định nghĩa thuật ngữ dùng chung và quan hệ với tài sản dữ liệu.
2. [SAP Datasphere: Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html): tra measure, nguồn fact và gắn tiền tệ/đơn vị khi triển khai đặc tả.
3. [SAP Datasphere: Create a Calculated Measure](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/cf6bd0884d6b4b7b8ace669488941719.html): tra cách xây calculated measure từ các measure khác và yêu cầu mô hình liên quan.
4. [SAP Analytics Cloud: Learn About Currency Conversion Tables](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html): tra dữ liệu tỷ giá phục vụ quy đổi; chọn đúng loại model và quy tắc đã được người sở hữu chỉ tiêu chấp nhận.
5. [SAP Datasphere: Create and Manage Glossary Terms](https://help.sap.com/docs/SAP_DATASPHERE/aca3ccb4b2f84eb8b6154e8fd2812c0e/193336a4eba94c978c08fd2cee625a3e.html): tra việc mô tả thuật ngữ và liên kết tới các đối tượng liên quan; phân biệt công bố metadata với nghiệm thu số liệu.

Khi áp dụng, mở tài liệu đúng phiên bản và kiểm tra khả năng đang có trong tenant. Các tài liệu sản phẩm hỗ trợ xác minh cách triển khai; các công thức và vai trò nghiệp vụ trong bài là mẫu thiết kế để tổ chức tự chốt theo quy trình của mình.
