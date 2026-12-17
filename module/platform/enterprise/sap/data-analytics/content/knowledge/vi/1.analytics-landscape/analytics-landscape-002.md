# Phân biệt câu hỏi vận hành với nhu cầu lưu lịch sử

> Một báo cáo chạy nhanh trên dữ liệu đang có chưa chắc trả lời được câu hỏi “tại thời điểm đó chúng ta đã biết gì?”. Trước khi chọn CDS, Datasphere, BW/4HANA hay một story trong SAP Analytics Cloud, phải chốt người dùng cần hành động theo trạng thái hiện tại, xem lại thực tế theo ngày nghiệp vụ, hay tái hiện bản số liệu đã được chốt.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt câu hỏi xử lý công việc hiện tại, lịch sử theo ngày nghiệp vụ và bản số liệu đã công bố.
- Viết hợp đồng báo cáo tách biệt ngày nghiệp vụ, cutoff dữ liệu, phiên bản và cơ cấu phân tích.
- Lựa chọn truy vấn hiện hành, snapshot hoặc dòng biến động dựa trên thông tin nguồn thực sự giữ được.
- Tính và giải thích chênh lệch giữa bản backlog gốc và bản điều chỉnh khi có sự kiện đến muộn.
- Thiết kế phép thử phát hiện lịch sử giả, gửi lại sự kiện và gán sai thuộc tính theo thời gian.

## 1. Hai yêu cầu giống giao diện nhưng khác sản phẩm dữ liệu

Trưởng nhóm giao hàng mở một danh sách đơn bán còn thiếu hàng để phân công xử lý trong buổi sáng. Giám đốc chuỗi cung ứng mở một biểu đồ số lượng còn thiếu cuối mỗi ngày để đánh giá xu hướng. Cả hai có thể cùng gọi màn hình đó là “backlog đơn hàng”, cùng lọc theo sales organization và khách hàng, nhưng không thể mặc nhiên dùng chung một cách lưu dữ liệu.

- **Câu hỏi vận hành:** “Ngay lúc này, item nào còn phải giao và ai cần xử lý?” Giá trị sử dụng nằm ở việc xác định đúng trạng thái đang có và đi tiếp tới chứng từ được phép xem hoặc xử lý.
- **Câu hỏi lịch sử theo ngày nghiệp vụ:** “Đến cuối ngày 05/12, thực tế đã giao bao nhiêu?” Cần quy tắc tái dựng theo thời gian nghiệp vụ, kể cả các thông tin nhập sau nhưng có hiệu lực trong ngày đó.
- **Câu hỏi lịch sử bản đã chốt:** “Báo cáo gửi lúc 18:00 ngày 05/12 đã ghi nhận bao nhiêu?” Cần bảo toàn phiên bản dữ liệu được biết tại lần chốt ấy; không chỉ lọc ngày trên dữ liệu hiện tại.

Không phải mọi câu hỏi có chữ “tháng trước” đều đòi hỏi snapshot. Nếu chứng từ phát sinh được giữ đầy đủ, không bị ghi đè mất thông tin cần thiết và có quy tắc nghiệp vụ phù hợp, có thể tính tổng phát sinh theo tháng trực tiếp từ những chứng từ đó. Ngược lại, một yêu cầu chỉ nhìn lại “sáng nay” vẫn cần lịch sử nếu trạng thái hoặc thuộc tính đã thay đổi và người dùng muốn biết trạng thái trước khi thay đổi.

SAP mô tả embedded analytics của S/4HANA tập trung vào quyết định vận hành dựa trên dữ liệu giao dịch và master data đang có. VDM dựa trên CDS cung cấp lớp ngữ nghĩa ảo; bản thân lớp view không tự trở thành nơi bảo quản các phiên bản quá khứ. Đây là nền tảng để cân nhắc truy vấn trực tiếp, không phải kết luận rằng dữ liệu giao dịch hoàn toàn không có lịch sử. [SAP Learning: SAP S/4HANA embedded analytics](https://learning.sap.com/courses/analytics-with-sap-solutions/describing-sap-s-4hana-embedded-analytics_a41e48ea-c96c-4149-80d1-2aac9f092d1f).

## 2. Đừng gộp mọi mốc thời gian vào một cột ngày

### 2.1. Năm mốc cần hỏi riêng

| Mốc | Ý nghĩa trong yêu cầu phân tích | Ví dụ câu hỏi phải làm rõ |
| --- | --- | --- |
| Ngày, giờ nghiệp vụ | Sự kiện được tính thuộc ngày hoặc kỳ nào | Hàng được tính đã giao theo ngày xuất kho hay một mốc xác nhận khác? |
| Ngày, giờ ghi nhận ở nguồn | Khi hệ thống nguồn ghi nhận hoặc sửa thông tin | Có chứng từ nhập ngày 07 nhưng tính về ngày 05 không? |
| Ngày, giờ dữ liệu đến lớp phân tích | Khi sự kiện đã có thể được đọc trong sản phẩm dữ liệu | Lần nạp gần nhất đã chứa sự kiện đó chưa? |
| Mốc hiệu lực master data | Khoảng thời gian một thuộc tính được xem là có hiệu lực | Khách hàng thuộc vùng nào tại ngày bán? |
| Mốc chốt hoặc phiên bản báo cáo | Bộ dữ liệu và quy tắc đã được dùng khi phát hành số liệu | Có cần mở lại đúng bản đã gửi quản lý không? |

Các khái niệm trên là mô hình yêu cầu, không phải lời khẳng định rằng mọi CDS hay bảng SAP đều có sẵn đúng năm trường tương ứng. Phải kiểm tra nguồn cụ thể, edition, release, quyền truy cập và khả năng trích xuất trước khi cam kết. Một trường “last changed” không mặc nhiên chứa toàn bộ các giá trị trước khi thay đổi.

### 2.2. Ba cách hiểu “as of”

Một đặc tả chỉ ghi `as_of_date = 05/12` vẫn chưa đủ:

1. **Đúng theo nghiệp vụ:** tính các sự kiện có hiệu lực đến cuối ngày 05/12, kể cả sự kiện được nhập muộn. Số có thể được điều chỉnh khi xuất hiện dữ kiện mới.
2. **Đúng theo điều đã biết:** chỉ tính thông tin mà hệ thống phân tích đã biết tại lần chốt 18:00 ngày 05/12. Một sự kiện đến ngày 07/12 không được xuất hiện ngược trong bản chốt cũ.
3. **Đúng theo cơ cấu tại một ngày:** dùng nhóm khách hàng, vùng, cost center hoặc hierarchy có hiệu lực tại ngày tham chiếu. Đây là quy tắc gán thuộc tính, không tự quyết định sẽ lấy sự kiện nào vào chỉ tiêu.

Có thể cần cả ba trên cùng một sản phẩm. Khi đó hãy tách tham số, chẳng hạn “đến ngày nghiệp vụ”, “phiên bản chốt” và “cơ cấu phân tích”. Không dùng một date picker để ngầm điều khiển cả ba.

## 3. Nhận diện yêu cầu bằng các dấu hiệu cụ thể

| Dấu hiệu trong lời người dùng | Định hướng ban đầu | Điều chưa được phép suy đoán |
| --- | --- | --- |
| “Danh sách việc cần xử lý ngay”, “mở chứng từ từ dòng báo cáo” | Vận hành, dữ liệu đủ mới, ngữ cảnh chứng từ và quyền phù hợp | “Live” có nghĩa là không có độ trễ ở mọi lớp |
| “Số dư cuối mỗi ngày”, “số item đang mở lúc chốt” | Lưu trạng thái hoặc có đủ sự kiện để tái dựng trạng thái | Dữ liệu hiện tại có thể tự trả lại trạng thái cũ |
| “So với báo cáo đã ký tuần trước” | Bảo toàn bản phát hành và dấu vết điều chỉnh | Chạy lại cùng bộ lọc sẽ luôn ra cùng số |
| “Phân tích theo vùng khách hàng lúc bán” | Thuộc tính lịch sử tại giao dịch hoặc mô hình thời gian | Join master data hiện tại sẽ đúng |
| “Xem lại doanh thu hai năm theo cơ cấu vùng mới” | Dữ liệu quá khứ, gán lại theo cơ cấu hiện tại có chủ đích | Đây là số sai vì khác cơ cấu đã công bố năm trước |
| “Xu hướng toàn tập đoàn qua nhiều hệ thống” | Tích hợp, đồng nhất ngữ nghĩa và chính sách lịch sử | Mọi nguồn đều có cùng lịch kỳ, tiền tệ và cutoff |

Phân loại là bước đầu. Một danh sách vận hành vẫn có thể hiển thị xu hướng bảy ngày; một kho lịch sử vẫn có thể cập nhật thường xuyên. Hai trục **độ mới** và **khả năng tái hiện quá khứ** độc lập với nhau. Việc sao chép mỗi vài phút chưa chứng minh có lịch sử; việc lưu lịch sử không có nghĩa chỉ được nạp mỗi đêm.

## 4. Chọn cấu trúc dữ liệu theo điều phải tái hiện

### 4.1. Truy vấn trạng thái hiện tại

Nguồn cung cấp trạng thái hoặc số lượng hiện hành; báo cáo đọc qua mô hình được kiểm chứng về ngữ nghĩa và phân quyền. Thiết kế này phù hợp với danh sách xử lý công việc nếu dữ liệu nguồn đáp ứng câu hỏi và truy vấn không gây tải vượt mức chấp nhận.

Phải chốt ít nhất:

- Khóa chứng từ và item; thêm system, client hoặc đơn vị tổ chức khi cần để không trùng khóa giữa các nguồn.
- Quy tắc “còn mở”: dùng trạng thái chuẩn nào, loại trừ hủy, hoàn tất hoặc item không còn liên quan ra sao.
- Mức dữ liệu: item, schedule line hay một mức khác; không join các bảng con làm nhân bản số lượng.
- Độ mới cần đạt và cách hiển thị khi không đạt; đánh giá cả nguồn, kết nối, lớp mô hình và công cụ tiêu thụ.
- Cách mở chứng từ và quyền của người dùng, thay vì đưa mọi người về một tài khoản kỹ thuật có quyền rộng.

CDS có thể được dùng trong nhiều kịch bản như phân tích, truy cập ảo hoặc trích xuất; khả năng cụ thể phụ thuộc định nghĩa và annotation của view. Vì vậy, tìm được một analytical query không có nghĩa đã có extractor delta phù hợp để xây lịch sử. [SAP Learning: Key Aspects of S/4HANA embedded analytics](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identifying-key-aspects-of-sap-s-4hana-embedded-analytics_a95b03dd-ddc6-4845-a062-acb117cd13be).

### 4.2. Snapshot định kỳ

Snapshot lưu trạng thái tại một mốc, ví dụ cuối ngày. Một khóa khái niệm có thể là:

```text
(source_system, sales_order, item, snapshot_cutoff, snapshot_version)
```

Đây là thiết kế minh họa, không phải schema do SAP bắt buộc. Nếu chọn snapshot cuối ngày, phải quyết định cách xử lý item đã đóng: lưu bản số lượng bằng 0, lưu trạng thái đóng, hoặc có cơ chế khác cho phép phân biệt “đã đóng” với “chưa nạp được”. Chỉ lấy các item còn mở và bỏ mọi dòng vắng mặt rất dễ khiến người xem không biết item đã đóng hay dữ liệu bị thiếu.

Snapshot giúp đọc lại số đã lưu nhanh, nhưng chỉ biết những mốc đã chụp. Chụp cuối ngày không đủ trả lời chính xác trạng thái lúc 10:17 nếu không có nguồn lịch sử khác. Snapshot thất bại giữa chừng phải được đánh dấu chưa hoàn chỉnh, không phát hành như một bản đầy đủ.

### 4.3. Dòng sự kiện hoặc biến động

Lưu phát sinh và các lần điều chỉnh giúp tính trạng thái từ số đầu kỳ và biến động. Ví dụ minh họa:

```text
Số lượng còn phải giao tại T
  = Số lượng đã đặt có hiệu lực đến T
  - Số lượng đã giao được tính giảm nghĩa vụ đến T
  - Số lượng hủy có hiệu lực đến T
```

Công thức chỉ đúng khi bộ quy tắc đã định nghĩa cách xử lý sửa số lượng, đảo giao dịch, trả hàng, thay đơn vị tính và tình trạng hoàn tất. Không ép một công thức cộng trừ đơn giản lên mọi quy trình SAP. Cần có số đầu kỳ đáng tin hoặc đầy đủ sự kiện từ điểm bắt đầu được chọn.

Delta phục vụ truyền thay đổi không tự động tương đương nhật ký nghiệp vụ bất biến. Một cơ chế có thể gửi after-image, ảnh trước/sau, trạng thái xóa hoặc chỉ một tập thay đổi tùy nguồn. Phải hiểu nó cung cấp gì trước khi dùng để dựng số dư hay lịch sử.

### 4.4. Thuộc tính theo thời gian

Fact có thể giữ số phát sinh đúng, nhưng báo cáo theo nhóm vẫn thay đổi vì master data. Cần chọn một trong các cách có chủ đích:

- Giữ thuộc tính gắn với chứng từ lúc nghiệp vụ phát sinh.
- Gán lại tất cả fact theo thuộc tính hiện tại để xem theo cơ cấu mới.
- Lưu khoảng hiệu lực và tra theo một ngày tham chiếu được xác định rõ.

SAP BW/4HANA phân biệt các góc nhìn lịch sử, hiện tại và theo ngày tham chiếu khi thuộc tính master data thay đổi. Không có một góc nhìn tốt nhất cho mọi báo cáo; cần ghi rõ quy tắc được chọn. [SAP Learning: Tracking History Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-tracking-history-scenarios).

Trong Datasphere, mô hình dimension có thể được khai báo phụ thuộc thời gian. Đây là năng lực mô hình hóa; lịch sử vẫn cần được nguồn cung cấp hoặc được thu thập và giữ lại đúng cách. Không thể bật time dependency sau khi mất giá trị cũ rồi kỳ vọng công cụ tự tạo lại quá khứ. [SAP Help: Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html).

## 5. Ví dụ hoàn chỉnh: hai bản backlog cùng đúng nhưng không được trộn

### 5.1. Bối cảnh và quy ước

Doanh nghiệp minh họa An Phú sử dụng SAP S/4HANA. Nhóm giao hàng cần danh sách thiếu hàng hiện tại; quản lý cần xem backlog cuối ngày và đối chiếu với bản đã gửi. Dữ liệu dưới đây hoàn toàn giả lập, không phải chứng từ hay tên đối tượng kỹ thuật SAP thực tế.

Quy ước của case:

- Đơn vị là EA, không có quy đổi đơn vị; hai item cùng phạm vi tổ chức và cùng bộ quyền.
- Mỗi item có một nhu cầu tổng; không có schedule line con để tránh che mất vấn đề thời gian bằng vấn đề mức dữ liệu.
- “Đã giao” trong case là số lượng đã đạt sự kiện nghiệp vụ được nhóm xác nhận dùng để giảm nghĩa vụ giao; không mặc định mọi delivery document đều đồng nghĩa đã xuất kho.
- Không có trả hàng, đảo giao dịch hay sửa tăng số lượng ngoài các sự kiện đã liệt kê.
- Mốc chốt là 18:00 mỗi ngày, múi giờ nghiệp vụ UTC+07:00. Các sự kiện ngày 04–06 đều đã đến lớp phân tích trước mốc chốt tương ứng.
- “Bản gốc” giữ số đã biết tại cutoff; “bản điều chỉnh” tái tính theo ngày nghiệp vụ từ những thông tin đã biết đến cutoff mới và có nhãn riêng.

### 5.2. Phát sinh được biết đúng hạn

| Sự kiện | Item | Ngày nghiệp vụ | Thời điểm hệ thống phân tích biết | Thay đổi nghĩa vụ |
| --- | --- | --- | --- | ---: |
| Đặt hàng | SO-101/10 | 04/12/2026 | 04/12 trước 18:00 | +100 EA |
| Đặt hàng | SO-102/10 | 04/12/2026 | 04/12 trước 18:00 | +80 EA |
| Giao hàng | SO-101/10 | 05/12/2026 | 05/12 trước 18:00 | −40 EA |
| Hủy một phần | SO-101/10 | 06/12/2026 | 06/12 trước 18:00 | −10 EA |
| Giao hàng | SO-102/10 | 06/12/2026 | 06/12 trước 18:00 | −20 EA |

Bản chốt gốc có kết quả:

| Cutoff | SO-101/10 | SO-102/10 | Tổng backlog |
| --- | ---: | ---: | ---: |
| 04/12, 18:00 | 100 | 80 | 180 EA |
| 05/12, 18:00 | 60 | 80 | 140 EA |
| 06/12, 18:00 | 50 | 60 | 110 EA |

Hai kiểm tra ban đầu: ngày 05 giảm 40 EA do giao SO-101/10; ngày 06 giảm thêm 30 EA gồm hủy 10 và giao 20. Tổng theo từng ngày phải bằng tổng item cùng cutoff.

### 5.3. Một sự kiện đến muộn làm lộ khác biệt yêu cầu

Ngày 07/12, hệ thống phân tích nhận thêm sự kiện giao 15 EA của SO-101/10. Ngày nghiệp vụ của sự kiện là 05/12. Giả sử nó là phát sinh hợp lệ bổ sung, không phải bản gửi lại của lần giao 40 EA.

| Câu hỏi | Kết quả theo case | Lý do |
| --- | ---: | --- |
| Hiện tại còn phải giao bao nhiêu, sau khi đã biết mọi sự kiện nêu trên? | 95 EA | SO-101/10 còn 35; SO-102/10 còn 60 |
| Bản đã chốt 05/12 lúc 18:00 ghi bao nhiêu? | 140 EA | Chưa biết phát sinh 15 EA tại cutoff cũ |
| Backlog cuối ngày nghiệp vụ 05/12, điều chỉnh theo dữ liệu đã biết ngày 07/12? | 125 EA | SO-101/10 còn 45; SO-102/10 còn 80 |
| Backlog cuối ngày nghiệp vụ 06/12, cũng theo bản điều chỉnh ngày 07/12? | 95 EA | Tính thêm hủy 10 và giao 20 ngày 06 |

Nếu người dùng thấy “140” trên file đã gửi và “125” trên báo cáo chạy lại, không được vội kết luận một trong hai phép cộng sai. Hãy so sánh ngày nghiệp vụ, cutoff dữ liệu và chính sách điều chỉnh. Sản phẩm phải giải thích được cầu nối `140 − 15 = 125` và dẫn tới sự kiện làm thay đổi số.

Ngược lại, nếu nguồn gửi lại cùng sự kiện 15 EA lần nữa, đây không phải một lần giao mới. Lớp tích hợp phải nhận diện theo định danh và quy tắc nguồn để không trừ lần hai. Mốc nạp khác nhau không đủ để coi hai bản tin là hai nghiệp vụ.

### 5.4. Một thay đổi vùng khách hàng không được làm mất ý nghĩa chỉ tiêu

Khách hàng của SO-101/10 thuộc vùng Bắc đến hết ngày 05/12, chuyển sang vùng Trung từ ngày 06/12. Khách hàng của SO-102/10 luôn thuộc vùng Nam.

Xem bản chốt gốc ngày 05/12, tổng vẫn là 140 EA:

| Cách gán vùng | Bắc | Trung | Nam | Tổng |
| --- | ---: | ---: | ---: | ---: |
| Theo vùng có hiệu lực ngày 05/12 | 60 | 0 | 80 | 140 |
| Gán lại theo cơ cấu hiện tại sau ngày 06/12 | 0 | 60 | 80 | 140 |

Hai báo cáo có thể phục vụ hai quyết định khác nhau. Báo cáo “thực hiện theo vùng tại thời điểm chốt” dùng dòng thứ nhất. Báo cáo “đánh giá phần việc quá khứ của vùng đang quản lý khách hàng” có thể dùng dòng thứ hai, nhưng phải ghi nhãn để không bị hiểu là cơ cấu cũ.

Đây là trục khác với sự kiện đến muộn. Nếu vừa đổi sang bản điều chỉnh vừa đổi cơ cấu, người dùng thấy cả tổng và phân bố thay đổi; cần trình bày hai nguyên nhân riêng, không dồn vào nhãn “refresh dữ liệu”.

### 5.5. Sản phẩm bàn giao đề xuất cho case

**Danh sách vận hành:** đọc trạng thái hiện hành, có khóa item, số còn phải giao, dấu hiệu dữ liệu mới đến đâu và điều hướng tới chứng từ theo quyền. Khi độ mới không đạt, hiển thị cảnh báo rõ thay vì khiến người dùng hiểu là số đang tức thời.

**Sản phẩm lịch sử:** lưu các bản snapshot gốc tại cutoff và, nếu doanh nghiệp yêu cầu, các phiên bản điều chỉnh có liên kết tới bản gốc. Lưu đủ thông tin nguồn hoặc biến động đã kiểm chứng để giải thích điều chỉnh. Có trường trạng thái nạp, mã lần chốt, thời điểm cutoff và quy tắc gán vùng.

**Hai chế độ báo cáo:** “đã chốt” và “điều chỉnh theo thông tin mới nhất” không dùng chung một nhãn. Người xem chọn ngày nghiệp vụ và phiên bản; cơ cấu lịch sử hay hiện tại là lựa chọn ngữ nghĩa riêng, hoặc được cố định và mô tả trong từng báo cáo.

Trong landscape cụ thể, phần lịch sử có thể được xây trong Datasphere hoặc BW/4HANA theo tài sản sẵn có và yêu cầu quản trị. SAP Analytics Cloud là nơi tiêu thụ hoặc phân tích trong phương án này, không phải bằng chứng rằng dữ liệu nguồn đã được giữ lịch sử. Nếu dùng SAP Business Data Cloud, cũng phải kiểm chứng data product thực sự cung cấp mức dữ liệu, phạm vi thời gian, mốc cập nhật và thuộc tính nào; tên nền tảng không thay thế hợp đồng dữ liệu.

### 5.6. Ba quyết định thiết kế và bằng chứng nghiệm thu

1. **Giữ snapshot gốc, phát hành điều chỉnh riêng:** người nhận phải mở lại được đúng 140 EA đã công bố ngày 05/12. Bản 125 EA không được ghi đè bản đó; nó cần ghi cutoff mới và liên kết tới sự kiện giao bổ sung 15 EA để giải thích chênh lệch.
2. **Tách cơ cấu phân tích khỏi phiên bản chỉ tiêu:** trên bản gốc 05/12, đổi vùng lịch sử sang vùng hiện tại chỉ chuyển 60 EA từ Bắc sang Trung, không đổi tổng 140 EA. Cách tách này giúp phân biệt thay đổi cách phân nhóm với thay đổi sự thật nghiệp vụ đã biết.
3. **Giữ định danh sự kiện và trạng thái hoàn chỉnh của lần chốt:** sự kiện 15 EA có thể được gửi lại nhưng không được thành nghiệp vụ mới. Nếu một nguồn chưa nạp đủ, chưa có bằng chứng để công bố bản chốt hoàn tất, dù phép cộng các dòng đang có vẫn chạy được.

Đầu ra mẫu của case là danh sách hiện hành 95 EA, bản chốt gốc 05/12 là 140 EA và bản điều chỉnh 05/12 là 125 EA, đi kèm các lựa chọn vùng và dấu mốc đã mô tả. Chỉ nghiệm thu khi từng con số có thể truy ngược tới các item tương ứng, bản gốc đọc lại không thay đổi, và gửi lại cùng sự kiện không làm 95 EA giảm thêm. Ngoại lệ phát sinh muộn được xử lý bằng phiên bản điều chỉnh, không bằng sửa âm thầm bản đã gửi.

## 6. Cây quyết định trước khi chọn công cụ

```mermaid
flowchart TD
    A[Chốt câu hỏi kinh doanh] --> B{Chỉ cần trạng thái hiện tại?}
    B -->|Có| C[Kiểm tra nguồn, độ mới và quyền]
    C --> D[Đánh giá truy vấn vận hành phù hợp]
    B -->|Không| E{Nguồn giữ đủ thông tin quá khứ?}
    E -->|Có| F[Kiểm tra khả năng tái dựng theo mốc]
    E -->|Không| G[Thiết kế thu thập lịch sử từ thời điểm khả thi]
    F --> H{Phải giữ đúng bản đã công bố?}
    G --> H
    H -->|Có| I[Lưu cutoff và phiên bản chốt]
    H -->|Không| J[Chốt quy tắc điều chỉnh lịch sử]
    I --> K[Đối chiếu chỉ tiêu và thuộc tính thời gian]
    J --> K
```

Cây này không hứa khôi phục được lịch sử đã mất. Nếu dữ liệu cũ không thể lấy lại và không có nguồn thay thế được phép dùng, phải nêu rõ “lịch sử tin cậy từ ngày X”, đánh dấu khoảng không có dữ liệu và không tự sinh snapshot quá khứ bằng cách sao chép trạng thái hôm nay.

## 7. Hợp đồng báo cáo tối thiểu

Một báo cáo lịch sử có thể hoàn thành giao diện mà vẫn chưa hoàn thành yêu cầu. Hãy viết hợp đồng cụ thể như sau trước khi phát triển:

| Nội dung | Ví dụ đã chốt cho case | Vì sao cần |
| --- | --- | --- |
| Quyết định hỗ trợ | Phân công giao hàng; đánh giá backlog cuối ngày | Tách sản phẩm vận hành và lịch sử |
| Mức dữ liệu | Một item của đơn bán trong một hệ thống nguồn | Ngăn tổng sai do trùng hoặc nhân bản |
| Chỉ tiêu | Số lượng còn phải giao, đơn vị EA | Không lẫn giá trị tiền với số lượng |
| Mốc nghiệp vụ | Đến 18:00 ngày được chọn, UTC+07:00 theo quy ước case | Tránh hiểu “cuối ngày” khác nhau |
| Mốc thông tin | Cutoff của từng bản chốt | Giải thích dữ liệu đến muộn |
| Điều chỉnh | Giữ bản gốc; phát hành bản điều chỉnh riêng | Không làm biến mất số đã gửi |
| Master data | Theo vùng có hiệu lực tại ngày chốt, trừ chế độ gán lại được ghi nhãn | Bảo toàn ý nghĩa tổng theo vùng |
| Độ mới và độ hoàn chỉnh | Có trạng thái nạp và dấu mốc; chưa đầy đủ thì không công bố là bản chốt hoàn tất | Không nhầm thiếu dữ liệu với số bằng 0 |
| Lưu giữ | Thời hạn do nghiệp vụ, tuân thủ và quản trị dữ liệu phê duyệt | Không tự suy thời hạn từ tên công cụ |
| Quyền | Được xem đúng phạm vi tổ chức cho cả hiện tại và lịch sử | Lịch sử không phải lối đi vòng phân quyền |
| Truy nguồn | Mở được dòng hoặc tập chứng từ góp vào chỉ tiêu theo quyền | Giải thích chênh lệch có bằng chứng |

Trong dự án thật, mốc cutoff có thể khác ngày lịch, có nhiều ca hoặc phụ thuộc kỳ kế toán. Các giá trị trong case chỉ là giả định học tập; không đưa thẳng vào hệ thống sản xuất.

## 8. Kiểm chứng bằng tình huống thay đổi, không chỉ bằng một ảnh màn hình

### 8.1. Bộ thử có kết quả kỳ vọng

| Phép thử | Kết quả kỳ vọng |
| --- | --- |
| Truy vấn sau các sự kiện ngày 06, trước khi biết sự kiện muộn | Tổng hiện hành 110 EA |
| Nhận sự kiện giao bổ sung 15 EA vào ngày 07 | Tổng hiện hành còn 95 EA |
| Mở lại bản gốc cutoff 05/12 | Giữ 140 EA, không bị ghi đè |
| Mở bản điều chỉnh cho ngày nghiệp vụ 05/12 | Tổng 125 EA, có cầu nối giảm 15 |
| Gán lại vùng theo cơ cấu hiện tại trên bản gốc 05/12 | Tổng vẫn 140, chỉ chuyển 60 từ Bắc sang Trung |
| Nhận lại cùng một sự kiện 15 EA | Không trừ thêm 15, không tạo nghiệp vụ mới |
| Lần nạp thiếu một nguồn hoặc một phần phân vùng | Bản chốt không được gắn nhãn hoàn tất |
| Tổng hợp backlog của ba ngày 04–06 | Không cộng 180 + 140 + 110 thành backlog “430 EA” |

Backlog là chỉ tiêu trạng thái: có thể cộng giữa các item không trùng trong cùng một cutoff, nhưng cộng liên tiếp các snapshot ngày làm đếm lại cùng nghĩa vụ. Nếu muốn “backlog bình quân ngày” trong case, phải nêu công thức, số ngày hợp lệ và cách xử lý ngày thiếu; đó là một chỉ tiêu mới, không phải tổng snapshot.

### 8.2. Trình tự đối chiếu khi hai báo cáo lệch nhau

1. Giữ nguyên ngày, phiên bản, bộ lọc, quyền và đơn vị; không so hai màn hình khác ngữ cảnh.
2. So số dòng và tập khóa item trước khi so tổng.
3. Kiểm tra độ mới và mức hoàn chỉnh của từng nguồn.
4. Tách lệch do nghiệp vụ đến muộn khỏi lệch do thay đổi thuộc tính.
5. Kiểm tra trùng sự kiện, quan hệ một-nhiều và quy tắc hủy hoặc đảo.
6. Lập cầu nối số: số gốc + từng nhóm điều chỉnh = số được so sánh.
7. Chỉ công bố kết luận sau khi các dòng chênh lệch đã có giải thích hoặc được ghi nhận là ngoại lệ chưa xử lý.

Không dùng một ngưỡng sai số tiền tệ để bỏ qua chênh lệch số lượng trong case này. Nếu dự án cần dung sai, phải định nghĩa theo từng chỉ tiêu, đơn vị và chính sách làm tròn.

## 9. Lỗi thường gặp và cách sửa

Bảy lỗi sau đều có thể tạo ra “lịch sử giả”, ngay cả khi giao diện và phép cộng không báo lỗi:

| Lựa chọn sai | Hệ quả nhìn thấy | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Lọc ngày tạo đơn trên bảng trạng thái hôm nay rồi gọi đó là backlog quá khứ | Đơn cũ đã hoàn tất biến mất hoặc mang số lượng hiện tại | Dùng nguồn tái dựng đủ biến động hoặc snapshot đúng cutoff; kiểm tra một item có thay đổi |
| Nạp lại toàn bộ và ghi đè bản đã chốt | Báo cáo cũ tự đổi, không giải thích được bản đã gửi | Giữ phiên bản gốc; tách nhánh điều chỉnh và kiểm tra readback bản cũ |
| Join vùng khách hàng hiện tại cho mọi báo cáo mà không ghi nhãn | Tổng vùng quá khứ thay đổi dù fact không đổi | Chốt cơ cấu hiện tại hay lịch sử; thử khách hàng chuyển vùng |
| Chỉ lưu thời điểm nạp, bỏ ngày nghiệp vụ | Không thể phân loại sự kiện nhập muộn | Giữ cả mốc nghiệp vụ và mốc tiếp nhận cần thiết; thử sự kiện ngày 05 đến ngày 07 |
| Có delta thì tuyên bố có đủ lịch sử | Thiếu số đầu kỳ, mất ảnh trước hoặc hiểu sai xóa | Kiểm tra contract delta và khả năng dựng lại một chuỗi thay đổi thực tế |
| Cộng backlog của nhiều ngày thành một tổng | Cùng nghĩa vụ bị đếm lại | Dùng cuối kỳ, bình quân hoặc chỉ tiêu được định nghĩa rõ |
| Đưa snapshot bằng 0 khi nạp thất bại | Người quản lý hiểu đã hết backlog | Phân biệt 0, thiếu dữ liệu và bản chốt không hoàn chỉnh |

## 10. Bài thực hành

### Bài 1. Viết lại yêu cầu mơ hồ

Người dùng nói: “Cho tôi backlog tháng trước, số phải khớp file đã gửi, nhưng dùng vùng khách hàng mới nhất.” Viết lại yêu cầu thành một hợp đồng ngắn có ngày nghiệp vụ, cutoff hoặc phiên bản, quy tắc vùng và nguyên tắc xử lý phát sinh muộn. Nêu điều gì còn phải hỏi để tránh hiểu “tháng trước” là một tổng snapshot.

### Bài 2. Tính hai loại lịch sử

Dùng dữ liệu case. Tính backlog SO-101/10 cuối ngày nghiệp vụ 05/12 theo bản gốc và theo bản điều chỉnh biết đến ngày 07/12. Sau đó tính tổng hai item theo cả hai bản và lập cầu nối chênh lệch.

### Bài 3. Chỉ còn trạng thái hiện tại

Một extractor chỉ trả lại số còn phải giao hiện tại; không có sự kiện, before-image, snapshot cũ hoặc nguồn lịch sử thay thế. Nhóm muốn biểu đồ chính xác cho 90 ngày trước ngày triển khai. Hãy nêu phần có thể bàn giao, phần không đủ bằng chứng và cách ghi giới hạn cho người dùng.

### Bài 4. Chọn cách lưu

Ba nhu cầu: (a) danh sách item cần xử lý ngay; (b) backlog cuối mỗi ngày giữ đúng bản công bố; (c) phân bố backlog lịch sử theo vùng hiện tại và vùng tại ngày chốt. Đề xuất cách cung cấp dữ liệu cho từng nhu cầu, thông tin phải giữ và ít nhất một phép thử phát hiện thiết kế sai.

## 11. Câu hỏi tự kiểm tra

1. “Tại thời điểm đó” có thể chỉ ba góc nhìn thời gian nào, và vì sao một cột `as_of_date` không đủ diễn đạt chúng?
2. Một bản snapshot cuối ngày có đủ chứng minh trạng thái lúc 10:17 cùng ngày không? Cần bằng chứng nào nếu người dùng đòi hỏi mốc đó?
3. Vì sao nguồn có delta vẫn có thể không đáp ứng yêu cầu tái dựng lịch sử?
4. Khi khách hàng đổi vùng, hai báo cáo theo vùng khác nhau nhưng cùng tổng có nhất thiết sai không? Phải ghi rõ điều gì để người dùng không hiểu nhầm?
5. Vì sao số lượng bằng 0 và bản chốt không hoàn chỉnh không được hiển thị như nhau?

## 12. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1:** Có thể viết: “Hiển thị backlog tại cutoff cuối tháng trước từ đúng phiên bản đã phát hành; phân bổ lại các item đó theo vùng khách hàng hiện hành, ghi nhãn cơ cấu hiện tại. Giữ số tổng của bản gốc; không tự đưa phát sinh biết sau cutoff vào bản này.” Còn phải hỏi người dùng muốn số cuối tháng, bình quân ngày hay một chỉ tiêu khác; phiên bản file nào, mốc giờ nào, bộ lọc và quyền nào. Nếu muốn dùng cả dữ liệu điều chỉnh thì đó là lựa chọn riêng, không còn là yêu cầu tổng khớp bản gốc một cách mặc định.

**Bài 2:** SO-101/10 bản gốc là `100 − 40 = 60 EA`. Bản điều chỉnh ngày 05 là `100 − 40 − 15 = 45 EA`; chưa trừ hủy 10 vì hủy có hiệu lực ngày 06. SO-102/10 cuối ngày 05 vẫn 80 EA. Hai tổng lần lượt 140 và 125 EA; cầu nối là giảm 15 EA do sự kiện đến muộn có ngày nghiệp vụ 05/12.

**Bài 3:** Có thể bàn giao trạng thái hiện hành và thiết kế thu thập snapshot hoặc lịch sử phù hợp từ mốc triển khai. Không đủ bằng chứng để cam kết 90 snapshot quá khứ chính xác. Đặt mốc bắt đầu lịch sử tin cậy, thể hiện giai đoạn trước đó là không có dữ liệu, tìm nguồn thay thế hợp lệ nếu được cho phép và kiểm chứng. Không sao chép trạng thái hiện tại ra 90 ngày.

**Bài 4:** (a) Truy vấn vận hành qua nguồn phù hợp, giữ khóa và quyền, thử một item vừa được xử lý. (b) Snapshot có cutoff, version và trạng thái hoàn chỉnh; thử sự kiện đến muộn không làm đổi bản gốc. (c) Giữ fact hoặc snapshot cùng thuộc tính lịch sử cần thiết và master data hiện tại hoặc theo thời gian; hai chế độ gán vùng có nhãn khác nhau. Thử SO-101/10 chuyển vùng: tổng không đổi khi chỉ đổi cách gán vùng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

**Câu 1:** Ba góc nhìn là thực tế theo ngày nghiệp vụ, thông tin đã biết tại cutoff của một bản công bố, và thuộc tính hoặc cơ cấu có hiệu lực tại ngày tham chiếu. Một ngày không mô tả được cả phạm vi sự kiện, phiên bản thông tin và cách gán thuộc tính; phải tách tham số hoặc cố định và ghi nhãn từng quy tắc.

**Câu 2:** Không. Snapshot cuối ngày chỉ chứng minh trạng thái tại mốc chụp, không ghi lại mọi biến động trước đó. Muốn trả lời chính xác lúc 10:17 phải có snapshot đúng mốc hoặc số đầu kỳ và các sự kiện/thay đổi đủ chi tiết, đúng trình tự và quy tắc để tái dựng; nếu không có thì phải báo giới hạn.

**Câu 3:** Delta có thể chỉ cung cấp ảnh sau, tín hiệu xóa hoặc một tập thay đổi, không nhất thiết chứa mọi giá trị cũ hay ngữ nghĩa nghiệp vụ. Thiếu số đầu kỳ, định danh sự kiện hoặc quy tắc diễn giải thay đổi thì chưa thể chứng minh trạng thái quá khứ; phải kiểm tra contract của nguồn cụ thể.

**Câu 4:** Không nhất thiết. Một báo cáo có thể dùng vùng tại ngày nghiệp vụ, báo cáo kia gán cùng fact theo vùng hiện hành để phục vụ quyết định khác. Phải ghi rõ phiên bản fact, ngày tham chiếu và quy tắc vùng; khi chỉ đổi cách gán vùng thì tổng trong cùng phạm vi phải giữ nguyên.

**Câu 5:** Số 0 là một kết quả có bằng chứng từ dữ liệu đầy đủ, còn bản chốt không hoàn chỉnh là chưa biết đủ để kết luận. Biến thiếu dữ liệu thành 0 có thể khiến quản lý tưởng không còn nghĩa vụ giao hàng; cần trạng thái nạp và cảnh báo riêng, không công bố bản thiếu như đã hoàn tất.

</details>

## 13. Checklist nghiệm thu

- [ ] Yêu cầu đã phân loại rõ: xử lý hiện tại, tái dựng nghiệp vụ hay mở lại bản đã công bố.
- [ ] Ngày nghiệp vụ, cutoff và múi giờ được định nghĩa, không dùng một nhãn ngày cho nhiều ý nghĩa ngầm.
- [ ] Bản gốc và bản điều chỉnh có định danh riêng; đọc lại bản gốc không bị thay đổi bởi lần nạp mới.
- [ ] Khóa item, mức dữ liệu và đơn vị được chốt; số tổng khớp tổng item không trùng cùng cutoff.
- [ ] Bộ thử sự kiện đến muộn có cầu nối số và truy được các dòng gây chênh lệch.
- [ ] Gửi lại cùng sự kiện không tạo thêm nghĩa vụ hoặc trừ số lượng lần thứ hai.
- [ ] Quy tắc gán vùng lịch sử hay hiện tại có nhãn; chỉ đổi cơ cấu không làm thay đổi tổng.
- [ ] Phân biệt rõ số 0, không có lịch sử và lần chốt chưa hoàn chỉnh; không sao chép trạng thái hôm nay thành dữ liệu quá khứ.
- [ ] Quyền xem và truy nguồn được thử trên cả sản phẩm hiện tại và lịch sử, không để lịch sử mở rộng phạm vi trái phép.
- [ ] Khả năng nguồn, phiên bản SAP, thời hạn lưu và giới hạn tái dựng đã được kiểm chứng, không suy từ tên công cụ hoặc chữ “delta”.

Trước khi chấp nhận phương án, dùng các câu hỏi sau để rà lại hợp đồng với người dùng:

- “Tại thời điểm đó” đang nói về ngày nghiệp vụ, lúc hệ thống biết hay phiên bản đã công bố?
- Nếu ngày mai nhập bổ sung một chứng từ thuộc hôm qua, số nào được đổi và số nào phải giữ?
- Nếu khách hàng chuyển vùng, báo cáo quá khứ phải theo vùng cũ hay vùng mới?
- Dữ liệu được giữ đủ để chứng minh câu trả lời hay chỉ đang có trạng thái mới nhất?
- Có thể giải thích chênh lệch bằng tập item và biến động cụ thể, hay chỉ nói “dữ liệu đã refresh”?

Một phương án tốt không nhất thiết lưu mọi thay đổi ở mọi nơi. Nó giữ đúng những gì cần để trả lời và chứng minh các câu hỏi đã cam kết, với thời hạn lưu giữ, quyền truy cập và chi phí vận hành được thống nhất.

Các thiết kế snapshot, dữ liệu backlog và quy tắc cutoff trong bài là ví dụ học tập được xây để phân biệt yêu cầu; không phải cấu hình mặc định hoặc cam kết chức năng cho mọi hệ thống SAP. Khi triển khai, đối chiếu tài liệu đúng sản phẩm, phiên bản và khả năng nguồn thực tế.

## 14. Tài liệu tham khảo

1. [SAP Learning — Describing SAP S/4HANA embedded analytics](https://learning.sap.com/courses/analytics-with-sap-solutions/describing-sap-s-4hana-embedded-analytics_a41e48ea-c96c-4149-80d1-2aac9f092d1f): vai trò phân tích vận hành trên dữ liệu đang có và lớp VDM.
2. [SAP Learning — Identifying Key Aspects of SAP S/4HANA embedded analytics](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identifying-key-aspects-of-sap-s-4hana-embedded-analytics_a95b03dd-ddc6-4845-a062-acb117cd13be): các mục đích sử dụng CDS và sự phụ thuộc vào định nghĩa view.
3. [SAP Learning — Identify Tracking History Scenarios](https://learning.sap.com/courses/implementing-modeling-scenarios-in-sap-bw-4hana/identify-tracking-history-scenarios): lựa chọn góc nhìn lịch sử, hiện tại và theo ngày tham chiếu cho master data.
4. [SAP Help — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): dimension và mô hình phụ thuộc thời gian trong Datasphere.
