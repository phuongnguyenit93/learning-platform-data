# Chạy thử nhiều vòng với dữ liệu đại diện và đủ khối lượng

## 1. Vì sao phải chạy thử di chuyển dữ liệu nhiều vòng?

Di chuyển dữ liệu ERP là quá trình lấy dữ liệu từ các hệ thống nguồn, kiểm tra và chuẩn hóa, chuyển đổi theo mô hình đích, nạp vào ERP mới rồi xác minh rằng dữ liệu có thể dùng cho giao dịch và báo cáo. Một lần chạy thành công về mặt kỹ thuật chưa chứng minh dữ liệu đúng, đầy đủ, có quan hệ hợp lệ hoặc có thể nạp trong cửa sổ cutover.

Lần chạy thử đầu tiên thường phát hiện lỗi mapping, mã trùng, đơn vị tính không thống nhất, thiếu chủ dữ liệu, sai quan hệ chứng từ hoặc thiếu quyền. Khi khối lượng nhỏ, các lỗi hiệu năng và thời gian xử lý có thể chưa xuất hiện. Khi chạy với dữ liệu lớn, job có thể chậm, timeout, khóa bảng, hết dung lượng, nghẽn mạng hoặc không hoàn tất trước thời điểm mở hệ thống.

Vì vậy, dự án cần **nhiều vòng diễn tập di chuyển (migration rehearsal/mock migration)** với dữ liệu đại diện và khối lượng đủ lớn. Mỗi vòng phải trả lời một nhóm câu hỏi, tạo bằng chứng, ghi nhận sai lệch và cải thiện quy trình cho vòng tiếp theo. Vòng cuối cần mô phỏng gần nhất có thể cách thực hiện cutover thật: cùng phiên bản công cụ, cấu hình, thứ tự tải, lịch, nhân sự, điểm đóng băng và cách đối soát.

Trong dịch vụ **ERP_IMPLEMENTATION**, các vòng chạy thử kết nối khảo sát dữ liệu, thiết kế To-Be, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành. Kế hoạch migration chỉ đáng tin khi doanh nghiệp chứng minh được cả **chất lượng dữ liệu, khả năng hoàn tất trong thời gian cho phép và khả năng phục hồi khi có lỗi**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt dry run, migration mock, volume test, cutover rehearsal và production migration.
2. Thiết kế tập dữ liệu đại diện theo miền nghiệp vụ, phân bố, ngoại lệ và quan hệ.
3. Xác định khối lượng hiện tại, khối lượng lịch sử, tăng trưởng, đỉnh giao dịch và concurrency.
4. Lập kế hoạch nhiều vòng chạy thử với mục tiêu, đầu vào, tiêu chí đạt và đầu ra rõ ràng.
5. Đo thời gian extract-transform-load, throughput, lỗi, đối soát và thời gian xử lý ngoại lệ.
6. Kiểm soát dữ liệu nhạy cảm, mapping, delta load, idempotency và thứ tự phụ thuộc.
7. Dùng kết quả rehearsal để chốt cutover plan, nguồn lực, buffer, Go/No-Go và phương án khôi phục.

## 2. Phân biệt các loại lần chạy thử

Không phải mọi lần nạp dữ liệu vào môi trường test đều là một migration rehearsal đầy đủ. Cần đặt tên đúng mục đích để tránh báo cáo quá mức.

| Loại hoạt động | Mục tiêu | Dữ liệu/khối lượng | Bằng chứng chính |
| --- | --- | --- | --- |
| **Dry run** | Kiểm tra script, kết nối, quyền, tham số và thứ tự thao tác | Có thể dùng bộ dữ liệu nhỏ | Log từng bước, lỗi kỹ thuật và điều kiện tiền kiểm |
| **Mapping/proof-of-concept run** | Chứng minh quy tắc chuyển đổi cho một nhóm dữ liệu | Mẫu có chủ đích, có trường hợp biên | Mapping result, quyết định xử lý và sign-off chuyên môn |
| **Representative mock migration** | Kiểm tra end-to-end trên dữ liệu phản ánh cấu trúc và độ đa dạng thực tế | Dữ liệu đại diện nhiều pháp nhân, trạng thái và ngoại lệ | Kết quả nạp, kiểm tra quan hệ, nghiệp vụ và đối soát |
| **Full-volume migration test** | Đo khả năng xử lý toàn bộ khối lượng dự kiến | Gần 100% snapshot hiện tại, cộng tăng trưởng/đệm theo kế hoạch | Thời gian, throughput, tài nguyên, lỗi và báo cáo đối soát |
| **Cutover rehearsal** | Diễn tập toàn bộ trình tự chuyển đổi và mở vận hành | Dữ liệu gần production, delta và giao dịch cuối kỳ mô phỏng | Runbook có timestamp, thời gian hoàn tất và quyết định Go/No-Go |
| **Production migration** | Chuyển dữ liệu thật theo cutover đã phê duyệt | Snapshot và delta production | Deployment/migration record, đối soát và nghiệm thu |

Một mẫu 1.000 bản ghi có thể đủ để xác minh quy tắc mapping, nhưng không chứng minh hệ thống nạp được 5 triệu dòng trong cửa sổ 6 giờ. Ngược lại, nạp đủ số dòng nhưng chỉ dùng dữ liệu đồng nhất cũng không chứng minh xử lý được bản ghi trùng, thiếu quan hệ hoặc ngoại lệ nghiệp vụ.

## 3. Nguyên tắc thiết kế các vòng rehearsal

### 3.1. Mỗi vòng có câu hỏi và mục tiêu riêng

Không chạy lại toàn bộ quy trình chỉ để tạo một con số “đã chạy”. Mỗi vòng phải xác định:

- Giả thuyết hoặc rủi ro cần kiểm tra.
- Phạm vi đối tượng dữ liệu và hệ thống nguồn/đích.
- Snapshot, tập dữ liệu, version mapping và công cụ được dùng.
- Người chịu trách nhiệm và bên xác nhận.
- Tiêu chí đạt/không đạt.
- Sai lệch được ghi nhận và quyết định ảnh hưởng vòng sau.

### 3.2. Tăng dần độ đại diện và độ hoàn chỉnh

Vòng đầu có thể tập trung vào một miền dữ liệu hoặc một pháp nhân. Các vòng sau mở rộng số đối tượng, quan hệ, ngoại lệ, khối lượng, delta và thành phần tích hợp. Vòng cuối phải dùng quy trình gần production nhất, không thay công cụ hoặc script mà chưa đánh giá lại.

### 3.3. Dùng dữ liệu có thể giải thích và truy nguồn

Mỗi bản ghi thử phải truy được về snapshot hoặc quy tắc sinh dữ liệu. Nếu dữ liệu được ẩn danh hoặc tổng hợp, phải bảo toàn các thuộc tính cần cho kiểm thử: phân bố, quan hệ, độ dài, giá trị biên, trạng thái và tính duy nhất.

### 3.4. Đo cả chất lượng và tốc độ

Một vòng chỉ đạt khi đồng thời xem xét:

- Dữ liệu có đủ, đúng và liên kết hợp lệ không?
- Giao dịch/báo cáo trên ERP đích có cho kết quả đúng không?
- Tỷ lệ lỗi và ngoại lệ có nằm trong ngưỡng?
- Thời gian và tài nguyên có phù hợp cutover window?
- Có thể chạy lại, tiếp tục hoặc khôi phục mà không tạo dữ liệu trùng không?

### 3.5. Giữ nguyên lịch sử từng vòng

Mỗi vòng cần mã run riêng. Không ghi đè log hoặc báo cáo vòng trước bằng kết quả mới. Khi mapping thay đổi, phải ghi version và lý do để có thể giải thích vì sao số liệu giữa các vòng khác nhau.

## 4. Xác định phạm vi dữ liệu cần di chuyển

Trước khi chọn mẫu hoặc ước lượng khối lượng, cần có danh mục dữ liệu theo miền nghiệp vụ và quyết định rõ dữ liệu nào được chuyển, lưu trữ riêng, loại bỏ hoặc nhập lại sau cutover.

### 4.1. Các nhóm dữ liệu ERP thường gặp

| Miền dữ liệu | Đối tượng ví dụ | Kiểm tra trọng yếu |
| --- | --- | --- |
| Tổ chức và danh mục | Pháp nhân, company code, cost center, kho, đơn vị tính | Mã duy nhất, hiệu lực, quan hệ cha-con |
| Master data | Khách hàng, nhà cung cấp, sản phẩm, tài khoản, nhân viên | Trùng, thiếu trường, trạng thái, owner |
| Cấu trúc sản xuất | BOM, routing, work center, công thức | Cấp cha-con, hiệu lực, đơn vị và phiên bản |
| Mua hàng | PR, PO, hợp đồng, điều khoản | Trạng thái mở, số lượng còn lại, nhà cung cấp |
| Kho | Tồn theo kho/vị trí/lô/serial, hàng giữ QC | Số lượng, đơn vị, trạng thái và truy xuất |
| Bán hàng | Báo giá, đơn bán, giao hàng, trả hàng | Hạn mức, giao một phần, hàng đang vận chuyển |
| Tài chính | GL opening balance, AR/AP, tài sản cố định | Số dư, tiền tệ, kỳ, chứng từ và tài khoản |
| Nhân sự | Hồ sơ, tổ chức, hợp đồng, phân bổ chi phí | Quyền riêng tư, hiệu lực và phạm vi |
| Lịch sử | Chứng từ đã đóng, lịch sử giao dịch, audit | Retention, khả năng tra cứu và quyền |
| Tài liệu/đính kèm | Hợp đồng, hóa đơn scan, biên bản | Liên kết, dung lượng, định dạng và checksum |

### 4.2. Phân loại theo cách xử lý

- **Migrate:** chuyển dữ liệu sang đối tượng tương ứng trong ERP mới.
- **Transform:** chuyển đổi mã, đơn vị, cấu trúc hoặc trạng thái trước khi nạp.
- **Archive:** lưu riêng để tra cứu theo chính sách, không nạp toàn bộ vào ERP mới.
- **Retire/purge:** loại bỏ theo phê duyệt và quy định lưu trữ.
- **Recreate:** tạo lại cấu hình hoặc dữ liệu trong hệ thống đích bằng quy trình được kiểm soát.
- **Reconcile only:** không chuyển từng bản ghi nhưng đối chiếu tổng số hoặc số dư với hệ thống đích.

Không được mặc định mọi dữ liệu lịch sử đều phải nạp vào ERP mới. Quyết định phụ thuộc yêu cầu pháp lý, kiểm toán, tra cứu, hiệu năng, chi phí và thiết kế lưu trữ.

## 5. Thiết kế dữ liệu đại diện

Dữ liệu đại diện phải phản ánh **cấu trúc, phân bố và độ phức tạp** của dữ liệu thật. Chọn ngẫu nhiên một số dòng thường bỏ sót các trường hợp hiếm nhưng có tác động lớn.

### 5.1. Các chiều cần đại diện

| Chiều | Cách chọn mẫu | Ví dụ |
| --- | --- | --- |
| Pháp nhân/đơn vị | Có tất cả pháp nhân, chi nhánh và đơn vị quan trọng | VN01, SG01, TH01 |
| Quy mô | Có đơn vị lớn, nhỏ và đơn vị tăng trưởng nhanh | Kho trung tâm và kho vệ tinh |
| Trạng thái | Bao gồm mở, đóng, giữ, hủy, chờ duyệt và tranh chấp | PO mở một phần, invoice hold |
| Giá trị | Bao gồm giá trị thấp, trung vị, cao, sát ngưỡng và ngoại lệ | PO gần hạn mức duyệt |
| Thời gian | Bao gồm dữ liệu mới, cũ, đầu/cuối kỳ và qua nhiều kỳ | Chứng từ trước và sau khóa sổ |
| Quan hệ | Bao gồm bản ghi có nhiều cấp cha-con và tham chiếu chéo | BOM nhiều tầng, đơn bán nhiều lần giao |
| Chất lượng | Bao gồm thiếu, trùng, sai format và giá trị bất thường | Mã hàng trùng, đơn vị tính chưa chuẩn |
| Đa dạng nghiệp vụ | Bao gồm luồng bình thường và ngoại lệ | Nhận một phần, trả hàng, điều chỉnh |
| Ngôn ngữ/địa phương | Bao gồm dấu tiếng Việt, ký tự Unicode, tiền tệ và múi giờ | Tên công ty có dấu, giao dịch đa tiền tệ |
| Tệp đính kèm | Phân bố loại file, dung lượng và số lượng file trên chứng từ | PDF lớn, ảnh scan, file nhiều trang |

### 5.2. Mẫu có chủ đích và mẫu thống kê

Nên kết hợp:

- **Mẫu có chủ đích (purposive):** chọn các trường hợp bắt buộc như dữ liệu trùng, số dư âm, hàng theo lô, chứng từ mở một phần, nhiều tiền tệ, quyền khác nhau.
- **Mẫu ngẫu nhiên/phân tầng:** chọn theo pháp nhân, miền dữ liệu, thời gian, trạng thái hoặc dải giá trị để phản ánh phân bố.
- **Mẫu biên (boundary):** giá trị min/max, độ dài field, số chữ số thập phân, ngày hiệu lực, số lượng quan hệ lớn nhất.
- **Mẫu khối lượng:** tập dữ liệu lớn đủ để đo throughput, tài nguyên và thời gian.

Mẫu thống kê hỗ trợ ước lượng tỷ lệ lỗi trong tập dữ liệu; mẫu có chủ đích hỗ trợ kiểm tra trường hợp rủi ro. Không dùng tỷ lệ lỗi trong mẫu nhỏ để kết luận toàn bộ dữ liệu production sạch.

### 5.3. Bảo toàn quan hệ dữ liệu

Khi tạo hoặc lấy mẫu, phải giữ quan hệ cần thiết:

- Customer → sales order → delivery → invoice → receipt.
- Supplier → purchase order → goods receipt → AP invoice → payment.
- Item → unit of measure → warehouse → lot/serial → inventory balance.
- Asset → acquisition → depreciation → disposal.
- Employee → organization → cost center → approval role (nếu phạm vi cho phép).

Không lấy riêng một dòng invoice mà bỏ master supplier hoặc PO liên quan nếu mục tiêu là kiểm thử luồng end-to-end.

## 6. Bảo vệ dữ liệu thật và tạo dữ liệu thử

### 6.1. Lựa chọn nguồn dữ liệu

Có thể sử dụng:

1. Dữ liệu tổng hợp (synthetic) được sinh theo quy tắc nghiệp vụ.
2. Bản sao dữ liệu thật đã ẩn danh/giả danh theo chính sách.
3. Bộ dữ liệu kiểm thử do chủ dữ liệu phê duyệt.
4. Kết hợp synthetic với các mẫu đã được xử lý để giữ quan hệ và phân bố.

Không đưa dữ liệu production nhạy cảm vào DEV/SIT/UAT chỉ vì cần “giống thực tế”. Cần căn cứ xử lý, phân loại, phê duyệt, masking, giới hạn truy cập, mã hóa và thời hạn lưu.

### 6.2. Yêu cầu masking

- Thay tên, email, số điện thoại, địa chỉ, mã định danh và tài khoản ngân hàng bằng giá trị giả phù hợp.
- Giữ tính nhất quán: cùng một khách hàng phải có cùng mã giả ở các bảng liên quan.
- Giữ định dạng và độ dài để kiểm tra mapping, nhưng không để lộ giá trị thật.
- Bảo vệ các thuộc tính có thể tái nhận diện khi kết hợp nhiều trường.
- Xử lý dữ liệu trong log, file export, attachment và bản backup.
- Kiểm tra masking không phá quan hệ khóa và logic nghiệp vụ.

### 6.3. Dữ liệu tổng hợp

Synthetic data có thể tạo quy mô lớn, nhưng cần phân bố gần thực tế. Ví dụ:

- Tỷ lệ khách hàng active/inactive theo miền.
- Phân bố PO theo giá trị, tuổi chứng từ và trạng thái.
- Tồn kho theo kho, lô, serial và trạng thái QC.
- Số dòng trên mỗi đơn, số lần giao, số hóa đơn và tệp đính kèm.
- Tỷ lệ bản ghi có ngoại lệ được kiểm soát.

Không tạo dữ liệu ngẫu nhiên hoàn toàn nếu kết quả sẽ không đại diện cho hành vi thật, ví dụ mọi PO chỉ có một dòng hoặc mọi khách hàng có cùng độ dài tên.

## 7. Xác định khối lượng đủ lớn (Volume Baseline)

“Đủ khối lượng” phải được định nghĩa bằng số liệu và mục đích kiểm thử. Có thể cần nhiều mốc:

- **Current volume:** số lượng hiện tại tại snapshot.
- **Migration scope volume:** phần thực sự được chuyển sau khi loại archive/purge.
- **Peak volume:** khối lượng lớn nhất theo kỳ, mùa hoặc đợt giao dịch.
- **Projected volume:** dự báo tăng trưởng trong thời hạn thiết kế.
- **Concurrency/load:** số tiến trình hoặc người dùng đồng thời trong cửa sổ migration.

### 7.1. Định lượng theo đối tượng

| Đối tượng | Số bản ghi hiện tại | Tỷ lệ migrate | Số dự kiến migrate | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Khách hàng | 80.000 | 90% | 72.000 | Loại khách hàng trùng/đóng theo chính sách |
| Nhà cung cấp | 12.000 | 95% | 11.400 | Giữ nhà cung cấp có chứng từ mở |
| Sản phẩm | 45.000 | 100% | 45.000 | Có nhiều đơn vị tính |
| PO và dòng PO | 320.000 PO / 1.850.000 dòng | 18% | 57.600 PO / 333.000 dòng | Tập trung chứng từ mở |
| Tồn kho theo lô/vị trí | 420.000 | 100% | 420.000 | Snapshot tại cut-off |
| AP invoice mở | 38.000 | 100% | 38.000 | Có tham chiếu PO/GR |
| AR invoice mở | 52.000 | 100% | 52.000 | Có tiền tệ và hạn thanh toán |
| GL opening balance lines | 210.000 | 100% | 210.000 | Theo tài khoản/pháp nhân/tiền tệ |
| Tài sản cố định | 9.500 | 100% | 9.500 | Có nguyên giá và khấu hao lũy kế |

Số liệu trên là ví dụ minh họa cho cách lập baseline, không phải dữ liệu của một dự án thực tế. Cần phân biệt số lượng chứng từ và số lượng dòng; một PO có thể có hàng chục hoặc hàng trăm dòng.

### 7.2. Tính cả dung lượng và độ phức tạp

Số dòng không phản ánh đầy đủ thời gian xử lý. Cần ghi:

- Kích thước trung bình và phân vị 95/99 của bản ghi.
- Số trường, quan hệ, lookup và validation trên mỗi dòng.
- Số tệp đính kèm, dung lượng trung bình và file lớn nhất.
- Số lượng dòng lịch sử phải transform.
- Tỷ lệ bản ghi lỗi/ngoại lệ cần xử lý thủ công.
- Số lượng API call, message, batch và dependency.

### 7.3. Tăng trưởng và buffer

Khối lượng dự kiến cần bao gồm tăng trưởng đến ngày cutover và khoảng đệm được thống nhất. Ví dụ, nếu migration scope có 1.000.000 dòng và dự kiến tăng 15% đến ngày chuyển đổi, volume test có thể cần ít nhất 1.150.000 dòng, cộng phần buffer theo chính sách. Không nhân buffer tùy tiện; ghi rõ cơ sở và xem xét dung lượng lưu trữ, thời gian xử lý và tải hệ thống.

## 8. Mô hình hóa khối lượng theo thời gian và tải đỉnh

Migration thường chạy trong một cửa sổ giới hạn. Tổng số dòng cần nạp chưa đủ để ước lượng; cần biết tốc độ phát sinh delta, thời gian freeze, các job khác và tải người dùng.

### 8.1. Những đại lượng cần đo

| Đại lượng | Định nghĩa |
| --- | --- |
| Snapshot size | Số bản ghi/dung lượng tại thời điểm trích xuất |
| Delta volume | Dữ liệu thay đổi sau snapshot đến thời điểm freeze |
| Throughput | Số bản ghi/dòng/MB xử lý mỗi giây hoặc phút |
| Concurrency | Số job/worker/luồng chạy đồng thời |
| Batch size | Số bản ghi mỗi lô |
| Error/retry rate | Tỷ lệ lỗi và số lần retry |
| Transform ratio | Số bản ghi đầu ra trên số bản ghi đầu vào |
| Load window | Khoảng thời gian được phép dừng hoặc hạn chế giao dịch |
| Reconciliation duration | Thời gian đối soát và xác nhận sau nạp |

### 8.2. Công thức ước lượng sơ bộ

Với một bước xử lý có khối lượng \(N\) và throughput trung bình \(r\):

\[
T_{\text{processing}} = \frac{N}{r}
\]

Nếu cần xử lý \(N = 2.400.000\) dòng với throughput đo được \(r = 150\) dòng/giây:

\[
T = \frac{2.400.000}{150} = 16.000 \text{ giây}
= 4 \text{ giờ } 26 \text{ phút } 40 \text{ giây}
\]

Đây chỉ là thời gian của bước có throughput đó. Tổng migration còn extract, transform, validate, load, index/rebuild, attachment, retry, reconciliation và chờ phụ thuộc. Không lấy throughput của một batch nhỏ rồi nhân tuyến tính cho toàn bộ khối lượng nếu kích thước batch, index, lock hoặc concurrency thay đổi.

### 8.3. Tính thời gian toàn chuỗi

Một mô hình lập kế hoạch:

\[
T_{\text{total}} =
T_{\text{extract}} +
T_{\text{profile/transform}} +
T_{\text{load}} +
T_{\text{post-process}} +
T_{\text{reconcile}} +
T_{\text{buffer}}
\]

Một số bước có thể chạy song song nếu không vi phạm quan hệ dữ liệu hoặc tải hạ tầng. Khi tính cutover, cần cộng thời gian chờ phê duyệt, kiểm tra, quyết định và truyền thông; không chỉ cộng thời gian chạy script.

## 9. Thiết kế chuỗi migration end-to-end

Một luồng phổ biến:

~~~mermaid
flowchart LR
    A["Source systems"] --> B["Extract snapshot"]
    B --> C["Landing / staging"]
    C --> D["Profile and cleanse"]
    D --> E["Transform / map"]
    E --> F["Validate pre-load"]
    F --> G["Load to ERP target"]
    G --> H["Post-load validation"]
    H --> I["Reconcile and sign-off"]
    H --> J["Error quarantine / remediation"]
    J --> E
~~~

### 9.1. Extract

- Chốt snapshot timestamp, phạm vi, filter và nguồn sự thật.
- Ghi số lượng, watermark, checksum hoặc manifest file.
- Xác nhận quyền đọc và tính nhất quán giữa các bảng.
- Ghi nhận delta capture nếu hệ thống vẫn phát sinh giao dịch sau snapshot.

### 9.2. Landing/staging

- Lưu bản trích xuất theo run ID và nguồn.
- Giới hạn quyền, mã hóa và retention.
- Không ghi đè file nguồn của vòng trước.
- Lưu metadata về schema, encoding, timezone và thời điểm.

### 9.3. Profile và cleanse

- Phát hiện null, duplicate, outlier, invalid code và quan hệ mồ côi.
- Áp dụng quy tắc chuẩn hóa đã được owner duyệt.
- Phân loại lỗi có thể tự sửa và lỗi cần quyết định nghiệp vụ.
- Không tự ý loại bỏ bản ghi để đạt tỷ lệ thành công cao.

### 9.4. Transform và map

- Ánh xạ field nguồn sang field đích.
- Chuẩn hóa mã, đơn vị, tiền tệ, ngày, timezone và trạng thái.
- Áp dụng default có căn cứ; ghi log khi dùng default.
- Tạo ID liên kết nguồn–đích để đối soát và tra cứu.

### 9.5. Load

- Nạp theo thứ tự phụ thuộc: tổ chức/master trước, giao dịch sau.
- Kiểm soát batch size, concurrency, timeout và retry.
- Ghi số bản ghi thành công, bị bỏ qua, lỗi và trạng thái từng batch.
- Dùng cơ chế idempotent hoặc run control để tránh tạo trùng khi chạy lại.

### 9.6. Post-load validation và reconciliation

- Kiểm tra bản ghi có tồn tại và đúng field.
- Kiểm tra quan hệ, trạng thái và khả năng sử dụng trong quy trình.
- Đối chiếu số lượng, giá trị, số dư và báo cáo.
- Lưu bằng chứng, sai lệch, owner và sign-off.

## 10. Thiết kế thứ tự tải và dependency

Không thể nạp dữ liệu theo thứ tự tùy ý. Bản ghi con có thể tham chiếu bản ghi cha; chứng từ có thể phụ thuộc master, tài khoản, kho, kỳ kế toán hoặc trạng thái trước đó.

### 10.1. Thứ tự tham khảo

1. Tenant/pháp nhân, tổ chức, company code và calendar.
2. Chart of accounts, currency, unit of measure, tax code và reference data.
3. Warehouse, location, product, customer, supplier và employee (theo phạm vi).
4. BOM, routing, price list, approval matrix và master liên quan.
5. Opening balance, inventory snapshot và tài sản cố định.
6. Chứng từ mở: PO, SO, GR, delivery, invoice, AR/AP và các khoản đang xử lý.
7. Quan hệ chứng từ, lịch sử và attachment.
8. Kiểm tra role, quyền, báo cáo và tích hợp.

Đây là thứ tự khái niệm; sản phẩm và thiết kế đích có thể yêu cầu trình tự khác. Phải có dependency graph và xác nhận từ functional/data lead.

### 10.2. Đồ thị phụ thuộc ví dụ

~~~mermaid
flowchart TD
    A["Pháp nhân / tổ chức / kỳ"] --> B["Tài khoản / tiền tệ / đơn vị"]
    B --> C["Khách hàng / nhà cung cấp / sản phẩm"]
    C --> D["Kho / vị trí / lô / serial"]
    B --> E["Opening balance"]
    C --> F["PO / SO / hợp đồng"]
    D --> G["Tồn kho đầu kỳ"]
    F --> H["GR / delivery / invoice mở"]
    G --> H
    E --> I["Đối soát tài chính"]
    H --> I
~~~

### 10.3. Xử lý vòng phụ thuộc

Một số dữ liệu tham chiếu lẫn nhau, ví dụ customer có default contact và contact tham chiếu customer; employee có manager và manager cũng là employee. Cần chiến lược nạp nhiều bước:

- Nạp bản ghi nền với ID ổn định.
- Cập nhật quan hệ phụ thuộc ở bước sau.
- Hoặc dùng staging/temporary reference được kiểm soát.

Không vô hiệu hóa toàn bộ validation ở production chỉ để giải quyết quan hệ vòng. Nếu cần cơ chế đặc biệt, phải được nhà cung cấp hỗ trợ và có test/approval.

## 11. Quản lý mapping và quy tắc chuyển đổi

### 11.1. Mapping specification

Mỗi mapping cần:

| Trường | Nội dung |
| --- | --- |
| Mapping ID/version | Định danh và phiên bản |
| Source object/field | Bảng, file, API và field nguồn |
| Target object/field | Đối tượng và field đích |
| Transformation rule | Quy tắc đổi mã, kiểu, đơn vị, tiền tệ |
| Default/null handling | Cách xử lý thiếu dữ liệu |
| Validation | Kiểm tra trước và sau chuyển đổi |
| Exception rule | Trường hợp không thể tự chuyển |
| Owner/approver | Chủ dữ liệu và người phê duyệt |
| Test evidence | Test ID, kết quả và run |

### 11.2. Ví dụ mapping

| Source | Target | Quy tắc | Kiểm tra |
| --- | --- | --- | --- |
| LEGACY_ITEM.UOM | ERP_PRODUCT.BASE_UOM | Ánh xạ qua bảng quy đổi UOM đã duyệt | Không có mã UOM ngoài danh mục |
| LEGACY_VENDOR.STATUS | ERP_VENDOR.STATUS | ACTIVE → Active; BLOCKED → On Hold | Không tự mở lại vendor bị khóa |
| LEGACY_AP.CURRENCY | ERP_AP.CURRENCY | Chuẩn hóa mã ISO | Có tỷ giá/định nghĩa tiền tệ hợp lệ |
| LEGACY_WH.BIN | ERP_INVENTORY.LOCATION | Map theo kho và vị trí đích | Location thuộc đúng warehouse |
| LEGACY_GL.ACCOUNT | ERP_GL.ACCOUNT | Mapping theo chart of accounts | Tổng số dư theo tài khoản đối chiếu |

### 11.3. Quản lý thay đổi mapping

Mapping thay đổi giữa các vòng phải có:

- Phiên bản mới và ngày hiệu lực.
- Lý do, người đề xuất và người duyệt.
- Bản ghi/tập dữ liệu bị ảnh hưởng.
- Tác động tới dữ liệu đã nạp ở môi trường test.
- Kế hoạch reset/reload hoặc migration delta.
- Test hồi quy và báo cáo so sánh.

Không sửa mapping rồi chạy lại mà không ghi version; nếu không, không thể giải thích khác biệt giữa hai lần chạy.

## 12. Thiết kế các vòng mock migration

Một chương trình có thể có bốn đến sáu vòng tùy quy mô. Không cần ép số vòng cố định; cần bảo đảm các rủi ro đã được kiểm chứng trước khi cutover.

### 12.1. Mô hình vòng chạy tham khảo

| Vòng | Mục tiêu | Dữ liệu/phạm vi | Kết quả cần có |
| --- | --- | --- | --- |
| **R0 – Technical dry run** | Xác minh kết nối, quyền, script, định dạng và thứ tự | Mẫu nhỏ, vài đối tượng | Runbook kỹ thuật, lỗi truy cập và cấu hình |
| **R1 – Mapping proof** | Chốt quy tắc chuyển đổi và xử lý ngoại lệ | Mẫu có chủ đích, đủ trường hợp biên | Mapping được owner duyệt, defect list |
| **R2 – Representative mock** | Kiểm tra end-to-end và quan hệ nghiệp vụ | Nhiều pháp nhân, trạng thái, quan hệ và dữ liệu lịch sử đại diện | Báo cáo chất lượng, reconciliation, sign-off |
| **R3 – Full-volume test** | Đo throughput, tài nguyên, lỗi và thời gian | Gần toàn bộ volume migrate dự kiến | Capacity/performance result, thời gian forecast |
| **R4 – Cutover rehearsal** | Diễn tập toàn bộ chuỗi chuyển đổi | Snapshot + delta mô phỏng, nhân sự và lịch gần thực tế | Runbook có timestamp, Go/No-Go và recovery evidence |
| **R5 – Final dress rehearsal (nếu cần)** | Xác nhận thay đổi sau R4 và khóa readiness | Phiên bản package/mapping cuối, dữ liệu cập nhật | Chốt baseline cutover, open issue và quyết định cuối |

### 12.2. Điều kiện chuyển vòng

Không chuyển sang vòng tiếp theo chỉ vì đã đến lịch. Cần kiểm tra:

- Lỗi nghiêm trọng của vòng trước đã được xử lý hoặc có quyết định rõ.
- Mapping và quy tắc chuyển đổi đã được owner duyệt.
- Các đối tượng và dependency bắt buộc đã có coverage.
- Dữ liệu thử đủ đại diện cho mục tiêu vòng kế tiếp.
- Script, công cụ và version được khóa.
- Kết quả đối soát có người xác nhận.

### 12.3. Tránh thay đổi quá nhiều biến cùng lúc

Nếu vòng R2 vừa đổi mapping, vừa đổi script, vừa thay dữ liệu nguồn và vừa thay cấu hình ERP, khi kết quả cải thiện hoặc xấu đi sẽ khó xác định nguyên nhân. Cần quản lý version từng thành phần và ghi change log; khi có thể, thay đổi theo nhóm có kiểm soát.

## 13. Mục tiêu, đầu vào và đầu ra cho từng vòng

### 13.1. Template kế hoạch run

| Trường | Nội dung |
| --- | --- |
| Run ID | Mã duy nhất, ví dụ MIG-R3-02 |
| Objective | Câu hỏi cần chứng minh |
| Source snapshot | Nguồn, timestamp, phạm vi và checksum |
| Target environment | Môi trường, ERP version/build |
| Mapping/script version | Phiên bản được dùng |
| Data scope | Đối tượng, pháp nhân, số dòng, dung lượng |
| Preconditions | Master, quyền, môi trường, dependency |
| Execution window | Thời gian bắt đầu/kết thúc và timezone |
| Participants | Data, functional, technical, business, vendor |
| Acceptance criteria | Điều kiện đạt theo chất lượng, thời gian và reconciliation |
| Output/evidence | Log, báo cáo, defect, sign-off |
| Decision | Pass, Pass with action, Fail, Repeat |

### 13.2. Tiêu chí Pass/Fail

Một run có thể được xem là **Pass** khi:

- Phạm vi dữ liệu và snapshot đúng như kế hoạch.
- Tất cả đối tượng trọng yếu được nạp đủ hoặc có ngoại lệ đã duyệt.
- Không có sai lệch nghiêm trọng về số dư, tồn kho, công nợ hoặc quyền.
- Các quan hệ và trạng thái chứng từ trọng yếu hợp lệ.
- Thời gian hoàn tất nằm trong cửa sổ mục tiêu có buffer.
- Lỗi còn lại có mức độ, owner, hạn và quyết định chấp nhận.
- Có sign-off của owner dữ liệu/nghiệp vụ và technical lead theo phạm vi.

**Fail** nếu có sai lệch trọng yếu chưa giải thích, thiếu dữ liệu cốt lõi, không đối soát được, vượt cửa sổ không thể khắc phục hoặc không bảo đảm khả năng khôi phục.

**Pass with action** chỉ dùng khi tiêu chí gate đã đạt và các việc còn lại không làm mất tính hợp lệ của kết quả; phải có owner, hạn và người chấp thuận.

## 14. Đo lường hiệu năng và thời gian migration

### 14.1. Các mốc thời gian phải ghi

- Bắt đầu extract và kết thúc extract.
- Bắt đầu/kết thúc profiling, cleanse và transform.
- Bắt đầu/kết thúc từng object/batch load.
- Thời gian retry, xử lý lỗi và chạy lại.
- Thời gian post-process, index/rebuild và đồng bộ.
- Thời gian đối soát và chờ xác nhận.
- Thời gian tổng từ khi bắt đầu freeze đến khi được phép mở giao dịch.

### 14.2. Metrics hiệu năng

| Metric | Cách tính/ghi nhận | Ý nghĩa |
| --- | --- | --- |
| Rows/sec | Số dòng xử lý / thời gian thực | Throughput |
| MB/sec | Dung lượng xử lý / thời gian | Năng lực truyền và đọc ghi |
| Batch duration | Thời gian mỗi batch | Tìm batch quá lớn/nhỏ |
| CPU/memory/IO | Số liệu tài nguyên theo thời gian | Xác định nghẽn hạ tầng |
| DB lock/wait | Thời gian chờ khóa/transaction | Phát hiện xung đột tải |
| Error rate | Dòng lỗi / tổng dòng xử lý | Chất lượng kỹ thuật |
| Retry count | Số lần retry theo object/batch | Độ ổn định |
| Reconciliation duration | Thời gian đối soát | Ảnh hưởng cửa sổ cutover |
| Recovery duration | Thời gian xử lý khi run thất bại | Khả năng phục hồi |

### 14.3. Phân tích bottleneck

Không tăng concurrency một cách mù quáng. Nhiều worker có thể làm tăng lock, contention, rate limit hoặc tải hệ thống nguồn. Cần kiểm tra:

- Extract bị nghẽn ở truy vấn nguồn, mạng hay giới hạn API?
- Transform bị nghẽn CPU, lookup hoặc xử lý từng dòng?
- Load bị nghẽn validation, index, trigger hay lock?
- Attachment bị nghẽn dung lượng, file scan hay I/O?
- Reconciliation bị nghẽn truy vấn tổng hợp hoặc chờ owner?

Thử nghiệm theo các mức concurrency/batch khác nhau và ghi rõ môi trường, dữ liệu, tài nguyên. Không so sánh throughput giữa hai vòng nếu hạ tầng hoặc cấu hình khác mà không chuẩn hóa.

## 15. Kiểm soát chất lượng và đối soát sau mỗi vòng

Đối soát phải được thiết kế trước khi nạp. Nếu chỉ đến cuối vòng mới nghĩ cách xác minh, có thể không còn dữ liệu nguồn, mapping hoặc log cần thiết.

### 15.1. Các lớp đối soát

| Lớp | Kiểm tra | Ví dụ |
| --- | --- | --- |
| Completeness | Đủ bản ghi thuộc phạm vi chưa? | Số invoice mở nguồn và đích |
| Uniqueness | Có tạo trùng hoặc mất tính duy nhất không? | Supplier code, event ID |
| Referential integrity | Quan hệ cha-con và tham chiếu hợp lệ? | Invoice tham chiếu PO/GR |
| Field-level accuracy | Giá trị field có đúng sau transform? | UOM, currency, tax code |
| Status/state | Trạng thái có ánh xạ đúng? | PO open/partial/closed |
| Financial reconciliation | Tổng số dư và giá trị có khớp? | GL, AR, AP theo pháp nhân/tiền tệ |
| Inventory reconciliation | Số lượng và giá trị tồn có khớp? | Kho, vị trí, lô, serial |
| Operational validation | Giao dịch đích có thực hiện được? | Tạo invoice từ GR đã nạp |
| Security validation | Quyền và phạm vi truy cập có đúng? | Role, company scope |

### 15.2. Công thức đối soát

Với một chỉ tiêu tổng hợp:

\[
\text{Variance} = \text{Target total} - \text{Source expected total}
\]

Tỷ lệ chênh lệch (khi mẫu số khác 0):

\[
\text{Variance \%} =
\frac{|\text{Variance}|}{|\text{Source expected total}|}
\times 100\%
\]

Không chỉ dùng tổng toàn hệ thống. Cần phân rã theo pháp nhân, tài khoản, tiền tệ, kho, loại chứng từ và trạng thái để phát hiện sai lệch triệt tiêu lẫn nhau.

### 15.3. Ví dụ đối soát inventory

Giả sử snapshot nguồn của kho K01 có:

- 1.000 chiếc SKU-A tại vị trí A01.
- 500 chiếc SKU-B tại vị trí B01.
- 40 chiếc SKU-C đang giữ QC.

ERP đích sau nạp phải có đúng các số lượng, trạng thái và vị trí tương ứng theo quy tắc mapping. Nếu tổng toàn kho vẫn là 1.540 nhưng 40 chiếc QC bị chuyển nhầm sang trạng thái Available, tổng số không sai nhưng kiểm soát nghiệp vụ sai. Vì vậy phải đối soát theo **SKU + kho + vị trí + lô/serial + trạng thái**.

### 15.4. Ví dụ đối soát tài chính

Giả sử AP mở theo VND của VN01:

| Chỉ tiêu | Nguồn | Đích | Chênh lệch |
| --- | ---: | ---: | ---: |
| Số hóa đơn mở | 1.250 | 1.250 | 0 |
| Tổng công nợ | 18.500.000.000 | 18.500.000.000 | 0 |
| Số hóa đơn thiếu tham chiếu | 0 | 0 | 0 |

Đây chỉ là ví dụ. Đối soát thật cần xét cả tiền tệ, tài khoản, hạn thanh toán, vendor, chứng từ gốc, credit note, khoản thanh toán một phần và kỳ kế toán.

## 16. Quản lý lỗi, ngoại lệ và vòng lặp khắc phục

### 16.1. Phân loại lỗi

- **Source data issue:** dữ liệu nguồn thiếu, trùng hoặc sai.
- **Mapping issue:** quy tắc ánh xạ hoặc default không đúng.
- **Transformation issue:** script chuyển đổi sai kiểu, đơn vị, tiền tệ hoặc trạng thái.
- **Target configuration issue:** ERP đích thiếu danh mục, kỳ, quyền hoặc tham số.
- **Dependency issue:** thiếu master cha, API, tài khoản hoặc thành phần tích hợp.
- **Performance issue:** timeout, lock, memory, storage hoặc throughput thấp.
- **Reconciliation issue:** tổng số, số dư hoặc quan hệ không khớp.
- **Operational issue:** sai thứ tự, thiếu người xác nhận hoặc runbook không rõ.

### 16.2. Defect/exception log

| Trường | Nội dung |
| --- | --- |
| Defect ID | Mã duy nhất |
| Run ID | Vòng chạy phát hiện |
| Object/source key | Đối tượng và khóa nguồn |
| Error category/code | Loại và mã lỗi |
| Severity | Critical/High/Medium/Low |
| Root cause | Nguyên nhân gốc hoặc trạng thái điều tra |
| Resolution | Sửa nguồn, mapping, script, config hoặc xử lý thủ công |
| Owner/due date | Người xử lý và hạn |
| Retest run | Vòng chạy xác nhận sửa |
| Evidence/approval | Bằng chứng và người chấp nhận |

### 16.3. Nguyên tắc xử lý

- Không xóa bản ghi lỗi khỏi báo cáo để tăng tỷ lệ thành công.
- Giữ nguyên source key và target key để truy vết.
- Phân biệt lỗi dữ liệu nguồn với lỗi script.
- Mọi sửa dữ liệu nguồn phải có owner và audit.
- Sau sửa mapping/script, chạy lại tập bị ảnh hưởng và regression cần thiết.
- Nếu loại bản ghi khỏi phạm vi, phải có phê duyệt và báo cáo tác động.

### 16.4. Quarantine thay vì âm thầm bỏ qua

Các bản ghi không thể chuyển đổi có thể đưa vào vùng quarantine với lý do, source key, dữ liệu đã che phù hợp, owner và hành động tiếp theo. Không nạp bản ghi sai vào ERP chỉ để đủ số lượng; cũng không bỏ qua mà không ghi nhận.

## 17. Delta migration và kiểm soát thay đổi sau snapshot

Sau một lần snapshot, hệ thống nguồn có thể tiếp tục phát sinh giao dịch. Cutover thật thường cần tải phần thay đổi từ snapshot đến thời điểm freeze, gọi là delta.

### 17.1. Các cách bắt delta

- **Timestamp/watermark:** lấy bản ghi có modified timestamp sau mốc.
- **Change Data Capture (CDC):** đọc log thay đổi hoặc cơ chế CDC được hỗ trợ.
- **Transaction/event log:** lấy sự kiện theo sequence/offset.
- **Re-extract theo khóa:** truy xuất lại phạm vi thay đổi theo batch hoặc đối tượng.

Mỗi cách có giới hạn. Timestamp có thể bỏ sót khi đồng hồ lệch, cập nhật không đổi trường timestamp hoặc giao dịch commit muộn; CDC cần quản lý offset và retention; event log cần chống trùng và thứ tự.

### 17.2. Quy tắc delta

- Chốt snapshot watermark và cách xác định thời điểm.
- Ghi lại các giao dịch phát sinh, sửa, hủy và đảo.
- Xác định thứ tự áp dụng và dependency.
- Dùng source key/event ID để phát hiện trùng.
- Có cách xử lý update/delete, không chỉ insert.
- Đối soát delta riêng và tổng sau khi hợp nhất snapshot + delta.
- Có quy tắc freeze và xử lý giao dịch đến muộn.

### 17.3. Ví dụ delta

Snapshot lúc 20:00 có 1.000 PO mở. Trong thời gian diễn tập đến 22:00:

- Tạo mới 12 PO.
- Sửa 8 PO.
- Hủy 3 PO.
- Nhận hàng một phần cho 15 PO.

Delta phải thể hiện đúng thay đổi theo khóa và trạng thái. Không thể chỉ nạp thêm 12 PO mới rồi giữ nguyên các bản ghi đã sửa/hủy ở snapshot. Nếu có GR phát sinh, cần bảo đảm master, PO và kho liên quan đã có trong đích.

## 18. Idempotency, restart và khả năng chạy lại

Rehearsal nhiều vòng cần reset hoặc chạy lại. Nếu script không idempotent, mỗi lần retry có thể tạo thêm khách hàng, hóa đơn, số dư hoặc phiếu nhận.

### 18.1. Các cơ chế cần có

- External/source key được lưu để đối chiếu.
- Migration run ID và object/batch ID.
- Upsert theo khóa đã được phê duyệt hoặc cơ chế create-once.
- Bảng kiểm soát trạng thái batch và checkpoint.
- Khóa chống lặp cho event/giao dịch.
- Log số bản ghi đã commit trước khi lỗi.
- Quy tắc resume từ checkpoint hoặc reset có kiểm soát.

### 18.2. Ba kiểu chạy lại

| Kiểu | Khi dùng | Điều kiện |
| --- | --- | --- |
| **Retry batch** | Một batch thất bại do lỗi tạm thời | Xác minh chưa commit một phần hoặc có idempotency |
| **Resume from checkpoint** | Job có checkpoint đáng tin | Checkpoint, sequence và trạng thái được kiểm tra |
| **Reset and reload** | Môi trường test cần nạp lại từ đầu | Có quy trình reset, backup và xác nhận không ảnh hưởng dữ liệu khác |

Không xóa toàn bộ bảng đích để reset nếu môi trường dùng chung với nhóm test khác hoặc có dữ liệu cần giữ. Mọi thao tác reset phải nằm trong phạm vi môi trường được phép và có xác nhận.

## 19. Cutover rehearsal: diễn tập toàn bộ chuyển đổi

Cutover rehearsal kiểm tra khả năng phối hợp của con người, hệ thống, dữ liệu và quyết định. Một lần full-volume load riêng lẻ chưa phải cutover rehearsal nếu chưa mô phỏng freeze, delta, đối soát, Go/No-Go và mở vận hành.

### 19.1. Các bước điển hình

1. Xác nhận readiness, người trực và kênh điều phối.
2. Thông báo freeze và dừng giao dịch theo phạm vi.
3. Chốt snapshot cuối, watermark và backup.
4. Trích xuất dữ liệu còn lại và delta.
5. Profile/transform theo mapping đã khóa.
6. Nạp theo thứ tự dependency.
7. Chạy kiểm tra số lượng, giá trị, quan hệ và trạng thái.
8. Đối soát tồn kho, GL, AR/AP, tài sản và giao dịch mở.
9. Kiểm tra role, tích hợp, batch và báo cáo trọng yếu.
10. Business Owner/Data Owner ký xác nhận.
11. Ban chỉ đạo hoặc người có thẩm quyền quyết định Go/No-Go.
12. Mở hệ thống, giám sát hypercare hoặc kích hoạt recovery plan.

### 19.2. Runbook có timestamp

| Mốc | Hoạt động | Owner | Tiêu chí hoàn tất | Thời gian thực tế |
| --- | --- | --- | --- | --- |
| T-1 | Kiểm tra readiness và backup | Technical Lead | Backup được xác nhận | Ghi tại rehearsal |
| T0 | Freeze nguồn | Business/Operations | Không còn giao dịch ngoài quy trình freeze | Ghi timestamp |
| T+1 | Extract snapshot/delta | Data Lead | Manifest, watermark, checksum | Ghi timestamp |
| T+2 | Transform và load | Migration Lead | Batch hoàn tất, lỗi được phân loại | Ghi timestamp |
| T+3 | Reconciliation | Data Owner/Finance | Sai lệch trong ngưỡng và có sign-off | Ghi timestamp |
| T+4 | Test nghiệp vụ/tích hợp | Functional/Integration | Test trọng yếu đạt | Ghi timestamp |
| T+5 | Go/No-Go | Sponsor/Steering | Quyết định được ghi nhận | Ghi timestamp |
| T+6 | Mở vận hành/hypercare | Operations | Monitoring và support sẵn sàng | Ghi timestamp |

Các mốc T+1...T+6 chỉ biểu thị thứ tự, không phải số giờ cố định. Rehearsal phải ghi thời gian thực tế và so với cửa sổ được duyệt.

### 19.3. Tiêu chí Go/No-Go

**Go** khi:

- Phạm vi và snapshot đúng.
- Dữ liệu trọng yếu đầy đủ, chính xác và có đối soát.
- Các chênh lệch nằm trong ngưỡng đã được owner phê duyệt.
- Tích hợp, quyền và giao dịch đầu cuối trọng yếu hoạt động.
- Thời gian hoàn tất còn buffer cần thiết.
- Đội vận hành, hỗ trợ và monitoring sẵn sàng.

**No-Go** khi:

- Không xác định được nguồn sự thật hoặc snapshot/delta bị thiếu.
- Sai lệch tài chính/tồn kho trọng yếu chưa giải thích.
- Dữ liệu hoặc quyền nhạy cảm bị lộ/áp dụng sai.
- Tích hợp quan trọng có nguy cơ mất/trùng giao dịch.
- Migration vượt cửa sổ hoặc không còn thời gian xác minh.
- Không có người chịu trách nhiệm quyết định hoặc phương án khôi phục khả thi.

## 20. Kế hoạch khôi phục khi migration thất bại

### 20.1. Các tình huống

- Job lỗi giữa chừng và đã nạp một phần.
- Nạp trùng khi retry.
- Mapping sai làm sai trạng thái hoặc giá trị.
- Snapshot/delta thiếu hoặc không nhất quán.
- Hệ thống đích lỗi sau khi nạp.
- Đối soát thất bại hoặc không có người ký.
- Cửa sổ cutover hết trước khi hoàn tất.

### 20.2. Các lựa chọn phục hồi

| Lựa chọn | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Retry batch | Lỗi tạm thời, batch có idempotency | Kiểm tra commit một phần |
| Resume checkpoint | Có checkpoint tin cậy | Trạng thái nguồn/đích không lệch |
| Reset target test | Môi trường rehearsal được phép reset | Không xóa dữ liệu ngoài phạm vi |
| Reload object | Lỗi giới hạn ở một object | Quan hệ downstream và duplicate |
| Corrective migration | Mapping hoặc transform cần sửa | Version, audit và regression |
| Rollback/restore | Cần khôi phục môi trường/đích theo kế hoạch | Mất giao dịch sau snapshot và consistency |
| No-Go/continue old system | Không thể hoàn tất an toàn trong cửa sổ | Kéo dài hệ thống cũ, đồng bộ và truyền thông |

### 20.3. Bảo toàn giao dịch

Nếu cutover đã freeze nguồn nhưng đích không sẵn sàng, phải có quyết định về việc giữ freeze hay mở lại hệ thống cũ. Nếu mở lại, cần ghi nhận mọi giao dịch phát sinh sau mốc snapshot để đưa vào delta tiếp theo. Không để cả hệ thống cũ và mới cùng ghi giao dịch mà không có quy tắc phân định nguồn sự thật.

## 21. RACI và vai trò trong migration rehearsal

| Hoạt động | Sponsor/Steering | PMO/Migration Manager | Data Owner | Data/ETL Lead | Functional/Integration | Operations |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Chốt phạm vi và tiêu chí | A | R | C | C | C | C |
| Xác nhận nguồn và chất lượng | I | C | A/R | R | C | I |
| Phê duyệt mapping | I | C | A | R | R/C | I |
| Chuẩn bị công cụ và script | I | C | C | A/R | C | C |
| Chạy rehearsal | I | A | C | R | R | R |
| Đối soát dữ liệu | I | C | A/R | R | C | I |
| Xử lý defect kỹ thuật | I | C | C | A/R | R | C |
| Quyết định Go/No-Go | A | R | C | C | C | C |
| Cutover và bàn giao | A | R | R | R | R | R |

RACI là mẫu; dự án phải xác định một A duy nhất cho từng quyết định. Data Owner chịu trách nhiệm xác nhận dữ liệu thuộc miền của mình; Migration Manager điều phối; Sponsor/Steering quyết định Go/No-Go theo điều lệ.

## 22. KPI và báo cáo sau mỗi vòng

### 22.1. KPI gợi ý

| KPI | Công thức/cách đo | Ý nghĩa |
| --- | --- | --- |
| Migration completeness | Số bản ghi được nạp hợp lệ / số bản ghi trong phạm vi | Độ đầy đủ |
| Transformation success rate | Số bản ghi transform đạt / số bản ghi xử lý | Chất lượng transform |
| Load success rate | Số bản ghi nạp thành công / số bản ghi gửi nạp | Độ ổn định load |
| Reconciliation variance | Chênh lệch nguồn–đích theo chỉ tiêu | Độ chính xác |
| Rows/sec | Dòng nạp / giây | Throughput |
| Total migration duration | Thời gian từ extract tới xác nhận đối soát | Khả năng đáp ứng cutover |
| Exception rate | Bản ghi ngoại lệ / tổng bản ghi | Chất lượng dữ liệu |
| Retry/duplicate rate | Số retry hoặc duplicate / tổng batch/giao dịch | Khả năng chạy lại an toàn |
| Manual remediation hours | Giờ xử lý thủ công | Chi phí vận hành và chất lượng nguồn |
| Cutover buffer remaining | Cửa sổ còn lại sau các bước bắt buộc | Dư địa xử lý sự cố |

### 22.2. Báo cáo vòng chạy

Mỗi báo cáo nên có:

- Run ID, snapshot, environment, mapping/script version.
- Phạm vi và số lượng/dung lượng theo object.
- Thời gian từng bước và tổng thời gian.
- Tỷ lệ success/failure/skip/quarantine.
- Đối soát theo pháp nhân, tài khoản, kho, tiền tệ và trạng thái.
- Defect, nguyên nhân gốc, owner và hạn.
- Tài nguyên, bottleneck và đề xuất tối ưu.
- Rủi ro còn mở và quyết định vòng kế tiếp.

### 22.3. Không so sánh KPI thiếu chuẩn hóa

So sánh giữa hai vòng chỉ có ý nghĩa khi biết thay đổi về volume, cấu hình, concurrency, hạ tầng, mapping, nguồn dữ liệu và cách đo. Nếu R2 dùng 100.000 dòng trên môi trường nhỏ, R3 dùng 2 triệu dòng trên môi trường lớn, throughput không thể so trực tiếp nếu không chuẩn hóa điều kiện.

## 23. Tình huống tổng hợp: nhiều vòng cho migration P2P và inventory

### 23.1. Bối cảnh giả định

Một doanh nghiệp có hai pháp nhân và ba kho, triển khai ERP mới. Phạm vi migration gồm supplier, item, PO mở, tồn kho theo lô, AP invoice mở và GL opening balance. Kế hoạch rehearsal:

- R1 dùng 5% dữ liệu để kiểm tra mapping.
- R2 dùng dữ liệu đại diện của cả hai pháp nhân và đủ trạng thái.
- R3 dùng toàn bộ volume trong phạm vi migrate cộng 15% tăng trưởng dự kiến.
- R4 diễn tập freeze, snapshot, delta, load, reconciliation và Go/No-Go.

Kết quả R2 phát hiện 2% mã đơn vị tính chưa map và một số PO nhận một phần không giữ đúng lượng còn mở. R3 cho thấy job tồn kho nạp nhanh nhưng đối soát theo lô mất nhiều thời gian hơn dự kiến. R4 cho thấy delta AP chưa bắt được một số hóa đơn sửa sau snapshot.

### 23.2. Cách xử lý

1. **Đơn vị tính:** chủ dữ liệu xác nhận mapping; không dùng default tùy tiện. Bổ sung test cho đơn vị thay thế và quy đổi.
2. **PO nhận một phần:** sửa quy tắc chuyển trạng thái và lượng còn mở; kiểm tra PO, GR, invoice và số lượng chưa giao.
3. **Đối soát tồn kho:** tối ưu truy vấn theo kho/lô/trạng thái nhưng vẫn giữ độ chi tiết; không chỉ đối chiếu tổng toàn kho.
4. **Delta AP:** xác định watermark và nguồn thay đổi; bổ sung CDC hoặc cơ chế re-extract theo modified timestamp có kiểm soát; test update, cancel và commit muộn.
5. **Chạy lại:** tăng version mapping/script, ghi defect và chạy lại tập dữ liệu bị ảnh hưởng, sau đó regression end-to-end.
6. **Readiness:** chỉ chốt cutover khi R3 đạt volume/thời gian và R4 chứng minh delta, reconciliation, recovery cùng quy trình quyết định.

### 23.3. Bài học

R1 có thể đạt nhưng không có nghĩa R2/R3 sẽ đạt. Một vòng mẫu nhỏ không phát hiện bottleneck; một vòng full-volume không tự chứng minh delta đúng; một cutover rehearsal không đạt nếu chưa có đủ owner xác nhận. Cần dùng kết quả từng vòng để nâng độ tin cậy, không chỉ đánh dấu hoàn thành số vòng.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chạy một lần với dữ liệu nhỏ | Bỏ sót lỗi quan hệ và hiệu năng | Nhiều vòng theo mục tiêu và volume |
| Lấy mẫu ngẫu nhiên đơn giản | Thiếu trường hợp biên và ngoại lệ | Kết hợp mẫu phân tầng, có chủ đích và boundary |
| Chỉ đếm tổng bản ghi | Bỏ sót sai trạng thái, sai quan hệ và sai giá trị | Đối soát nhiều lớp, chi tiết theo chiều |
| Dùng dữ liệu production không masking | Rủi ro lộ dữ liệu và vi phạm chính sách | Synthetic hoặc masking có kiểm soát |
| Chỉ đo thời gian load | Bỏ qua extract, transform, đối soát và chờ sign-off | Đo toàn chuỗi cutover |
| Tăng concurrency để rút ngắn thời gian | Lock, timeout và tải hệ thống nguồn tăng | Benchmark có kiểm soát và tìm bottleneck |
| Không version hóa mapping | Không giải thích được khác biệt giữa các vòng | Mapping/script version và change log |
| Retry không idempotent | Tạo chứng từ, master hoặc số dư trùng | Source key, run ID, checkpoint và chống lặp |
| Bỏ qua bản ghi lỗi | Tỷ lệ thành công giả tạo, thiếu dữ liệu | Quarantine, owner và quyết định loại bỏ |
| Không test delta | Mất thay đổi sau snapshot | Rehearsal snapshot + delta, update/delete |
| Chỉ đối soát tổng toàn công ty | Chênh lệch giữa kho/tài khoản có thể triệt tiêu | Đối soát theo pháp nhân và chiều chi tiết |
| Không diễn tập recovery | Không biết xử lý khi job lỗi giữa chừng | Test retry, resume, reset và restore |
| Không ghi thời gian chờ phê duyệt | Cutover forecast thiếu thực tế | Ghi timestamp và thời gian quyết định |
| Coi mock migration là production migration | Đánh giá quá mức mức sẵn sàng | Phân biệt run type và bằng chứng |

## 25. Checklist nghiệm thu kế hoạch rehearsal

- [ ] Phạm vi migrate/archive/retire được owner xác nhận.
- [ ] Có inventory đối tượng, nguồn sự thật, volume hiện tại và volume dự kiến.
- [ ] Bộ dữ liệu đại diện bao gồm pháp nhân, trạng thái, giá trị, quan hệ và ngoại lệ.
- [ ] Dữ liệu test được synthetic hoặc masking theo chính sách.
- [ ] Có full-volume target, tăng trưởng, peak, concurrency và dung lượng tệp.
- [ ] Mapping có version, owner, quy tắc default/null và test.
- [ ] Có dependency graph và thứ tự tải được xác nhận.
- [ ] Mỗi vòng có Run ID, mục tiêu, đầu vào, tiêu chí và đầu ra.
- [ ] Đã chạy representative mock và full-volume test phù hợp.
- [ ] Đo thời gian extract/transform/load/reconcile và tài nguyên.
- [ ] Đối soát completeness, uniqueness, relation, field, status, tài chính và tồn kho.
- [ ] Lỗi có severity, root cause, owner, hạn và retest run.
- [ ] Có delta capture, watermark, update/delete và chống trùng.
- [ ] Script có retry/resume/reset được kiểm soát và idempotency.
- [ ] Cutover rehearsal mô phỏng freeze, snapshot, delta, load, validation và Go/No-Go.
- [ ] Recovery plan đã được thử theo mức rủi ro.
- [ ] Có sign-off của Data Owner, Finance, Operations và chủ quy trình.
- [ ] Các rủi ro còn mở có quyết định, người chịu trách nhiệm và hạn xử lý.

**Nguyên tắc cần nhớ:** chạy thử nhiều vòng không phải để có nhiều biên bản, mà để từng bước chứng minh migration có thể **chuyển đúng dữ liệu, giữ đúng quan hệ và trạng thái, xử lý được khối lượng dự kiến, hoàn tất trong cửa sổ cutover và phục hồi có kiểm soát khi thất bại**. Dữ liệu đại diện giúp kiểm tra chiều sâu nghiệp vụ; full-volume test giúp kiểm tra năng lực xử lý; cutover rehearsal kết hợp cả hai với con người, lịch và quyết định vận hành. Chỉ khi kết quả được đo, đối soát và owner xác nhận, kế hoạch di chuyển mới đủ cơ sở để đưa vào production.
