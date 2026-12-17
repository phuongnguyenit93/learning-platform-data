# Xuất biên bản đối soát có nguồn, đích và thời điểm kiểm tra

> **Trọng tâm bài học:** Xuất một hồ sơ đối soát mà người có quyền có thể lần lại từ quyết định đến nguồn, đích, phiên bản dữ liệu và thời điểm kiểm tra. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng đã quan sát; tổng ròng khớp không thay được kiểm tra từng công ty, khóa dòng, quyền và tệp thực nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập biên bản nhận diện rõ nguồn, đích, phạm vi và những mốc thời gian khác nhau.
- Xuất bảng kết quả, danh sách ngoại lệ và chỉ mục bằng chứng mà không làm mất dấu âm, khóa dòng hoặc đơn vị.
- Phân biệt lượt nạp thành công về kỹ thuật với số liệu đủ điều kiện phát hành về nghiệp vụ.
- Chứng minh vì sao tổng khớp chưa đủ, bằng ca DT-06 có sai lệch bù trừ giữa hai công ty.
- Tạo bản giao nhận đúng đối tượng, không để tệp xuất làm lộ dữ liệu ngoài quyền.
- Ghi trung thực phần đã kiểm tra trên dữ liệu học tập và phần chưa thử trên hệ thống SAP thực tế.

Một biên bản đối soát không chỉ là ảnh chụp hai ô tổng bằng nhau. Nó phải cho người có quyền kiểm tra biết **đã so cái gì, giữa hai phiên bản dữ liệu nào, tại mốc nào, bằng quy tắc nào và còn điều gì chưa được xác nhận**. Tệp xuất đẹp nhưng không trả lời được các câu hỏi đó chưa phải bằng chứng đủ để công bố lại báo cáo.

Trong SAP Data Analytics, số liệu có thể đi từ chứng từ SAP qua nguồn CDS được phép khai thác, tầng nạp và mô hình SAP Datasphere hoặc SAP BW/4HANA, rồi đến SAP Analytics Cloud (SAC). Nếu sử dụng sản phẩm dữ liệu của SAP Business Data Cloud, cần nhận diện thêm sản phẩm và phiên bản cung cấp thực tế. Bài này tập trung vào **đóng gói kết quả kiểm chứng để bàn giao**, không giả định mọi kiến trúc đều đi qua tất cả các sản phẩm ấy.

> Các tên trường, mẫu trạng thái và cấu trúc biên bản trong bài là quy ước thiết kế phục vụ học tập, không phải một định dạng biên bản chuẩn có sẵn của SAP. Các số trong DT-06 là dữ liệu đề bài. Không có lượt nạp, phép thử quyền, chữ ký hay lần xuất tệp SAP thực tế nào được thực hiện chỉ bằng việc đọc bài này.

## 1. Biên bản phải bảo vệ được kết luận nào?

### 1.1. Ba lớp kết luận cần tách biệt

| Lớp | Câu hỏi được trả lời | Không được suy ra chỉ từ lớp này |
|---|---|---|
| Thực thi | Tác vụ/request nào đã chạy, dừng hoặc lỗi? | Dữ liệu đúng theo công ty, dấu và khóa |
| Đối soát | Nguồn và đích cùng phạm vi có khớp số dòng, khóa và giá trị không? | Người dùng cuối thấy đúng phạm vi quyền |
| Phát hành | Đủ kiểm chứng, đủ bằng chứng, đúng người phê duyệt và đúng đối tượng nhận chưa? | Mọi kỳ và mọi kết nối khác cũng đều đúng |

Ví dụ, tác vụ có trạng thái hoàn thành nhưng quy tắc lọc đã bỏ toàn bộ số âm thì tác vụ vẫn có thể hoàn thành công việc được cấu hình sai. Ngược lại, một replication flow liên tục không nhất thiết có thời điểm kết thúc cho toàn bộ vòng đời. Biên bản cần chốt **phạm vi dữ liệu được kiểm tra**, không biến tên trạng thái thành một bảo đảm chung về độ đúng.

### 1.2. Một hợp đồng đối soát tối thiểu

Trước khi xuất, người phân tích phải có câu trả lời có thể kiểm chứng cho sáu nhóm thông tin:

1. **Định danh:** báo cáo nào, phiên bản nào, nguồn nào, đích nào, môi trường nào.
2. **Phạm vi:** hệ thống, công ty, sổ, kỳ, loại ngày, trạng thái chứng từ, tiền tệ và đơn vị.
3. **Phép đo:** khóa dòng, cách cộng dấu, quy tắc bản đảo, cách kiểm trùng, độ chính xác và ngưỡng chấp nhận.
4. **Thời gian:** dữ liệu đến đâu, đọc nguồn lúc nào, đích ở phiên bản nào, truy vấn kiểm tra lúc nào, xuất lúc nào.
5. **Bằng chứng:** truy vấn và quy tắc phiên bản nào; liên kết đến nhật ký, tập dữ liệu và phép thử quyền nào.
6. **Quyết định:** đạt hay chưa đạt trong phạm vi nào, ngoại lệ nào còn mở, ai xác nhận và khi nào.

Các ô chưa có bằng chứng phải được đánh dấu chưa xác nhận. Không điền một tên CDS hoặc mã request “có vẻ đúng” để hoàn thành mẫu. Nếu thiếu định danh nguồn thực tế, có thể hoàn thành bài tính trên bộ mẫu, nhưng chưa được ghi rằng đã đối soát nguồn SAP vận hành.

### 1.3. Chốt quy ước trước khi nhìn kết quả

Trong bài này:

```text
Sai lệch giá trị = Giá trị đích - Giá trị nguồn
Sai lệch số dòng = Số dòng đích - Số dòng nguồn
Ngưỡng chấp nhận DT-06 = 0 cho số dòng, khóa và giá trị có dấu
Tổng âm = tổng các giá trị nhỏ hơn 0, giữ nguyên dấu âm
Tổng ròng = tổng dương + tổng âm
```

Ngưỡng bằng 0 phù hợp với bộ mẫu không có thuế, tỷ giá hoặc sai số làm tròn. Không mang ngưỡng này sang một báo cáo có quy tắc tiền tệ khác nếu chưa được chủ nghiệp vụ phê duyệt. Không tự nới ngưỡng sau khi phát hiện lệch để biến kết quả thành đạt.

## 2. Ghi rõ nguồn và đích, không chỉ ghi tên màn hình

### 2.1. Định danh nguồn đủ để người khác tìm lại

“Báo cáo doanh thu SAP” là mô tả nghiệp vụ, chưa phải định danh kỹ thuật. Một mục nguồn nên chứa:

| Trường thông tin | Nội dung cần ghi khi làm thực tế | Điều dễ nhầm |
|---|---|---|
| Hệ thống và môi trường | Hệ thống nguồn, production/test và phạm vi tổ chức | Đối chiếu nguồn test với đích production |
| Sản phẩm/edition/release | Phiên bản SAP liên quan đến đối tượng được dùng | Cho rằng hướng dẫn của edition khác áp dụng nguyên vẹn |
| Đối tượng nguồn | Tên kỹ thuật CDS/interface/query được phép, không chỉ nhãn tiếng Việt | Hai đối tượng cùng nhãn nhưng khác ngữ nghĩa |
| Cách đọc | Giao diện được hỗ trợ, full/delta theo cấu hình thực | Suy delta chỉ từ giờ ghi sổ trong bảng mẫu |
| Bộ chọn | Điều kiện lọc, tham số và giá trị, kể cả giá trị mặc định | Bỏ qua bộ lọc ẩn trên công ty hoặc sổ |
| Tập dữ liệu làm chuẩn | Mã hoặc phiên bản bằng chứng, thời điểm chốt và người trích xuất | Dùng một truy vấn nguồn mới thay cho bản đã ký |
| Phiên bản ngữ nghĩa | Công thức chỉ tiêu, quy ước bản đảo, ánh xạ trường | Cùng số tiền nhưng khác ngày hoặc loại tiền |

S1 trong DT-06 chỉ là định danh hệ thống của bộ mẫu. Đề không cung cấp tên CDS, edition, endpoint hay release. Các mục ấy phải để “chưa cung cấp trong bộ mẫu”, không tự gán một view SAP cụ thể.

### 2.2. Đích không luôn là một bảng vật lý

Đích có thể là bảng đã nạp, dữ liệu đã kích hoạt trong đối tượng BW, view/mô hình phân tích, hoặc phiên bản dữ liệu dùng bởi SAC. Cần chỉ rõ **đích của phép so** và **đường tiêu thụ của người dùng**.

Ví dụ về cách ghi, chỉ là mẫu điền:

```text
Đích kiểm tra: <tenant/môi trường>/<space hoặc đối tượng BW>/<tên kỹ thuật>
Phiên bản khả dụng cho báo cáo: <phiên bản triển khai/activation/request đã xác minh>
Đường tiêu thụ: <mô hình/query> -> <kết nối thực> -> <story/bộ lọc>
Đối tượng xuất: <bảng hoặc truy vấn cụ thể và cấu hình xuất>
Tài khoản kiểm tra: <định danh được phép lưu>, vai trò/phạm vi: <vai trò và công ty được phép>
```

Nếu chỉ kiểm tra tầng staging, kết luận phải nói “staging khớp trong phạm vi…”. Không ghi “báo cáo SAC đã đúng” khi chưa kiểm tra mô hình, bộ lọc và kết nối mà người dùng thực sự mở. Nếu dùng kết nối live, dữ liệu đọc có thể thay đổi giữa hai lần truy vấn; tên story không tự nhận diện một ảnh chụp dữ liệu bất biến.

### 2.3. Bằng chứng theo từng ngăn xếp SAP

Chọn nhánh phù hợp với kiến trúc đang có, không tạo thêm một tầng chỉ để đủ mẫu:

- **SAP Datasphere:** tham chiếu flow/task và đúng lần chạy trong Data Integration Monitor. Màn hình chi tiết lượt chạy có thông điệp và thông tin theo loại flow; không chỉ chụp hàng “lần chạy cuối”. Tài liệu còn nêu một số metric có thể chưa sẵn sàng, không có cho lượt lịch sử, hoặc không hiện số dòng khi tối ưu hóa flow. Vì vậy phải lưu bằng chứng kịp thời và đánh dấu phần không thu được, không suy số dòng bằng 0. [SAP: Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html).
- **SAP BW/4HANA:** gắn biên bản với DTP và request được sinh tại thời gian chạy. Monitor cho phép xem thông tin đầu request, trạng thái và thông điệp của từng bước; tài liệu học SAP cũng mô tả số bản ghi và tổng thời gian chạy trong monitor. Lưu thêm bằng chứng dữ liệu khả dụng ở đích cần kiểm tra, thay vì chỉ lấy trạng thái request. [SAP Learning: Executing Data Transfer Processes and Exploring Master Data](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/executing-data-transfer-processes-and-exploring-master-data_d1833001-845f-4674-b94d-963b91ed62d0).
- **SAP Analytics Cloud:** tệp từ một bảng trong story là bằng chứng của một thao tác tiêu thụ/xuất cụ thể, không thay nhật ký nạp và không tự chứng minh nguồn chứng từ đã đủ. SAC có tùy chọn phạm vi xuất bảng CSV/XLSX như Point of view hoặc All; cần ghi tùy chọn thực tế, bộ lọc và kiểm tra tệp nhận được. “All” không được diễn giải là mọi dữ liệu của toàn hệ thống hoặc quyền vượt giới hạn người dùng. [SAP: Export Chart and Table Data from Stories](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ff5f1e052b5e400da990dad8408604da.html?locale=en-US).
- **Sản phẩm dữ liệu SAP Business Data Cloud:** nếu có trong tuyến dữ liệu thật, ghi nhà cung cấp, định danh sản phẩm, phiên bản hoặc mốc dữ liệu mà môi trường cho phép xác nhận, cùng đối tượng được cài đặt và mô hình tiêu thụ. Không thay các thông tin ấy bằng một nhãn chung “BDC”. Cơ chế bảo vệ nội dung thông minh trong Datasphere có dùng data access controls; vẫn phải kiểm tra phạm vi quyền ở tuyến thực tế. [SAP: Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST).

Không giả định mọi bộ đếm của monitor có cùng ngữ nghĩa với số khóa nghiệp vụ ở đích. Bộ đếm đọc, ghi, cập nhật, gói dữ liệu hoặc thay đổi delta có thể đo các việc khác nhau. Biên bản phải ghi tên metric và ý nghĩa đã xác nhận, rồi đối soát độc lập với mức hạt đã ký.

## 3. Tách các mốc thời gian để tránh ký nhầm dữ liệu

### 3.1. Bảy mốc nên có trong hồ sơ

| Mốc | Ý nghĩa | Có thể dùng thay mốc khác không? |
|---|---|---|
| Kỳ/ngày nghiệp vụ | Chọn chứng từ theo ngày hạch toán hoặc quy tắc được duyệt | Không thay bằng giờ xuất tệp |
| Mốc dữ liệu đối chiếu | Dữ liệu nguồn được yêu cầu đầy đủ đến đâu | Không suy từ giờ tác vụ kết thúc |
| Bắt đầu/kết thúc đọc nguồn | Khoảng quan sát hoặc trích xuất làm bằng chứng | Không tự bảo đảm ảnh chụp nhất quán |
| Đích khả dụng | Phiên bản/request đã áp dụng và khả dụng cho tuyến báo cáo | Không suy từ lúc một bước trung gian xong |
| Bắt đầu/kết thúc truy vấn kiểm tra | Thời gian phép đo nguồn/đích diễn ra | Không thay bằng giờ lưu biên bản |
| Thời điểm sinh tệp | Khi tạo gói kết quả hoặc tệp xuất | Không chứng minh dữ liệu mới đến thời điểm này |
| Xác nhận/công bố lại | Người có trách nhiệm ra quyết định và thời điểm quyết định | Không điền trước chỉ vì kế hoạch đã có |

Trong DT-06, mốc đối chiếu là **18:00 ngày 30/06/2026, múi giờ Việt Nam**. Có thể biểu diễn mốc đó là `2026-06-30T18:00:00+07:00`. Giờ kiểm tra, giờ chạy bù, thời lượng truy vấn và giờ công bố lại **không được cho sẵn**. Biên bản mẫu phải nói rõ chưa có các giờ quan sát này, không lấy 18:00 điền vào tất cả cột.

### 3.2. Vì sao tệp xuất mới chưa chắc chứa dữ liệu mới?

Một tệp được sinh hôm nay có thể lấy từ bản đích cũ, bộ nhớ đệm hoặc mô hình nhập dữ liệu chưa làm mới. Ngược lại, hai truy vấn live chạy sát nhau có thể đọc hai trạng thái khác nhau. Vì vậy:

1. Ghi mốc dữ liệu được kiểm chứng và định danh phiên bản đích.
2. Ghi cách giữ nguồn và đích tương thích trong thời gian kiểm tra.
3. Nếu hệ thống không cung cấp ảnh chụp nhất quán dùng được cho bài kiểm tra, mô tả hạn chế và áp dụng phương án được chủ dữ liệu chấp thuận, như một phạm vi đã đóng và bằng chứng trích xuất được kiểm soát.
4. Không gọi hai bộ lọc cùng tên là “cùng ảnh chụp” nếu chưa có căn cứ.
5. Nếu dữ liệu biến động làm phép so không còn cùng mốc, dừng kết luận đạt và tạo lần kiểm tra mới.

Đây là yêu cầu của thiết kế kiểm soát, không phải lời khẳng định rằng một nút xuất SAP bất kỳ tự tạo giao dịch snapshot chung cho mọi tầng.

### 3.3. Thời gian delta trong DT-06 chỉ là nhật ký thử

- L1 chốt đến hết 17:00.
- L2 đọc sau 17:00 đến hết 17:30.
- L3 đọc sau 17:30 đến hết 18:00.

Khoảng thử này giúp người học nhận ra lượt nào bị thiếu. Khi làm thực tế, biên bản cần tham chiếu request/token/watermark hoặc cơ chế nguồn được hỗ trợ và ý nghĩa đã kiểm chứng của nó. Không đổi con trỏ delta bằng tay, không reset queue hay lấy giờ ghi sổ làm con trỏ chỉ để tái tạo kết quả học tập. Các thao tác khôi phục phải theo nguồn, phiên bản và quy trình vận hành được phê duyệt.

## 4. Cấu trúc một gói biên bản có thể giao nhận

Một gói hoàn chỉnh nên tách phần dễ đọc, phần đối chiếu được và phần bằng chứng nhạy cảm:

| Thành phần logic | Nội dung | Đối tượng nhận thông thường |
|---|---|---|
| Tóm tắt quyết định | Phạm vi, mốc, đạt/chưa đạt, ngoại lệ chặn phát hành | Người phê duyệt đúng phạm vi |
| Hợp đồng phép so | Nguồn, đích, khóa, bộ lọc, công thức, đơn vị, quy tắc | Người phân tích và kiểm soát |
| Bảng tổng hợp | Số dòng, khóa riêng biệt, tổng dương/âm/ròng theo công ty | Người có quyền trên các công ty đó |
| Chi tiết ngoại lệ | Khóa thiếu/thừa/trùng, giá trị hai phía và loại lỗi | Nhóm xử lý được cấp quyền |
| Bảng từng lượt | Lượt dự kiến, mã lượt thực, quy tắc, số dòng thực nạp, trạng thái | Vận hành và người xác nhận |
| Ma trận quyền | Tài khoản thử, phạm vi mong đợi, kết quả từng thao tác | Nhóm nghiệm thu quyền |
| Chỉ mục bằng chứng | Mã bằng chứng, vị trí có kiểm soát, phiên bản, hash nếu có | Người được phép truy cập bằng chứng |
| Biên nhận/phê duyệt | Vai trò, tên người xác nhận, thời điểm và quyết định | Chủ nghiệp vụ và bên nhận |

Tên tệp gợi ý có thể theo cấu trúc `doanh-thu_DT-06_<pham-vi>_<lan-kiem-tra>_<phien-ban>`. Đây là quy ước đặt tên của nhóm, không phải mã lượt chạy SAP. Không dùng một tệp tên `final.xlsx` rồi ghi đè mỗi lần sửa.

### 4.1. Trạng thái kiểm tra và trạng thái phát hành

Dùng hai trục riêng:

| Trạng thái phép thử đề xuất | Cách dùng |
|---|---|
| `PASS` | Có bằng chứng quan sát đáp ứng tiêu chí đã chốt |
| `FAIL` | Có bằng chứng vi phạm ít nhất một tiêu chí |
| `NOT_TESTED` | Chưa thực hiện phép thử hoặc chưa có kết quả |
| `BLOCKED` | Không thực hiện được vì một điều kiện cụ thể chưa đáp ứng |
| `NOT_APPLICABLE` | Không thuộc phạm vi, có lý do được chấp thuận |

Trạng thái phát hành có thể là `HOLD`, `READY_FOR_APPROVAL`, `APPROVED` hoặc `SUPERSEDED` theo quy trình nội bộ. Các nhãn này do bài đề xuất, không phải nhãn kỹ thuật đồng nhất của SAP. `PASS` về phép cộng trên dữ liệu mẫu không tự chuyển thành `APPROVED` cho báo cáo thật. Một lỗi số liệu đã xác định phải giữ `FAIL`, kể cả phép thử quyền đồng thời đang `BLOCKED`.

### 4.2. Chỉ mục bằng chứng cần trỏ đúng phiên bản

Mỗi dòng bằng chứng nên có mục đích, người tạo, thời gian quan sát thực, phạm vi, quyền truy cập và liên kết ổn định đến bản được lưu. Nếu dùng SHA-256 cho tệp:

- Tính trên **đúng byte của bản cuối đã lưu**, không tính trên một bản nháp trước khi xuất.
- Ghi thuật toán và encoding/định dạng cần thiết để tái kiểm.
- Đưa hash vào manifest hoặc sổ giao nhận được kiểm soát; không đặt yêu cầu vòng tròn rằng tệp phải chứa hash của chính nó.
- Tách danh tính người xác nhận khỏi checksum. Hash khớp chỉ giúp phát hiện nội dung thay đổi so với giá trị đã ghi, không tự chứng minh nguồn đúng hoặc người ký có thẩm quyền.
- Nếu một tệp bị sửa, tạo phiên bản mới, tính hash mới và liên kết đến bản thay thế. Không sửa âm thầm bằng chứng đã được ký.

Không ghi mật khẩu, token, cookie, chuỗi kết nối có bí mật hoặc dữ liệu không cần thiết vào manifest. Liên kết bằng chứng phải có quyền thích hợp; việc “có link” không có nghĩa mọi người nhận đều được phép đọc.

## 5. Tình huống thực hành DT-06

### 5.1. Đề bài và nguồn kiểm soát

Bạn cần chuẩn bị biên bản đối soát doanh thu kỳ **06/2026**, sổ **0L**, hệ thống **S1**, múi giờ Việt Nam, đơn vị **triệu đồng**. Tất cả dòng đã ghi sổ, cùng loại tiền **VND**, không có thuế hoặc chuyển đổi tỷ giá. Chỉ tiêu là tổng giá trị có dấu của các dòng doanh thu theo **ngày hạch toán**. Dấu âm của bản đảo đã nằm trong số tiền.

Khóa dòng gồm **hệ thống S1, mã công ty, năm tài chính 2026, số chứng từ và dòng**. Đối với phạm vi này, không dùng riêng số chứng từ làm khóa toàn cục. Không lọc bỏ riêng hóa đơn gốc khi đã cộng cả hai dòng gốc và đảo.

| Công ty | Chứng từ/dòng | Giờ ghi sổ ngày 30/06 | Tham chiếu | Giá trị có dấu | Lượt dự kiến |
|---|---|---|---|---:|---|
| A | 61001/10 | 16:20 | INV-A | +120 | L1 |
| A | 61002/10 | 17:15 | Đảo INV-A | −120 | L2 |
| B | 62001/10 | 17:40 | INV-B | +75 | L3 |
| B | 62002/10 | 17:50 | INV-B2 | +45 | L3 |

L2 loại nhầm dòng đảo vì quy tắc lọc dấu âm. L3 bị bỏ qua khi tác vụ dừng. Trước sửa, đích chỉ có **61001/10**. Mốc đối chiếu là **18:00 ngày 30/06/2026**. Giữ nhật ký từng lượt, phiên bản quy tắc và số dòng thực nạp; thời gian chi tiết của các lượt là các khoảng thử ở mục 3.3, không thay cơ chế delta thực.

Các yêu cầu sau sửa:

- Sửa điều kiện loại số âm và khôi phục L2, L3 theo cơ chế nguồn hỗ trợ.
- Nạp đúng ba dòng thiếu. Nếu chỉ sửa L2 thì tổng tạm thời bằng 0, chưa được phát hành.
- Sau L3 có bốn khóa riêng biệt, tổng dương 240, tổng âm −120, tổng ròng 120.
- Chạy lại cùng phạm vi phải giữ nguyên bốn dòng và từng số dư. Kiểm tra phép nối bản đảo với hóa đơn gốc không làm nhân dòng.
- Chỉ cập nhật mốc hoàn tất sau khi kiểm chứng đủ từng lượt.

### 5.2. Yêu cầu quyền cần phản ánh trong biên bản

| Tài khoản mẫu | Phạm vi sau sửa phải quan sát được | Điều không được suy ra |
|---|---|---|
| U-A | Hai dòng A, tổng 0 | Tổng 0 nghĩa là không có dữ liệu |
| U-B | Hai dòng B, tổng 120 | Tổng 120 chứng minh đã thấy A |
| U-AB | Bốn dòng A và B, tổng 120 | Kết quả này thay thế kiểm thử U-A/U-B |
| U-0 | Không được xem chi tiết hoặc tổng hợp | Có thể trả tổng toàn hệ thống vì không lộ dòng |

Trước sửa, U-B không có dòng dữ liệu. Sau sửa, U-A có hai dòng bù trừ cho tổng 0. Biên bản phải phân biệt hai hiện tượng này bằng số dòng và phép truy ngược, không chỉ chụp ô số tổng. Cách trình bày từ chối truy cập của U-0 tùy tuyến thực tế, nhưng tuyệt đối không được làm lộ tổng hoặc chi tiết ngoài quyền.

Phải thử số tổng, truy ngược, bộ lọc và xuất tệp trên **kết nối thực tế**. Không dùng kết quả của tài khoản quản trị để ký thay quyền người dùng. Từ báo cáo phải lần theo được bộ lọc, mô hình, nguồn CDS được phép dùng, khóa chứng từ và nhật ký nạp.

### 5.3. Sản phẩm người học phải bàn giao

Hãy chuẩn bị một bản trước sửa và một bản sau nạp bù, có:

1. Tóm tắt quyết định và mốc dữ liệu.
2. Phạm vi nguồn/đích, quy tắc và các mục thực tế chưa được cung cấp.
3. Bảng theo công ty, bảng dấu và bảng khóa ngoại lệ.
4. Lịch sử L1, L2, L3, liên kết lần kiểm tra lại và kế hoạch chạy lại cùng phạm vi.
5. Ma trận quyền có kết quả kỳ vọng, tách khỏi kết quả quan sát chưa có.
6. Danh mục tệp/bằng chứng và nơi chờ người có trách nhiệm xác nhận.

**Dừng tại đây nếu đang tự làm bài.** Phần tự đối chiếu số liệu và mẫu kết luận nằm ở mục 8; không lấy đáp án làm bằng chứng rằng hệ thống SAP đã chạy đúng.

## 6. Quy trình lập và xuất biên bản

Sơ đồ dưới đây là luồng kiểm soát đề xuất của nhóm, không phải một workflow SAP được cài sẵn. Nhánh không đủ điều kiện phải giữ hồ sơ và lý do, không được bỏ qua kiểm tra để đến bước xuất.

```mermaid
flowchart TD
    A["Chốt phạm vi, công thức và mốc dữ liệu"] --> B["Nhận diện bản nguồn, bản đích và nhật ký từng lượt"]
    B --> C["So khóa, số dòng, dấu và giá trị theo công ty"]
    C --> D{"Dữ liệu và bằng chứng cùng mốc đạt?"}
    D -->|"Không"| H["HOLD: lưu ngoại lệ và yêu cầu kiểm tra lại"]
    H --> B
    D -->|"Có"| E["Thử quyền trên kết nối tiêu thụ thực tế"]
    E --> F{"Quyền đạt và người nhận đúng phạm vi?"}
    F -->|"Không hoặc chưa thử"| H
    F -->|"Có"| G["Xuất bản theo người nhận và mở lại tệp"]
    G --> I{"Tệp, manifest và bằng chứng nhất quán?"}
    I -->|"Không"| H
    I -->|"Có"| J["Lưu phiên bản và trình người có thẩm quyền phê duyệt"]
```

### Bước 1: Khóa phạm vi kết luận

Viết một câu đủ cụ thể: “Đối soát giá trị có dấu của dòng doanh thu theo ngày hạch toán, hệ thống S1, A/B, sổ 0L, kỳ 06/2026, mốc 18:00 ngày 30/06/2026, VND, triệu đồng”. Đính kèm bộ chọn chi tiết được nghiệp vụ ký. Không tự đổi thành kỳ hóa đơn hoặc kỳ nghiệm thu của một bài khác.

Kiểm tra cùng công thức ở nguồn, tầng mô hình và bảng xuất. Nếu một tầng đã nhận dấu âm còn tầng khác nhân dấu lần nữa, phải giải quyết trước khi ký kết quả. Các nhánh chưa có metadata SAP thật chỉ được đánh giá trên bộ mẫu.

### Bước 2: Nhận diện hai bản dữ liệu đang so

Ghi định danh nguồn và đích ở mức người khác có thể tìm lại. Lưu bản phạm vi và truy vấn đã dùng. Nếu truy vấn nguồn và đích chạy không đồng thời, ghi khoảng thời gian và cơ chế bảo đảm cùng mốc; nếu chưa có thì đánh dấu điều kiện chưa đáp ứng.

Đích “trước sửa”, “sau L2” và “sau L3” là ba trạng thái khác nhau. Không trộn bảng số của trước sửa với nhật ký của sau sửa trong một bản biên bản không có phân cột phiên bản.

### Bước 3: Thu nhật ký kỹ thuật trước khi mất dấu

Ghi task/flow/request thực tế, giờ bắt đầu/kết thúc quan sát được, trạng thái và thông điệp liên quan. Lưu phiên bản quy tắc gây loại số âm và phiên bản đã sửa. Tách số dòng dự kiến với số dòng đọc/ghi/khả dụng đã quan sát.

Đối với DT-06, “L2 dự kiến một dòng” không phải “L2 thực nạp một dòng”: lượt lỗi đã loại dòng đó. “L3 dự kiến hai dòng” không phải “đã đọc hai dòng”: lượt bị bỏ qua. Ghi không chạy/bị bỏ qua theo nhật ký, không tự tạo một mã request giả cho L3.

### Bước 4: Tạo các bảng kiểm chứng trước khi làm đẹp

Tối thiểu gồm:

- Số dòng vật lý và số khóa riêng biệt ở từng phía.
- Khóa thiếu, khóa thừa, khóa trùng và khóa cùng tồn tại nhưng khác giá trị.
- Tổng dương, tổng âm, tổng ròng theo công ty và toàn phạm vi.
- Sai lệch theo quy ước đích trừ nguồn.
- Kiểm tra số dòng trước/sau các phép nối cần thiết.
- Kết quả chạy lại cùng phạm vi, nếu đã thực hiện.

Nếu khóa trùng, không dùng `DISTINCT` để giấu lỗi rồi đối soát trên kết quả đã làm sạch mà không ghi nhận. Bảng đối soát nghiệp vụ có thể dùng mức hạt đã thống nhất, nhưng bằng chứng lỗi vật lý và lý do xử lý phải còn nguyên.

### Bước 5: Tách lỗi dữ liệu khỏi giới hạn quan sát

Ví dụ trước sửa có đủ dữ kiện để kết luận **FAIL** vì thiếu ba khóa, dù môi trường bài học chưa cho chạy thử quyền SAP. Ghi phép thử số liệu trên fixture là FAIL và phép thử quyền thực là NOT_TESTED. Không biến tất cả thành “chưa biết” để làm mất lỗi đã rõ.

Ngược lại, sau nạp bù giả định có đủ bốn dòng đúng, bài tính có thể PASS nhưng kết luận phát hành thật vẫn HOLD khi chưa xác minh kết nối, quyền và người ký. Mỗi kết luận phải đi cùng phạm vi bằng chứng của nó.

### Bước 6: Chọn người nhận trước khi chọn tệp

Xác định bản đầy đủ cho nhóm đối soát có quyền A/B và bản theo công ty cho U-A hoặc U-B. Chỉ xuất dữ liệu cần thiết. Nếu người nhận không có quyền xem khóa chứng từ nguồn, dùng chỉ mục bằng chứng hạn chế quyền thay vì đính toàn bộ dữ liệu thô.

Không gửi một workbook đầy đủ rồi chỉ ẩn sheet A để tạo bản dành cho B. Sheet ẩn, bộ lọc hiển thị, pivot cache hoặc dữ liệu nhúng còn lại vẫn có thể làm lộ dữ liệu. Cách an toàn là tạo đầu ra riêng từ phạm vi được phép và kiểm tra lại toàn bộ nội dung của đầu ra đó.

### Bước 7: Xuất và kiểm tra chính tệp nhận được

Ghi đối tượng xuất, tài khoản, bộ lọc, tùy chọn phạm vi và định dạng. Mở lại bản đã lưu để kiểm tra dấu, số dòng, đơn vị, độ chính xác, Unicode, khóa dòng và trang cuối. Không nghiệm thu bằng preview trước khi bấm xuất.

Với tệp lớn, kiểm tra toàn bộ số dòng và tổng kiểm soát bằng phương pháp phù hợp, không chỉ nhìn mười dòng đầu. Nếu đường xuất có giới hạn, nêu rõ và dùng phương thức được môi trường hỗ trợ cho toàn phạm vi. Không cắt tệp nhưng giữ tiêu đề “toàn bộ”.

### Bước 8: Gắn bằng chứng, ngoại lệ và xác nhận

Ghi mã bằng chứng và quyền truy cập cho từng kết luận. Ngoại lệ cần có khóa/phạm vi, giá trị hai phía, mức ảnh hưởng, người xử lý, cách kiểm tra lại và trạng thái. Chỉ ghi người đã thực sự xác nhận; không xem tên nhóm trong phân công là chữ ký hoàn tất.

Chủ nghiệp vụ xác nhận công thức và số đúng theo công ty. Nhóm phát triển bàn giao khóa dòng và quy ước bản đảo. Nhóm phân tích lưu phép đối soát và thử quyền. Vận hành ghi lúc dừng, chạy bù, lịch kế tiếp và công bố lại. Các vai trò này cùng tạo hồ sơ, không phải tất cả đều phải được cấp quyền quản trị dữ liệu.

### Bước 9: Phát hành phiên bản, không xóa lịch sử sai

Bản trước sửa vẫn là bằng chứng giải thích sự cố. Bản sau sửa tham chiếu bản trước và ba dòng được nạp bù. Khi đủ điều kiện mới đề nghị phê duyệt. Chỉ cập nhật mốc hoàn tất sau khi kiểm chứng đủ L2 và L3; không để mốc chạy trước dữ liệu đã xác minh.

Nếu phát hiện bản xuất sai phạm vi sau khi giao nhận, dừng phân phối, thông báo bên có trách nhiệm theo quy trình và tạo bản thay thế có lý do. Không chỉ đổi nội dung dưới cùng đường dẫn rồi nói “bản cũ cũng đúng”.

## 7. Cách tạo bảng kiểm soát mà không che sai lệch

### 7.1. Thứ tự kiểm tra đề xuất

```text
1. Kiểm tra phạm vi và phiên bản nguồn/đích.
2. Kiểm tra khóa bắt buộc không rỗng và số lần xuất hiện của khóa ở từng phía.
3. Đối chiếu tập khóa: thiếu, thừa, cùng có.
4. Với khóa cùng có và duy nhất: so giá trị có dấu và thuộc tính nghiệp vụ cần thiết.
5. Tổng hợp theo công ty, dấu và toàn phạm vi.
6. Kiểm tra tuyến mô hình/báo cáo không nhân dòng hoặc đổi công thức.
7. Xuất theo đối tượng nhận; mở lại tệp và đối chiếu với kết quả đã chốt.
8. Kết nối các kết quả với nhật ký, phép thử quyền và xác nhận.
```

Kiểm tra khóa duy nhất trước khi nối chi tiết hai phía. Nếu nguồn hoặc đích trùng khóa, một phép nối nhiều-nhiều có thể nhân dòng và làm sai cả bảng ngoại lệ. Khi đó phải ghi lỗi trùng riêng, không cộng kết quả nối như thể nó vẫn ở mức hạt dòng chứng từ.

### 7.2. Mã giả cho đối chiếu khóa

Đoạn sau là **mã giả**, không phải SQL SAP chạy trực tiếp và không cập nhật dữ liệu:

```text
KEY = (source_system, company_code, fiscal_year, document_number, item_number)

assert mandatory_scope_is_equal(source_contract, target_contract)
source_duplicates = keys_with_count_greater_than_one(source_rows, KEY)
target_duplicates = keys_with_count_greater_than_one(target_rows, KEY)

if source_duplicates or target_duplicates:
    record_test("unique_key", "FAIL", duplicate_evidence)
    do_not_run_unqualified_one_to_one_join()
else:
    for key in union(keys(source_rows), keys(target_rows)):
        s_present = contains(source_rows, key)
        t_present = contains(target_rows, key)
        s_amount = value_if_present(source_rows, key)
        t_amount = value_if_present(target_rows, key)

        if s_present and not t_present:
            record_exception(key, "MISSING_TARGET", s_amount, null)
        elif t_present and not s_present:
            record_exception(key, "EXTRA_TARGET", null, t_amount)
        elif t_amount != s_amount:
            record_exception(key, "VALUE_MISMATCH", s_amount, t_amount)

        comparison_delta = (t_amount if t_present else 0) - \
                           (s_amount if s_present else 0)
        record_comparison(key, s_present, t_present, comparison_delta)
```

Số 0 dùng cho phép tính sai lệch khi một phía vắng mặt chỉ là **quy ước số học của bảng so**. Nó không được xóa cờ vắng mặt hay biến “không có dòng” thành một dòng có giá trị 0. Tương tự, giá trị `null` không được coi như số 0 nếu đó là lỗi thiếu trường của một dòng thật.

### 7.3. Kiểm soát tổng độc lập

Tạo các chỉ tiêu trên dữ liệu ở mức hạt đúng, trước và sau phép nối:

```text
physical_rows = số dòng quan sát được trong phạm vi
unique_keys   = số khóa dòng khác nhau
positive_sum  = tổng amount khi amount > 0
negative_sum  = tổng amount khi amount < 0, giữ dấu âm
net_sum       = tổng amount
check         = net_sum == positive_sum + negative_sum
```

Ở bộ mẫu sau sửa, cả `physical_rows` và `unique_keys` phải bằng 4. Chỉ tiêu tổng dương/âm giúp phát hiện một số lỗi mà tổng ròng che đi, nhưng cũng không thay kiểm tra từng khóa. Hai dòng B bị đổi từ 75/45 thành 65/55 vẫn giữ số dòng, tổng dương và tổng ròng như cũ, nhưng sai ở từng chứng từ.

## 8. Sản phẩm mẫu: biên bản DT-06 từ phát hiện đến bàn giao

Đầu vào là bốn dòng nguồn, một dòng đích trước sửa và các yêu cầu ở mục 5. Sản phẩm đầu-cuối bên dưới gồm kết luận trước sửa, trạng thái trung gian, kết quả sau nạp bù trên giấy, nhật ký kỳ vọng và bản bàn giao học tập; không giả làm một biên bản vận hành đã được ký.

### 8.1. Trước sửa: tổng ròng khớp nhưng phải giữ phát hành

| Phạm vi | Dòng nguồn | Dòng đích | Giá trị nguồn | Giá trị đích | Đích trừ nguồn | Kết luận dữ liệu mẫu |
|---|---:|---:|---:|---:|---:|---|
| A | 2 | 1 | 0 | 120 | +120 | FAIL |
| B | 2 | 0 | 120 | 0 | −120 | FAIL |
| Tổng | 4 | 1 | 120 | 120 | 0 | FAIL: ba khóa thiếu |

Đích của B là một tập rỗng trong bộ mẫu trước sửa; giá trị 0 ở bảng tổng hợp là tổng theo quy ước đối chiếu, không phải bằng chứng đã có hai dòng B trị giá 0. Hai sai lệch +120 và −120 triệt tiêu ở cấp tổng. Vì vậy một dòng “Nguồn 120, đích 120, chênh 0, đạt” là kết luận sai.

Bảng ngoại lệ trước sửa, phần đầu khóa `S1/<công ty>/2026` được ghi rõ để tránh hiểu nhầm khóa chỉ gồm hai thành phần cuối:

| Khóa đầy đủ | Nguồn | Đích thực có dòng? | Giá trị đích | Sai lệch số học | Ngoại lệ |
|---|---:|---|---:|---:|---|
| S1/A/2026/61002/10 | −120 | Không | Không có dòng | +120 | MISSING_TARGET, L2 bị loại dấu âm |
| S1/B/2026/62001/10 | +75 | Không | Không có dòng | −75 | MISSING_TARGET, L3 bị bỏ qua |
| S1/B/2026/62002/10 | +45 | Không | Không có dòng | −45 | MISSING_TARGET, L3 bị bỏ qua |

Kết luận có thể ghi:

> **HOLD, chưa đủ điều kiện công bố lại.** Trong dữ liệu mẫu DT-06 đến 18:00 ngày 30/06/2026, tổng ròng nguồn và đích đều 120 triệu đồng nhưng đích thiếu ba khóa. Công ty A lệch +120, B lệch −120 theo quy ước đích trừ nguồn. L2 đã bỏ dòng đảo và L3 bị bỏ qua. Cần khôi phục hai lượt theo cơ chế nguồn hỗ trợ rồi kiểm tra lại đủ khóa, dấu, từng công ty và quyền trên kết nối thực tế. Đây là kết luận trên dữ liệu học tập, không phải xác nhận đã chạy SAP.

### 8.2. Chỉ bổ sung L2: vẫn chưa được phát hành

Sau khi thêm đúng dòng `61002/10`, đích có hai dòng A: +120 và −120, tổng A bằng 0. Công ty B vẫn chưa có dòng, tổng đích toàn phạm vi bằng 0. So với nguồn tổng 120, sai lệch toàn phạm vi lúc này là **−120**.

| Trạng thái đích trong bộ mẫu | Dòng | Khóa riêng biệt | Tổng dương | Tổng âm | Tổng ròng | Quyết định |
|---|---:|---:|---:|---:|---:|---|
| Trước sửa | 1 | 1 | 120 | 0 | 120 | HOLD |
| Chỉ khôi phục L2 | 2 | 2 | 120 | −120 | 0 | HOLD, còn thiếu L3 |
| Khôi phục đủ L2 và L3 | 4 | 4 | 240 | −120 | 120 | Đủ số liệu mẫu, còn điều kiện thực tế |

Tổng đích thay đổi từ 120 xuống 0 sau một bước sửa không có nghĩa sửa sai. Đó là trạng thái trung gian đúng của A nhưng chưa đầy đủ của toàn phạm vi. Biên bản phải ghi trạng thái trung gian, tránh người nhận thấy tổng giảm rồi tự đảo ngược bản sửa dấu âm.

### 8.3. Sau khôi phục đủ ba dòng thiếu

| Phạm vi | Dòng nguồn | Giá trị nguồn | Đích trước sửa | Đích trừ nguồn trước sửa | Đích sau nạp bù | Dòng sau nạp bù |
|---|---:|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | +120 | 0 | 2 |
| B | 2 | 120 | 0 | −120 | 120 | 2 |
| Tổng | 4 | 120 | 120 | 0 | 120 | 4 |

Bảng dấu sau sửa:

| Phạm vi | Tổng dương | Tổng âm có dấu | Tổng ròng | Số khóa riêng biệt |
|---|---:|---:|---:|---:|
| A | 120 | −120 | 0 | 2 |
| B | 120 | 0 | 120 | 2 |
| Tổng | 240 | −120 | 120 | 4 |

Ba khóa thiếu đã được bổ sung, không có khóa thừa, bốn khóa duy nhất và giá trị từng khóa đúng là điều kiện tính toán của bộ mẫu. Trong nghiệm thu thực, phải quan sát kết quả chạy lại cùng phạm vi vẫn giữ bốn dòng và từng số dư, kiểm tra phép nối và hoàn thành ma trận quyền. Không suy “chạy lại sẽ không trùng” chỉ vì thiết kế nói có khóa.

### 8.4. Bảng từng lượt trong biên bản

| Lượt thử | Dữ liệu dự kiến của bộ mẫu | Tình trạng ban đầu theo đề | Dòng cần bổ sung đúng | Bằng chứng thực cần bổ sung khi chạy SAP |
|---|---|---|---:|---|
| L1 | 61001/10, +120 | Đã có ở đích | 0 | Mã lượt, quy tắc, số dòng thực, phiên bản đích |
| L2 | 61002/10, −120 | Bị loại do quy tắc lọc âm | 1 | Bản sửa quy tắc, lượt khôi phục, số dòng thực nạp |
| L3 | 62001/10 và 62002/10, +120 | Bị bỏ qua khi dừng | 2 | Bằng chứng khôi phục, đủ hai khóa, lịch kế tiếp |

Cột “dòng cần bổ sung đúng” là **kỳ vọng của ca học tập**, không phải metric đã tải xuống từ monitor. Thời điểm dừng, chạy bù, query duration và công bố lại phải lấy từ quan sát thực khi triển khai.

### 8.5. Kết luận sau sửa phải nêu cả phần chưa thử

Một câu kết luận trung thực trong bài tập là:

> Trên đích sau nạp bù của bộ mẫu, A có hai dòng và tổng 0, B có hai dòng và tổng 120; bốn khóa duy nhất, tổng dương 240, tổng âm −120, tổng ròng 120 triệu đồng. Kết quả tính toán đáp ứng tiêu chí số liệu DT-06. Chưa có bằng chứng chạy lại, thử quyền trên kết nối SAP thực tế, thời gian truy vấn và xác nhận nghiệp vụ/vận hành; trạng thái phát hành thực tế vẫn HOLD.

Khi làm thật, thay các mục chưa thử bằng kết quả quan sát kèm bằng chứng. Chỉ chuyển sang đề nghị phê duyệt khi mọi điều kiện cần thiết đều đạt; việc công bố lại còn phụ thuộc quyết định của người có thẩm quyền.

### 8.6. Bản bàn giao học tập đã điền đủ kết luận

| Thành phần biên bản | Nội dung bàn giao cho DT-06 |
|---|---|
| Loại hồ sơ và phiên bản | Bài tính trên fixture `doanh-thu`, bản đích `fixture-after-L3`; không phải tệp xuất từ SAP |
| Phạm vi đã chốt | S1, A/B, năm tài chính 2026, kỳ 06/2026, sổ 0L; dòng doanh thu đã ghi sổ theo ngày hạch toán; VND, triệu đồng |
| Mốc dữ liệu | 30/06/2026 18:00, múi giờ Việt Nam; không dùng làm giờ truy vấn, xuất hay ký |
| Nguồn và đích nhận diện được | Nguồn là bốn dòng đề bài ở mục 5.1; đích trước sửa chỉ có 61001/10; đích sau nạp bù là bốn dòng nguồn giữ nguyên khóa và dấu |
| Định danh vận hành còn thiếu | Tên CDS/interface được phép, môi trường, đối tượng đích, request và phiên bản khả dụng thực chưa được cung cấp; không xác nhận đã đối soát SAP |
| Quy tắc tính và kiểm tra | Khóa S1/công ty/2026/chứng từ/dòng; cộng giá trị có dấu, không bỏ riêng hóa đơn gốc; sai lệch = đích − nguồn; ngưỡng 0 |
| Kết quả trước sửa | FAIL: thiếu S1/A/2026/61002/10, S1/B/2026/62001/10, S1/B/2026/62002/10; A lệch +120, B lệch −120 dù tổng lệch 0 |
| Phương án và trạng thái trung gian | Sửa lọc số âm, khôi phục L2/L3 bằng cơ chế nguồn hỗ trợ; chỉ L2 cho hai dòng, tổng 0 và vẫn HOLD vì thiếu L3 |
| Kết quả tính sau đủ L2/L3 | PASS trên fixture: bốn dòng/bốn khóa, A=0, B=120, dương=240, âm=−120, ròng=120; đúng ba dòng cần bổ sung |
| Kiểm tra thực chưa có bằng chứng | Replay cùng phạm vi, join không nhân dòng, quyền từng tài khoản, mở lại tệp SAP, thời gian truy vấn: NOT_TESTED |
| Bộ hồ sơ liên kết trong bài | Bảng ngoại lệ 8.1, bảng dấu 8.3, bảng từng lượt 8.4, manifest mục 10, ca kiểm tra mục 11; đây không phải log hoặc tệp SAP đã xuất |
| Đối tượng nhận và giới hạn | Bản A/B chỉ dành cho người được phép cả A/B; bản A và B phải tạo riêng theo quyền; chưa có giao nhận hay hash tệp thực |
| Quyết định và trách nhiệm còn mở | Phát hành thực HOLD; nghiệp vụ chưa ký công thức/số đúng, phát triển chưa bàn giao bằng chứng kỹ thuật, phân tích chưa hoàn tất thử quyền, vận hành chưa xác nhận chạy bù/lịch kế tiếp/công bố lại |

Đầu ra này hoàn chỉnh cho nhiệm vụ **lập biên bản từ dữ kiện học tập**: người đọc biết kết quả nào tính được và vì sao chưa được công bố. Khi có runtime, mỗi bằng chứng thực được gắn vào đúng trường đang thiếu, kiểm lại các điều kiện rồi tạo phiên bản kế tiếp; không đổi chữ NOT_TESTED thành PASS chỉ vì đã điền hết biểu mẫu.

### 8.7. Vì sao thiết kế như vậy và xử lý ngoại lệ

1. **Chốt mức hạt trước khi tổng hợp:** khóa đủ năm thành phần giữ nguyên danh tính mỗi dòng; bảng công ty và bảng dấu phát hiện lệch bù trừ nhưng không thay so từng khóa. Nhờ vậy tổng 120 không che ba dòng thiếu hoặc biến thể 65/55.
2. **Tách kỳ vọng, quan sát và phê duyệt:** số sau L3 là phép tính trên fixture, trong khi replay/quyền/xuất thật còn NOT_TESTED. Hai trục kết quả và phát hành ngăn một biên bản đúng phép cộng bị dùng như giấy phép mở lại báo cáo.
3. **Tách mốc dữ liệu khỏi thời gian thực hiện:** mốc 18:00 mô tả phạm vi cần đủ, không chứng minh đích khả dụng hoặc người ký đã kiểm tra lúc đó. Giữ các giờ chưa có ở trạng thái chưa xác nhận giúp người nhận phát hiện khoảng trống bằng chứng.
4. **Thiết kế bản bàn giao theo quyền:** cùng tổng 120 không có nghĩa U-B được nhận bộ A/B. Tạo bản riêng và kiểm tra nội dung ẩn bảo vệ người nhận khỏi được chia sẻ vượt phạm vi.

**Nhánh ngoại lệ:** nếu đã khôi phục L2 nhưng L3 chưa chạy, giữ bản trung gian hai dòng/ròng 0, ghi rõ hai khóa B còn thiếu và HOLD. Nếu phép nối nhân đôi cặp A, dù ròng vẫn 120 cũng phải giữ FAIL, lưu lỗi sáu dòng vật lý/bốn khóa và sửa nguyên nhân trước khi tái kiểm. Nếu metric lịch sử không lấy được, không gán 0: ghi khoảng trống, yêu cầu bằng chứng thay thế được duyệt và giữ điều kiện phát hành chưa đủ.

## 9. Xuất tệp mà không làm sai hoặc lộ dữ liệu

### 9.1. Chọn định dạng theo mục đích

| Định dạng | Hữu ích cho | Cần kiểm tra sau xuất |
|---|---|---|
| CSV | Kiểm lại dòng, khóa, tổng bằng công cụ độc lập | UTF-8, dấu phân cách, dấu âm, decimal, số dòng, cột khóa là văn bản |
| XLSX | Người nghiệp vụ đọc bảng và đối chiếu nhiều phần | Sheet ẩn, công thức, liên kết ngoài, pivot cache, định dạng số/đơn vị |
| PDF | Đọc và lưu quyết định theo trang | Tiêu đề, phạm vi, ngắt trang, cột bị cắt, trang cuối, phụ lục và liên kết |
| Manifest có cấu trúc | Máy kiểm tra metadata, phiên bản và danh mục tệp | Kiểu dữ liệu, trường bắt buộc, null có nghĩa rõ ràng, trạng thái |

Đây là lựa chọn thiết kế đầu ra. Không phải mọi sản phẩm SAP, chart, table hay phiên bản đều cung cấp toàn bộ định dạng trên. Tài liệu SAC phân biệt chart và table: chart có CSV, còn table có các lựa chọn như CSV, Excel và PDF theo ngữ cảnh được hỗ trợ. Hãy kiểm tra đúng kiểu đối tượng và phiên bản, không viết hướng dẫn “chart nào cũng xuất XLSX”. [SAP: Export Chart and Table Data from Stories](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ff5f1e052b5e400da990dad8408604da.html?locale=en-US).

### 9.2. Quy tắc bảo toàn ngữ nghĩa trong tệp

- Ghi tiền tệ **VND** và đơn vị **triệu đồng** ở tiêu đề và metadata. Số 120 trong bộ mẫu là 120 triệu đồng; không đổi nhãn sang “đồng” nhưng giữ số.
- Giữ khóa chứng từ/dòng theo kiểu phù hợp để không mất số 0 đầu nếu dữ liệu thực có chúng. Không coi khóa là một đại lượng để tính toán.
- Giữ dấu âm của bản đảo. Không đổi −120 thành 120 rồi thêm một cột “đảo” nhưng vẫn dùng công thức cũ.
- Tránh nhầm dấu trừ Unicode với cách biểu diễn số mà công cụ nhập yêu cầu. Tệp máy đọc có thể dùng `-120`; bản trình bày có thể hiển thị `−120`, miễn giá trị sau đọc lại vẫn là âm.
- Chọn và ghi quy tắc decimal/dấu phân cách rõ ràng. Không để `1,200` bị hiểu lúc là một phẩy hai, lúc là một nghìn hai trăm.
- Tách dòng dữ liệu với dòng tổng. Khi kiểm số dòng, không đếm header, footer hay tổng phụ như khóa nghiệp vụ.
- Tách cột số gốc với cột trình bày nếu cần. Làm tròn trên màn hình không được che sai lệch ở mức tính toán.
- Với nội dung văn bản lấy từ bên ngoài, kiểm soát cách công cụ bảng tính diễn giải công thức. Không biến mã/tham chiếu chứng từ thành biểu thức thực thi ngoài ý muốn.

### 9.3. Quyền khi xuất và quyền trên tệp là hai lớp

Data access controls trong SAP Datasphere hỗ trợ bảo vệ theo dòng. SAP cũng cảnh báo cần lưu ý ngữ cảnh trong space khi đánh giá bảo vệ; không lấy khả năng xem của người xây dựng trong space làm bằng chứng cho người tiêu thụ ngoài space. Thử quyền ở đúng tuyến mà người dùng sẽ dùng. [SAP: Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html).

Sau khi một tệp tĩnh được tạo, thiết kế giao nhận phải kiểm soát chính tệp đó. Không mặc định rằng bộ lọc quyền live sẽ tự tiếp tục bảo vệ mọi bản CSV/PDF đã sao chép. Cần xác nhận người nhận, nơi lưu, quyền tải xuống, thời hạn lưu và cách xử lý bản thay thế theo chính sách tổ chức.

| Bản giao nhận DT-06 | Nội dung được phép về mặt dữ liệu mẫu | Kiểm tra bắt buộc |
|---|---|---|
| Bản A cho U-A | Hai dòng A, tổng 0; bằng chứng trong phạm vi A | Không có dòng, tổng riêng hoặc phụ lục B ngoài quyền |
| Bản B cho U-B | Hai dòng B, tổng 120; bằng chứng trong phạm vi B | Không có dòng A hoặc bằng chứng hạn chế quyền A |
| Bản A/B cho U-AB | Bốn dòng, tổng 120 | Người nhận thực có quyền cả A/B |
| Yêu cầu của U-0 | Không trả chi tiết hoặc tổng hợp | Không dùng tổng 120 làm thông báo “vô hại” |

Không gửi bản tổng A/B cho U-B chỉ vì tổng U-B cũng bằng 120. Quyền là tập dữ liệu được phép, không phải phép so một con số cuối. Các bản theo công ty phải giữ liên kết tới hồ sơ kiểm soát phù hợp mà không làm lộ nội dung ngoài phạm vi.

### 9.4. Biên bản tối giản vẫn phải có căn cứ

Nếu người quản lý chỉ cần đọc một trang, trang đó có thể chứa: phạm vi, mốc dữ liệu, nguồn/đích, số dòng và tổng theo công ty được phép, trạng thái, ngoại lệ, người xác nhận và chỉ mục bằng chứng. Không cần nhồi mọi khóa lên trang đầu, nhưng các con số phải truy ngược được trong nơi lưu có kiểm soát.

Ảnh chụp một bảng có thể minh họa thao tác, không nên là bằng chứng duy nhất của một tệp lớn. Thiếu bộ lọc, tài khoản, mốc dữ liệu hoặc dòng cuối sẽ làm ảnh không đủ để tái kiểm.

## 10. Mẫu manifest phục vụ bài tập

Đây là **mẫu thiết kế**, không phải payload API SAP. Các giá trị `null` là thông tin thực tế chưa có trong đề; chúng chặn xác nhận vận hành thật. Nhãn phiên bản `fixture-after-L3` chỉ nhận diện trạng thái dữ liệu học tập.

```json
{
  "case_id": "DT-06",
  "practice_context_id": "doanh-thu",
  "evidence_basis": "learning_fixture_only",
  "report_version": "fixture-after-L3",
  "scope": {
    "source_system": "S1",
    "company_codes": ["A", "B"],
    "fiscal_year": 2026,
    "period_label": "06/2026",
    "ledger": "0L",
    "date_basis": "posting_date",
    "currency": "VND",
    "display_unit": "million_VND",
    "data_cutoff": "2026-06-30T18:00:00+07:00",
    "timezone": "Asia/Ho_Chi_Minh"
  },
  "source": {
    "sap_edition_release": null,
    "authorized_cds_or_interface": null,
    "snapshot_or_evidence_id": null,
    "read_started_at": null,
    "read_finished_at": null
  },
  "target": {
    "tenant_environment": null,
    "technical_object": null,
    "sap_request_or_run_id": null,
    "available_version": null,
    "available_at": null
  },
  "comparison": {
    "delta_convention": "target_minus_source",
    "key_columns": [
      "source_system", "company_code", "fiscal_year",
      "document_number", "item_number"
    ],
    "amount_rule": "sum_signed_revenue_lines_by_posting_date",
    "amount_tolerance": 0,
    "observed_validation_started_at": null,
    "observed_validation_finished_at": null,
    "observed_query_duration_ms": null,
    "query_or_rule_evidence_id": null
  },
  "fixture_expected_after_L3": {
    "physical_rows": 4,
    "unique_keys": 4,
    "positive_sum": 240,
    "negative_sum": -120,
    "net_sum": 120,
    "company_A_net": 0,
    "company_B_net": 120
  },
  "real_sap_tests": {
    "source_target_reconciliation": "NOT_TESTED",
    "same_scope_replay": "NOT_TESTED",
    "join_cardinality": "NOT_TESTED",
    "consumption_authorization": "NOT_TESTED",
    "export_readback": "NOT_TESTED"
  },
  "export": {
    "generated_at": null,
    "generated_by": null,
    "format_and_scope": null,
    "audience": null,
    "artifact_hashes": []
  },
  "release": {
    "status": "HOLD",
    "business_approval": null,
    "operations_confirmation": null,
    "republished_at": null
  }
}
```

Khi triển khai, schema có thể bổ sung phiên bản mô hình, thời gian từng truy vấn, tiêu chí SLA và danh sách bằng chứng theo quy trình nhóm. Không sao chép nguyên các kết quả kỳ vọng vào trường “observed” rồi coi là đã thử. Nếu hệ thống thật chưa cung cấp metric, ghi không thu được và cách thay thế đã duyệt, không điền số 0 cho đẹp.

Tệp manifest và tệp tổng hợp phải thống nhất phiên bản, phạm vi và số tổng. Nếu sửa một giá trị sau khi xuất, phải xuất lại, mở lại và cập nhật chỉ mục bằng chứng của phiên bản mới.

## 11. Bộ ca kiểm tra cho quy trình xuất

Các ca ngoài dữ kiện chuẩn được ghi là **biến thể độc lập**. Không cộng chúng vào DT-06, không dùng số của biến thể để sửa bảng nghiệm thu chuẩn.

| Mã | Thiết lập/phép thử | Kết quả cần ghi trong biên bản |
|---|---|---|
| BB-01 | DT-06 trước sửa, chỉ nhìn tổng 120 so với 120 | FAIL do A/B lệch và thiếu ba khóa; không PASS tổng quát |
| BB-02 | DT-06 sau chỉ L2 | Hai dòng, ròng 0, thiếu B; HOLD |
| BB-03 | DT-06 sau đủ L2/L3 trên bộ mẫu | Bốn khóa, A=0, B=120, dương=240, âm=−120 |
| BB-04 | Chạy lại cùng phạm vi sau sửa | Phải quan sát vẫn bốn dòng và từng số dư; chưa chạy thì NOT_TESTED |
| BB-05 | Thử U-A qua kết nối tiêu thụ | Hai dòng A, tổng 0; phân biệt với không dữ liệu |
| BB-06 | Thử U-B qua cùng tuyến | Hai dòng B, tổng 120, không được suy là thấy A |
| BB-07 | Thử U-AB và U-0 | U-AB bốn dòng; U-0 không có chi tiết hoặc tổng hợp |
| BB-08 | Xuất bằng từng tài khoản được phép | Đầu ra không vượt quyền; không dùng tệp admin thay thế |
| BB-09 | Mở lại CSV đã lưu | Đủ dòng, khóa, dấu, tiền tệ/đơn vị đúng; không lỗi Unicode |
| BB-10 | Mở lại workbook/PDF | Không sheet/dữ liệu ẩn ngoài quyền, không cắt cột hoặc phụ lục |
| BB-11 | Kiểm tra phiên bản bằng chứng | Bảng số, manifest, nhật ký và quyết định cùng lần kiểm tra |
| BB-12 | Đối chiếu các mốc | 18:00 là mốc dữ liệu; giờ truy vấn/xuất/phê duyệt không bị điền giả |
| BB-13 | Biến thể: B đổi 75/45 thành 65/55 | Tổng B vẫn 120 nhưng VALUE_MISMATCH ở hai khóa; FAIL |
| BB-14 | Biến thể: cặp +120/−120 của A bị nhân đôi khi nối | Sáu dòng vật lý, bốn khóa, dương=360, âm=−240, ròng=120; FAIL |
| BB-15 | Biến thể: tệp B chỉ xuất dòng 75 | Một dòng B, ròng 75 thay vì 120; FAIL đầu ra xuất |
| BB-16 | Biến thể: tệp ghi đơn vị đồng nhưng số vẫn là 120 | Sai ngữ nghĩa đơn vị, không PASS dù số hiển thị giống |
| BB-17 | Biến thể: ảnh nguồn chốt 18:00, đích không xác định phiên bản | Điều kiện cùng mốc BLOCKED/chưa đủ bằng chứng; HOLD |
| BB-18 | Biến thể: hash đúng nhưng tệp chứa A trong bản gửi U-B | FAIL quyền/phân phối; hash không khắc phục lộ dữ liệu |
| BB-19 | Biến thể: truy vấn nguồn lỗi, trình xuất ghi bảng rỗng như kết quả 0 | Ghi lỗi truy vấn, không kết luận nguồn không dữ liệu |
| BB-20 | Biến thể: metric lượt cũ không lấy được | Ghi thiếu bằng chứng và phương án bổ sung; không điền count=0 |

Mỗi dòng kiểm tra thực tế cần thêm: người thử, tài khoản/phạm vi, môi trường/kết nối, kết quả kỳ vọng, kết quả quan sát, thời điểm và mã bằng chứng. Bảng trên là thiết kế ca kiểm tra, không phải nhật ký thực thi đã hoàn tất.

## 12. Bài thực hành

### Bài 1: Sửa câu kết luận thiếu căn cứ

Một biên bản ghi: “Ngày xuất hôm nay. Nguồn SAP 120, đích SAC 120, chênh 0. Đạt”. Hãy viết lại kết luận cho DT-06 trước sửa và liệt kê ít nhất sáu thông tin còn thiếu để giao nhận có trách nhiệm.

### Bài 2: Chọn mốc đúng

Mẫu có bốn ô: mốc dữ liệu, thời gian truy vấn kiểm tra, thời gian xuất và thời gian phê duyệt. Trong đề chỉ cho mốc 18:00 ngày 30/06/2026. Điền được ô nào? Ba ô còn lại nên thể hiện thế nào để không bị đọc như đã hoàn tất?

### Bài 3: Bảng ngoại lệ theo khóa

Dùng quy ước đích trừ nguồn, tính sai lệch số học của ba dòng thiếu trước sửa. Giải thích vì sao dòng đảo thiếu tạo sai lệch dương, và vì sao không được bỏ cột “có dòng ở đích?”.

### Bài 4: Bàn giao cho U-B

Bạn có một workbook đầy đủ A/B dùng cho nhóm đối soát. Người nhận U-B chỉ có quyền B. Có nên ẩn sheet A rồi gửi không? Hãy mô tả bản giao nhận cần tạo và cách kiểm tra không còn dữ liệu A trong phụ lục, cache hoặc liên kết.

### Bài 5: Tổng đúng nhưng chi tiết sai

Biến thể độc lập: sau sửa có bốn khóa, nhưng hai dòng B là 65 và 55 thay vì 75 và 45. Số dòng, tổng dương/âm và tổng ròng có phát hiện lỗi không? Bổ sung phép so nào vào biên bản?

### Bài 6: Bản sau nạp bù trên giấy

Bạn tính đúng mọi số sau L3, nhưng chưa có SAP runtime, chưa chạy lại, chưa thử quyền và chưa có người ký. Hãy ghi hai câu: một câu về điều đã chứng minh được, một câu về điều chưa được phép kết luận. Sau đó chỉ ra những ô manifest không được tự điền.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

1. **Bài 1:** Giữ HOLD và ghi rõ thiếu ba khóa, A lệch +120, B lệch −120 dù tổng lệch 0. Còn thiếu định danh nguồn/đích, phiên bản, bộ lọc và công thức, đơn vị, mốc dữ liệu, thời gian kiểm tra, truy vấn/quy tắc, nhật ký, phép thử quyền và người xác nhận. “Ngày xuất hôm nay” không trả lời dữ liệu đầy đủ đến đâu.
2. **Bài 2:** Điền mốc dữ liệu `2026-06-30T18:00:00+07:00`. Các ô truy vấn, xuất và phê duyệt ghi chưa thực hiện/chưa có bằng chứng hoặc `null` theo schema; không lấy mốc dữ liệu điền thay. Khi thực hiện phải lưu thời gian quan sát thật.
3. **Bài 3:** `0 - (-120) = +120`, `0 - 75 = -75`, `0 - 45 = -45`. Tổng sai lệch bằng 0. Cờ hiện diện phân biệt khóa thiếu với một khóa có giá trị 0 hoặc một trường giá trị bị null.
4. **Bài 4:** Không gửi workbook đầy đủ đã ẩn sheet. Tạo bản riêng trong phạm vi B, có hai dòng 75 và 45, tổng 120, chỉ kèm bằng chứng B được phép. Kiểm tra cả nội dung ẩn/nhúng và quyền ở nơi lưu; không mở rộng quyền tệp gốc chỉ để chia sẻ dễ hơn.
5. **Bài 5:** Các kiểm tra tổng và số dòng nêu trong đề vẫn có thể khớp. Cần so từng khóa và giá trị: dòng 62001 lệch −10, dòng 62002 lệch +10 theo quy ước đích trừ nguồn. Ghi VALUE_MISMATCH, không chấp nhận vì bù trừ trong B.
6. **Bài 6:** Chứng minh được phép tính và tiêu chí kỳ vọng của fixture. Chưa chứng minh nguồn/đích SAP, replay, join và quyền thực. Không tự điền tên CDS, ID request, thời gian query, hash tệp thật, người ký hoặc giờ công bố; phát hành thực giữ HOLD.

</details>

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi “tổng khớp” dù người dùng báo thiếu công ty | Sai lệch A/B bù trừ che ba khóa thiếu; đóng sự cố sẽ công bố lại số sai theo công ty | So công ty, khóa, dấu và quyền đúng tài khoản; DT-06 trước sửa phải FAIL/HOLD dù tổng lệch 0 |
| Chấp nhận tệp ít dòng hơn bảng kiểm soát | Bộ lọc, phạm vi hoặc giới hạn xuất cắt dữ liệu; bản bàn giao không còn đại diện phép so đã ký | Đối chiếu số dòng/khóa và dòng tổng của tệp; đánh FAIL đầu ra, xuất lại đúng phạm vi được hỗ trợ |
| Mở tệp thấy giá trị âm thành dương nhưng vẫn ký | Sai kiểu số, ký tự dấu hoặc công thức làm bản đảo tăng doanh thu thay vì bù trừ | Kiểm giá trị sau nhập lại, sửa pipeline xuất, tạo phiên bản mới và so từng dòng với −120 gốc |
| Gộp nguồn và đích không cùng mốc vào kết luận đạt | Bỏ qua phiên bản và biến động giữa hai lần đọc khiến sai lệch không còn so cùng dữ liệu | Ghi phiên bản/thời gian đọc, tổ chức lại phép đo cùng phạm vi/mốc; chưa đủ thì giữ HOLD |
| Ép kết thúc một flow đang hoạt động chỉ để có giờ kết thúc | Nhầm tải delta liên tục với lượt hữu hạn có thể ngắt việc theo dõi thay đổi không cần thiết | Xác định loại flow và phần dữ liệu cần chốt, tham chiếu chi tiết lượt/phạm vi thay vì tự dừng toàn bộ flow |
| Dùng monitor xanh thay kết quả nghiệp vụ | Tác vụ chạy đúng cấu hình nhưng lọc âm hoặc ánh xạ sai vẫn tạo đích lệch | Tách trạng thái kỹ thuật và phép so; kiểm lọc, map, dữ liệu khả dụng và mức hạt trước khi kết luận |
| Điền metric lịch sử không lấy được thành 0 | Đồng nhất thiếu quan sát với không có dữ liệu tạo bằng chứng giả về số dòng hoặc runtime | Ghi không thu được, lưu phần log còn có và phương án bổ sung được duyệt; không bịa count hoặc thời gian |
| Gọi U-A tổng 0 là “không dữ liệu” | Chỉ nhìn ô tổng bỏ qua hai dòng bù trừ; người đọc nhầm A sau sửa với B trước sửa | Truy ngược, đếm hai dòng A và hiển thị +120/−120; giữ riêng cờ hiện diện và tổng |
| Ghi đè bản cũ đã gửi rồi vẫn gọi là bản mới nhất | Không quản lý phiên bản làm người ký không biết đã duyệt byte nào | Lưu bản thay thế có lý do, phiên bản và hash mới nếu dùng; ghi bản bị thay thế và danh sách nhận phù hợp |
| Mở công khai bằng chứng vì người ký chưa truy cập được | Sửa lỗi quyền bằng cách mở rộng đối tượng nhận làm lộ dữ liệu ngoài phạm vi | Xác nhận quyền người ký, cấp đúng quyền theo quy trình hoặc giao bản rút gọn phù hợp, rồi kiểm tra truy cập |
| Chạy lại tăng dòng nhưng vẫn PASS vì tổng không đổi | Nạp không idempotent hoặc nối bản đảo nhân dòng; cặp bù trừ có thể giữ tổng ròng | Giữ FAIL, so số dòng vật lý/khóa và cardinality, sửa nguyên nhân rồi chạy lại để xác nhận bốn dòng và từng số dư |

Không dùng mục xử lý lỗi như lệnh tự động restart, reset delta hoặc xóa request. Bài này hướng dẫn chuẩn bị và đánh giá bằng chứng; mọi thao tác khôi phục thật cần đúng cơ chế nguồn và quyền vận hành.

## 14. Câu hỏi tự kiểm tra

1. Vì sao ba chữ “nguồn SAP S1” chưa đủ để tái lập phép đối soát vận hành?
2. Hai truy vấn live chạy gần nhau nhưng dữ liệu thay đổi ở giữa có mặc nhiên là cùng ảnh chụp không?
3. Vì sao trạng thái tác vụ hoàn thành không thay được trạng thái phê duyệt báo cáo?
4. Một dòng thiếu ở đích có được biểu diễn giống một dòng có giá trị 0 không?
5. Nếu truy vấn nguồn lỗi mà trình xuất trả bảng rỗng, có được kết luận nguồn không có dữ liệu không?
6. Hash tệp đúng có chứng minh người nhận được xem mọi dòng không?
7. Vì sao không dùng ảnh preview của quản trị viên làm bằng chứng quyền U-B?
8. Khi phát hiện lỗi sau khi đã giao một phiên bản có người ký, có nên sửa âm thầm nội dung dưới đường dẫn cũ không?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Chưa đủ định danh để tìm lại dữ liệu:** S1 chỉ nhận diện hệ thống mẫu. Cần đối tượng/interface được phép, môi trường, phiên bản, phạm vi và bản dữ liệu chuẩn để biết chính xác đã so hai tập nào.
2. **Không:** thời gian gần nhau không bảo đảm cùng trạng thái dữ liệu. Cần căn cứ giữ cùng mốc/phiên bản hoặc phạm vi đã đóng được chấp thuận; nếu không có, ghi hạn chế và chưa kết luận đạt.
3. **Vì chúng xác nhận hai việc khác nhau:** hoàn thành tác vụ chỉ cho biết thực thi theo cấu hình, kể cả cấu hình lọc âm sai. Phê duyệt còn cần số liệu, quyền, đầu ra và người có thẩm quyền xác nhận.
4. **Không:** phải giữ cờ hiện diện và khóa thiếu; số 0 chỉ hỗ trợ tính sai lệch theo quy ước. Một dòng thật trị giá 0 vẫn là dữ liệu tồn tại, khác tập rỗng hoặc trường null lỗi.
5. **Không:** truy vấn thất bại là thiếu kết quả quan sát, không phải kết quả thành công với không dòng. Phải lưu lỗi truy vấn, kiểm tra lại và giữ điều kiện đối soát chưa đủ thay vì dùng số 0 giả.
6. **Không:** hash hỗ trợ kiểm tra byte của bản tệp có đổi hay không so với giá trị đã ghi. Quyền người nhận và phạm vi dữ liệu là điều kiện riêng phải kiểm tra trước giao nhận.
7. **Vì khác ngữ cảnh quyền:** quản trị viên có thể có đặc quyền và dùng tuyến khác. Chỉ thử bằng U-B trên kết nối, bộ lọc, truy ngược và xuất thực tế mới tạo bằng chứng cho quyền U-B.
8. **Không:** phải giữ bản cũ cùng dấu vết xác nhận, lập bản thay thế có lý do, phạm vi ảnh hưởng và liên kết phiên bản. Sửa âm thầm làm mất căn cứ người ký đã xem và người nhận đang sử dụng bản nào.

</details>

## 15. Checklist nghiệm thu trước khi bàn giao

### Danh sách dùng cho người lập

- [ ] Tiêu đề và câu kết luận nói rõ chỉ tiêu, kỳ, công ty, sổ, tiền tệ và đơn vị.
- [ ] Nguồn và đích có định danh kỹ thuật/phiên bản, hoặc đánh dấu rõ chưa có trong bài mẫu.
- [ ] Mốc dữ liệu không bị nhầm với giờ query, xuất, ký hoặc công bố.
- [ ] Có quy ước dấu sai lệch, khóa, bản đảo, độ chính xác và ngưỡng đã chốt.
- [ ] Có số dòng vật lý, khóa riêng biệt, ngoại lệ và tổng theo công ty/dấu.
- [ ] Tổng ròng khớp không che lỗi khóa hoặc lỗi bù trừ.
- [ ] L1/L2/L3 có kỳ vọng tách khỏi quan sát, không có mã lượt hoặc thời gian giả.
- [ ] Chạy lại cùng phạm vi và phép nối được ghi đã thử/chưa thử trung thực.
- [ ] Thử quyền ở đúng tài khoản và kết nối; U-0 không thấy tổng hay chi tiết.
- [ ] Đầu ra xuất được mở lại, đủ dòng/trang, đúng dấu, đơn vị và phạm vi người nhận.
- [ ] Chỉ mục bằng chứng trỏ đến bản ổn định được kiểm soát quyền; không có bí mật kết nối.
- [ ] Phiên bản, hash nếu có và tệp giao nhận nhất quán; không ghi đè bản đã ký.
- [ ] Chủ nghiệp vụ, phát triển, phân tích và vận hành xác nhận phần trách nhiệm thực sự đã hoàn thành.
- [ ] Trạng thái phát hành phản ánh mọi điều kiện còn mở, không dùng PASS của fixture thay APPROVED thực tế.

Biên bản tốt không làm mọi thứ trông đã hoàn thành. Nó giúp người đọc xác định chính xác **điều đã khớp, điều còn sai, điều chưa được thử và ai có thể xác nhận bước tiếp theo** mà không phải đoán lại nguồn, đích hoặc mốc dữ liệu.

## 16. Tài liệu tham khảo

Các nguồn dưới đây làm căn cứ cho mô tả chức năng sản phẩm, không phải bằng chứng môi trường của người học đã có chức năng hoặc đã chạy thử. Khi triển khai, chọn tài liệu đúng sản phẩm, edition, release, loại đối tượng và kết nối thực tế.

1. [SAP Help: Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html) và [bản nguồn SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): xác định màn hình chi tiết, trạng thái theo flow và giới hạn metric. Từ đó thiết kế việc lưu bằng chứng thay vì chỉ chụp trạng thái cuối.
2. [SAP Help: Navigating in the Monitor Tabs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/5d4af7620a214872a4dc5286f5e9e997.html): tra cách xem tác vụ và thông điệp chi tiết theo monitor được chọn.
3. [SAP Learning: Executing Data Transfer Processes and Exploring Master Data](https://learning.sap.com/courses/implementing-a-data-warehouse-using-sap-bw-4hana/executing-data-transfer-processes-and-exploring-master-data_d1833001-845f-4674-b94d-963b91ed62d0): phân biệt đối tượng DTP và request sinh khi chạy, cùng thông tin monitor phục vụ chỉ mục bằng chứng.
4. [SAP Help: Export Chart and Table Data from Stories](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/ff5f1e052b5e400da990dad8408604da.html?locale=en-US): tra định dạng và tùy chọn phạm vi xuất theo chart/table, rồi kiểm đúng đầu ra thực tế.
5. [SAP Help: Export Your Data](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/61677f8cac2645aa8563843f706d2d87.html?locale=en-us): tra ngữ cảnh xuất trong data analyzer; không tự đồng nhất hành vi với mọi story hoặc mọi công cụ xuất.
6. [SAP Help: Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a032e51c730147c7a1fcac125b4cfe14.html) và [bản nguồn SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): tra bảo vệ theo dòng và giới hạn theo ngữ cảnh space trước khi nghiệm thu bằng tài khoản tiêu thụ.
7. [SAP Help: Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST): tra bảo vệ nội dung thông minh khi kiến trúc thực dùng SAP Business Data Cloud.

