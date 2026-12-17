# Vai trò process owner, key user, data owner, IT và đối tác trong triển khai ERP

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **người chịu trách nhiệm về quy trình**, **người đại diện sử dụng**, **người sở hữu dữ liệu**, **đội công nghệ thông tin** và **đối tác triển khai**.
2. Giao quyền quyết định và trách nhiệm thực thi trong các công việc như khảo sát chênh lệch (fit-gap), cấu hình, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử và chuyển đổi hệ thống.
3. Dùng ma trận RACI, tiêu chí nghiệm thu và bằng chứng bàn giao để xử lý trường hợp nhiều bên cùng tham gia một đầu việc.
4. Nhận diện xung đột trách nhiệm và đề xuất cơ chế phối hợp, chuyển cấp quyết định trước khi chúng gây chậm tiến độ hoặc rủi ro vận hành.

Trong phạm vi **ERP_IMPLEMENTATION**, triển khai ERP là quá trình từ lựa chọn giải pháp, khảo sát hiện trạng và chênh lệch, thiết kế quy trình đích đến cấu hình, tích hợp, phân quyền, chuyển đổi dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. ERP kết nối nhiều bộ phận nên một chức năng chạy đúng trên phần mềm **chưa đủ** để khẳng định quy trình đã sẵn sàng hoạt động. Cần biết ai xác nhận nhu cầu nghiệp vụ, ai phê duyệt chất lượng dữ liệu, ai chịu trách nhiệm kỹ thuật và ai có quyền chấp nhận kết quả.

## 1. Nguyên tắc phân vai: sở hữu kết quả khác với thực hiện công việc

Một dự án thường có nhiều người cùng tham gia thiết kế và kiểm thử, nhưng **mỗi quyết định phải có đầu mối chịu trách nhiệm rõ ràng**. Ví dụ, đối tác có thể viết chương trình chuyển đổi dữ liệu, IT vận hành chương trình, key user đối chiếu một số trường hợp, còn data owner mới là người xác nhận ý nghĩa và chất lượng dữ liệu thuộc lĩnh vực mình phụ trách.

Ba câu hỏi nên được trả lời cho mọi hạng mục:

- **Ai chịu trách nhiệm cuối cùng về kết quả?** Người này có quyền phê duyệt hoặc yêu cầu sửa, kể cả khi không trực tiếp thao tác.
- **Ai trực tiếp thực hiện và tạo bằng chứng?** Có thể có nhiều người phối hợp làm.
- **Ai phải được tham vấn hoặc thông báo?** Người tham vấn cần cung cấp ý kiến trước quyết định; người được thông báo cần biết kết quả để triển khai phần việc tiếp theo.

Trong hệ thống quản trị dự án thực tế còn có sponsor, ban chỉ đạo, quản lý dự án (PM), kiểm soát nội bộ và các trưởng bộ phận. Bài này tập trung vào **năm vai trò chuyên môn**; các quyết định vượt quyền về ngân sách, tiến độ tổng thể hoặc chấp nhận rủi ro doanh nghiệp phải được chuyển lên cấp phê duyệt đã quy định trong điều lệ dự án.

## 2. Năm vai trò và ranh giới trách nhiệm

### 2.1. Process owner — Chủ sở hữu quy trình nghiệp vụ

**Process owner** chịu trách nhiệm về hiệu quả và tính đúng đắn của **quy trình từ đầu đến cuối** (end-to-end), chẳng hạn từ nhận đơn bán hàng đến thu tiền, hoặc từ đề nghị mua hàng đến thanh toán. Đây thường là người quản lý có quyền quyết định cách vận hành quy trình xuyên phòng ban.

**Nhiệm vụ chính:**

- Xác định mục tiêu kinh doanh, chỉ số quy trình, kiểm soát nội bộ và các quy tắc nghiệp vụ cần giữ.
- Dẫn dắt quyết định **chuẩn hóa quy trình theo ERP** hay yêu cầu thay đổi giải pháp sau khi phân tích fit-gap; giải thích lý do, lợi ích và tác động của ngoại lệ.
- Phê duyệt thiết kế quy trình đích (to-be), điểm bàn giao giữa các bộ phận, vai trò nghiệp vụ và quy trình xử lý ngoại lệ.
- Bảo đảm có người dùng tham gia hội thảo, kiểm thử UAT, đào tạo và chuẩn bị vận hành.
- Xác nhận **nghiệm thu nghiệp vụ** dựa trên các kịch bản end-to-end và tiêu chí chấp nhận đã thống nhất; đưa ra đánh giá sẵn sàng vận hành.

**Ranh giới:** Process owner không thay IT xác nhận chất lượng tích hợp, không thay data owner phê duyệt việc đối soát dữ liệu và không nên tự phê duyệt một thay đổi làm tăng ngân sách vượt thẩm quyền dự án.

**Đầu ra điển hình:** sơ đồ quy trình to-be, bộ quy tắc nghiệp vụ, quyết định xử lý fit-gap, tiêu chí UAT, biên bản chấp nhận nghiệp vụ và kế hoạch chuyển đổi cách làm việc.

### 2.2. Key user — Người dùng nòng cốt, đại diện nghiệp vụ

**Key user** hiểu nghiệp vụ thực tế và có đủ thời gian làm việc trong dự án. Họ là cầu nối hai chiều giữa đội dự án và người dùng cuối: mô tả chính xác hiện trạng, thử quy trình mới rồi hỗ trợ đồng nghiệp sử dụng.

**Nhiệm vụ chính:**

- Cung cấp tình huống thực tế, quy tắc xử lý, mẫu chứng từ và ngoại lệ khi khảo sát as-is/fit-gap.
- Cùng process owner kiểm tra bản thiết kế, bản mẫu (prototype) và cấu hình trên dữ liệu phù hợp.
- Viết hoặc rà soát ca kiểm thử theo vai trò; thực hiện UAT, ghi nhận lỗi có bước tái hiện, kết quả thực tế và kết quả mong đợi.
- Hỗ trợ làm sạch dữ liệu, kiểm tra mẫu dữ liệu đã di chuyển và đối chiếu các giao dịch quan trọng.
- Soạn hướng dẫn thao tác, đào tạo người dùng cuối, hỗ trợ tiếp nhận vướng mắc trong giai đoạn hypercare.

**Ranh giới:** Key user được quyền phát hiện lỗi, đề nghị thay đổi và xác nhận kết quả kiểm thử mình thực hiện, nhưng **không mặc nhiên có quyền** phê duyệt quy trình, ngoại lệ kiểm soát, chất lượng toàn bộ dữ liệu hoặc quyết định go-live thay người sở hữu tương ứng.

**Đầu ra điển hình:** danh sách tình huống nghiệp vụ, kịch bản và bằng chứng UAT, danh sách lỗi, tài liệu thao tác, danh sách người dùng đã được đào tạo.

### 2.3. Data owner — Chủ sở hữu dữ liệu

**Data owner** là đầu mối nghiệp vụ chịu trách nhiệm về định nghĩa, quy tắc, chất lượng và quyền sử dụng **một miền dữ liệu cụ thể**: khách hàng, nhà cung cấp, vật tư, tài khoản kế toán, số dư phải thu, hàng tồn kho... Một doanh nghiệp có thể có nhiều data owner; người sở hữu khách hàng có thể khác người sở hữu công nợ.

**Nhiệm vụ chính:**

- Xác định nguồn dữ liệu được tin cậy, định nghĩa trường dữ liệu, mã chuẩn, quy tắc trùng lặp và quy tắc làm sạch.
- Phê duyệt bản đối chiếu trường dữ liệu nguồn–đích (mapping), quy tắc biến đổi và ngoại lệ được phép.
- Phân công người làm sạch dữ liệu, quyết định xử lý bản ghi sai hoặc thiếu, cùng IT và đối tác lập các đợt chạy thử di chuyển.
- Quy định cách **đối soát**: số lượng bản ghi, tổng giá trị, các nhóm nghiệp vụ quan trọng, mẫu có rủi ro cao và sai lệch cho phép.
- Ký xác nhận dữ liệu thuộc phạm vi mình quản lý sau khi đã xem báo cáo đối soát, các ngoại lệ và biện pháp khắc phục.

**Ranh giới:** Data owner không nhất thiết là nhân viên quản trị cơ sở dữ liệu (DBA), người viết ETL hay người vận hành máy chủ. IT và đối tác có thể xây đường ống dữ liệu nhưng không tự quyết định hai khách hàng có phải một pháp nhân hoặc một khoản công nợ có hợp lệ hay không.

**Đầu ra điển hình:** từ điển dữ liệu, bộ quy tắc làm sạch, mapping được duyệt, danh sách ngoại lệ, báo cáo đối soát và biên bản chấp nhận dữ liệu.

### 2.4. IT — Đầu mối kỹ thuật và vận hành hệ thống

**IT** chịu trách nhiệm về tính an toàn, khả dụng, khả năng tích hợp và khả năng vận hành bền vững của giải pháp. Tùy mô hình doanh nghiệp, IT có thể bao gồm kiến trúc hệ thống, tích hợp, an toàn thông tin, quản trị định danh, hạ tầng và hỗ trợ ứng dụng.

**Nhiệm vụ chính:**

- Thẩm định kiến trúc, môi trường phát triển/kiểm thử/sản xuất, kết nối hệ thống, yêu cầu hiệu năng, giám sát, sao lưu và khôi phục.
- Thiết kế hoặc kiểm tra cơ chế tích hợp: API, trao đổi tệp, luồng đồng bộ, nhật ký giao dịch, cách xử lý lỗi và chạy lại.
- Triển khai kiểm soát truy cập theo ma trận quyền **đã được nghiệp vụ phê duyệt**; kiểm tra xung đột nhiệm vụ (segregation of duties, SoD), quyền nhạy cảm và tài khoản kỹ thuật.
- Cùng đối tác xây dựng, chạy và kiểm chứng di chuyển dữ liệu, tích hợp và kiểm thử hệ thống (SIT).
- Chuẩn bị quy trình triển khai sản xuất, giám sát, kế hoạch quay lui (rollback), hỗ trợ sự cố và tiếp nhận tài liệu vận hành từ đối tác.

**Ranh giới:** IT không tự xác định chính sách chiết khấu, điều kiện phê duyệt đơn hàng, nghĩa vụ nghiệp vụ của một người dùng hoặc ý nghĩa của một trường dữ liệu. Những điều này cần đầu mối nghiệp vụ/data owner xác nhận.

**Đầu ra điển hình:** kiến trúc kỹ thuật, thiết kế tích hợp, ma trận phân quyền đã triển khai và kiểm tra, báo cáo SIT, kế hoạch cutover/rollback, runbook và biên bản bàn giao vận hành.

### 2.5. Đối tác triển khai — Đơn vị tư vấn và thực thi theo hợp đồng

**Đối tác** đóng góp phương pháp triển khai, kiến thức sản phẩm ERP và năng lực cấu hình, phát triển, tích hợp, kiểm thử, chuyển đổi dữ liệu. Mức trách nhiệm cụ thể phải phản ánh hợp đồng, phạm vi công việc (SOW), tiêu chí bàn giao và cơ chế quản lý thay đổi.

**Nhiệm vụ chính:**

- Tổ chức khảo sát, mô tả fit-gap, trình bày giải pháp chuẩn và phương án đáp ứng các yêu cầu đã được ưu tiên.
- Cấu hình hệ thống, xây chức năng mở rộng/tích hợp được phê duyệt; cung cấp tài liệu thiết kế và hướng dẫn cấu hình.
- Thực hiện công cụ chuyển đổi, phối hợp chạy thử dữ liệu, kiểm thử kỹ thuật và sửa lỗi thuộc phạm vi cam kết.
- Hỗ trợ key user thực hiện UAT, đào tạo, cutover, hypercare và chuyển giao kiến thức cho IT/đơn vị vận hành.
- Báo cáo minh bạch tiến độ, giới hạn kỹ thuật, giả định, phụ thuộc, sai lệch và tác động của yêu cầu thay đổi.

**Ranh giới:** Đối tác có thể đề xuất phương án và cung cấp bằng chứng hoàn thành, nhưng **không được tự nghiệm thu thay doanh nghiệp** về quy trình nghiệp vụ, chất lượng dữ liệu hoặc rủi ro vận hành. Việc một cấu hình đúng tài liệu thiết kế cũng không thay thế UAT của khách hàng.

**Đầu ra điển hình:** báo cáo fit-gap, tài liệu thiết kế/thiết lập hệ thống, mã và cấu hình bàn giao theo thỏa thuận, kết quả kiểm thử, tài liệu đào tạo, tài liệu chuyển giao và danh mục tồn đọng sau go-live.

### Bảng phân biệt nhanh

| Vai trò | Câu hỏi phải trả lời được | Loại xác nhận tiêu biểu |
|---|---|---|
| **Process owner** | “Quy trình mới có đúng mục tiêu và kiểm soát nghiệp vụ?” | Duyệt to-be và nghiệm thu quy trình/UAT |
| **Key user** | “Người dùng có thực hiện được công việc thực tế, kể cả ngoại lệ?” | Xác nhận ca kiểm thử đã chạy, lỗi và tài liệu thao tác |
| **Data owner** | “Dữ liệu có đúng nghĩa, đầy đủ và đối soát đạt yêu cầu?” | Duyệt mapping, quy tắc làm sạch và đối soát |
| **IT** | “Giải pháp có an toàn, kết nối ổn định và vận hành được?” | Xác nhận thiết kế kỹ thuật, SIT, phân quyền kỹ thuật và cutover |
| **Đối tác** | “Hạng mục đã triển khai, kiểm chứng và bàn giao đúng cam kết?” | Cung cấp kết quả thực hiện và bằng chứng bàn giao |

## 3. Ma trận RACI cho các công việc trọng yếu

RACI phân vai theo **từng công việc hoặc kết quả cụ thể**, không gắn một nhãn cố định cho cả dự án:

- **R – Responsible:** trực tiếp thực hiện; có thể có nhiều R.
- **A – Accountable:** chịu trách nhiệm cuối cùng và phê duyệt kết quả; nên có **một A duy nhất cho một đầu ra/quyết định**.
- **C – Consulted:** phải được tham vấn trước khi hoàn tất; trao đổi hai chiều.
- **I – Informed:** nhận thông tin và kết quả; trao đổi chủ yếu một chiều.

Ma trận minh họa dưới đây được lập từ **góc nhìn trách nhiệm của doanh nghiệp khách hàng**. Vai trò A của IT đối với việc triển khai kỹ thuật không có nghĩa đối tác hết nghĩa vụ giao hàng theo hợp đồng. Trong từng dự án, PM cần rà soát lại ma trận theo quyền hạn thực tế và quy định phê duyệt.

| Hoạt động / đầu ra | Process owner | Key user | Data owner | IT | Đối tác |
|---|:---:|:---:|:---:|:---:|:---:|
| Thiết kế và duyệt quy trình to-be, xử lý fit-gap nghiệp vụ | **A** | R | C | C | R |
| Chuẩn hóa dữ liệu và duyệt mapping nguồn–đích | C | R | **A** | C | R |
| Định nghĩa vai trò nghiệp vụ và quyền cần cấp | **A** | R | C | R | C |
| Thiết kế tích hợp và kiểm soát kỹ thuật | C | C | C | **A** | R |
| Cấu hình, triển khai trên môi trường kiểm thử theo thiết kế đã duyệt | C | C | I | **A** | R |
| Kiểm thử tích hợp hệ thống (SIT) | I | C | C | **A** | R |
| Kiểm thử chấp nhận nghiệp vụ end-to-end (UAT) | **A** | R | C | C | R |
| Đối soát và chấp nhận dữ liệu di chuyển | C | R | **A** | R | R |
| Kế hoạch cutover, khôi phục kỹ thuật và chạy lại | C | C | C | **A** | R |
| Quy trình thao tác, đào tạo và chuẩn bị người dùng | **A** | R | C | C | R |
| Đánh giá **mức sẵn sàng nghiệp vụ** để đề xuất go-live | **A** | R | C | C | C |

**Cách đọc:** Ở hàng “Đối soát và chấp nhận dữ liệu di chuyển”, đối tác có thể tạo tệp nạp, IT chạy chương trình và key user kiểm tra mẫu. Tuy nhiên, data owner phải xem số liệu đối soát và quyết định chấp nhận hay yêu cầu sửa. Chỉ báo “job chạy thành công” là bằng chứng kỹ thuật, **chưa phải** bằng chứng dữ liệu đúng.

Ma trận này chỉ giải quyết trách nhiệm của năm vai trò. **Quyết định go/no-go toàn dự án** thường thuộc sponsor hoặc ban chỉ đạo theo điều lệ dự án, dựa trên các xác nhận riêng của process owner, data owner, IT, quản lý dự án và các bên kiểm soát liên quan. Không suy ra rằng một người A của hàng “sẵn sàng nghiệp vụ” có toàn quyền đưa hệ thống lên sản xuất.

## 4. Phối hợp theo vòng đời triển khai

| Giai đoạn | Phối hợp cần có | Bằng chứng/điểm kiểm soát trước khi chuyển giai đoạn |
|---|---|---|
| **Lựa chọn giải pháp, khởi động** | Process owner đặt mục tiêu và ưu tiên; key user mô tả nhu cầu; IT thẩm định kiến trúc; data owner nêu ràng buộc dữ liệu; đối tác chứng minh năng lực đáp ứng. | Phạm vi, mục tiêu đo được, đầu mối quyết định, kế hoạch nguồn lực và giả định đã thống nhất. |
| **Khảo sát as-is, fit-gap, thiết kế to-be** | Key user đưa tình huống thực tế; đối tác đề xuất dùng chuẩn ERP hay mở rộng; process owner quyết định quy trình; data owner kiểm tra tác động dữ liệu; IT kiểm tra tích hợp và quyền. | Tài liệu quy trình đích, danh mục gap, quyết định thiết kế, thay đổi phạm vi được phê duyệt. |
| **Cấu hình, tích hợp, phân quyền** | Đối tác xây dựng theo thiết kế; IT kiểm tra giao diện, môi trường và kiểm soát; process owner xác nhận ý nghĩa nghiệp vụ; key user thử luồng thao tác. | Kết quả kiểm thử kỹ thuật, danh sách phân quyền, truy vết yêu cầu → thiết kế → cấu hình. |
| **Làm sạch và di chuyển dữ liệu** | Data owner ban hành quy tắc, giao sửa nguồn và duyệt mapping; đối tác chuyển đổi; IT vận hành/kiểm tra đường chuyển; key user đối chiếu các trường hợp nghiệp vụ. | Báo cáo các lần chạy thử, tỷ lệ lỗi, đối soát tổng và chi tiết, ngoại lệ và chữ ký chấp nhận dữ liệu. |
| **SIT, UAT và đào tạo** | IT chịu trách nhiệm SIT; đối tác sửa lỗi; key user chạy UAT end-to-end; process owner xác nhận nghiệm thu nghiệp vụ; data owner kiểm chứng các ca phụ thuộc dữ liệu. | Test case, nhật ký lỗi, bằng chứng chạy lại, biên bản UAT, tài liệu và kết quả đào tạo. |
| **Cutover, go-live, hypercare** | IT/đối tác thực hiện trình tự kỹ thuật; data owner xác nhận dữ liệu cuối; process owner kiểm tra sẵn sàng nghiệp vụ; key user hỗ trợ người dùng; ban chỉ đạo nhận báo cáo trước quyết định. | Checklist go/no-go, sao lưu và rollback, đối soát sau chuyển đổi, kênh hỗ trợ, người nhận vận hành và tiêu chí đóng hypercare. |

Việc “ký xong” một giai đoạn không nên chỉ dựa trên tiến độ trên lịch. Mỗi điểm kiểm soát cần có **tiêu chí đầu vào rõ ràng, người có thẩm quyền duyệt và bằng chứng có thể truy vết**. Một lỗi chưa xử lý phải có mức ảnh hưởng, người sở hữu, biện pháp thay thế (nếu có), hạn xử lý và phê duyệt chấp nhận rủi ro đúng cấp.

## 5. Tình huống xuyên phòng ban: di chuyển khách hàng và công nợ

**Bối cảnh minh họa:** Một công ty phân phối triển khai ERP cho chu trình **nhận đơn → xuất kho → phát hành hóa đơn → theo dõi công nợ**. Trong lần chạy thử di chuyển dữ liệu:

- Nguồn có **10.000 dòng khách hàng**; rà soát nhận diện **400 dòng trùng**, dự kiến còn **9.600 khách hàng duy nhất** sau khi được xác nhận cách gộp.
- Trong 9.600 khách hàng dự kiến giữ lại, **120 khách hàng thiếu nhóm thuế**, ảnh hưởng đến tính thuế khi xuất hóa đơn.
- Tổng số dư phải thu trên ERP mới **lệch 35 triệu đồng** so với báo cáo chốt sổ của hệ thống cũ tại cùng thời điểm đối soát.
- Đối tác báo chương trình nạp dữ liệu chạy thành công; đội dự án cần quyết định có thể nghiệm thu đợt thử và tiến tới go-live hay chưa.

**Phân vai xử lý đúng:**

1. **Key user** đối chiếu mẫu các khách hàng trùng, thử lập đơn–xuất hóa đơn với hồ sơ thiếu nhóm thuế, cung cấp số chứng từ và bước tái hiện sai lệch.
2. **Data owner khách hàng** xác nhận 400 dòng nào được gộp, khóa định danh nào được giữ, quan hệ tới đơn hàng và lịch sử giao dịch được bảo toàn ra sao; phê duyệt cách xử lý 120 hồ sơ thiếu nhóm thuế.
3. **Data owner công nợ** xác định số dư chuẩn, thời điểm chốt sổ, cách xử lý chứng từ mở và nguyên nhân 35 triệu đồng sai lệch; ký đối soát công nợ sau khi vấn đề đã được xử lý hoặc chấp nhận ngoại lệ đúng thẩm quyền.
4. **IT** kiểm tra nhật ký nạp, lỗi loại bỏ, quy tắc tích hợp, mã hóa/định dạng tiền tệ, đối soát các bảng liên quan và khả năng chạy lại có kiểm soát; bảo đảm có bản sao phục hồi trước khi nạp lại.
5. **Đối tác** phân tích biến đổi dữ liệu, chỉnh mapping hoặc chương trình chuyển đổi theo quyết định đã duyệt, chạy lại và cung cấp báo cáo so sánh trước–sau.
6. **Process owner** xác nhận quy trình bán hàng, xuất hóa đơn và xử lý ngoại lệ vận hành được; báo cáo ảnh hưởng nghiệp vụ của những vấn đề còn tồn tại để phục vụ quyết định go/no-go.

**Tiêu chí chấp nhận mẫu** có thể được thống nhất trước khi chạy lại: danh sách khách hàng đích khớp với **9.600 khách hàng duy nhất đã được xác nhận**; các hồ sơ thiếu nhóm thuế được bổ sung hoặc loại khỏi phạm vi hoạt động theo quyết định có kiểm soát; tổng công nợ và các nhóm chi tiết trọng yếu khớp báo cáo chốt sổ, hoặc mọi sai lệch được giải trình, có hành động khắc phục và được chấp thuận đúng cấp. Các con số trên là **dữ liệu giả định phục vụ học tập**, không phải ngưỡng chấp nhận chung cho mọi dự án.

**Vấn đề cần chú ý:** “Nạp xong 100%” không đồng nghĩa “đối soát đạt 100%”. Nếu 35 triệu đồng vẫn chưa rõ nguyên nhân, đối tác không thể tự tuyên bố dữ liệu đã nghiệm thu; việc cho phép go-live với sai lệch trọng yếu cần cơ chế chấp nhận rủi ro được cấp có thẩm quyền phê duyệt, không chỉ một lời xác nhận miệng.

## 6. Quy trình xử lý vấn đề và thay đổi để không đùn đẩy trách nhiệm

### 6.1. Xử lý lỗi khi SIT/UAT

Một quy trình phối hợp tối thiểu:

1. **Ghi nhận:** key user/IT lập ticket nêu môi trường, phiên bản, dữ liệu thử, bước tái hiện, kết quả mong đợi và kết quả thực tế; đính kèm ảnh hoặc log phù hợp.
2. **Phân loại:** phân biệt lỗi cấu hình, lỗi tích hợp, lỗi dữ liệu, sai thiết kế nghiệp vụ và yêu cầu thay đổi mới. Cách phân loại quyết định ai phải xác nhận hướng sửa.
3. **Chỉ định chủ sở hữu:** lỗi dữ liệu chuyển đến data owner; quy tắc nghiệp vụ chuyển đến process owner; lỗi kỹ thuật chuyển IT và đối tác theo phạm vi hợp đồng.
4. **Khắc phục và kiểm thử lại:** người sửa nộp bằng chứng; key user chạy lại ca UAT bị ảnh hưởng hoặc IT chạy lại SIT; kiểm tra cả các luồng có nguy cơ bị tác động.
5. **Đóng hoặc chuyển cấp:** chỉ đóng khi người chịu trách nhiệm chấp nhận kết quả. Vấn đề vượt quyền, ảnh hưởng nhiều phòng ban hoặc làm thay đổi phạm vi phải được PM chuyển đúng cấp phê duyệt.

Một ticket hữu ích có tối thiểu: **mã lỗi, hạng mục/luồng nghiệp vụ, mức ảnh hưởng, người chịu trách nhiệm, hạn xử lý, liên kết test case, quyết định và bằng chứng đóng lỗi**. “Đã thông báo qua cuộc họp” không thay thế nhật ký quyết định có thể truy vết.

### 6.2. Phân biệt lỗi và yêu cầu thay đổi (change request)

Nếu hệ thống **không làm đúng thiết kế đã duyệt**, đó thường là lỗi cần sửa trong phạm vi cam kết. Nếu người dùng muốn **thay đổi quy tắc hoặc bổ sung tính năng ngoài thiết kế**, cần lập yêu cầu thay đổi với phân tích tác động:

| Khía cạnh | Người đóng góp chính |
|---|---|
| Giá trị và ảnh hưởng đến quy trình, kiểm soát | Process owner, key user |
| Định nghĩa dữ liệu, chuyển đổi và chất lượng dữ liệu | Data owner |
| Tích hợp, hiệu năng, phân quyền, bảo mật và vận hành | IT |
| Phương án kỹ thuật, ước lượng công sức, chi phí, phụ thuộc | Đối tác |
| Quyết định đổi phạm vi, chi phí hoặc mốc cam kết | Người/cấp có thẩm quyền theo điều lệ dự án và hợp đồng |

Không nên đưa yêu cầu mới vào cấu hình sản xuất chỉ bằng trao đổi miệng giữa key user và tư vấn đối tác. Quyết định được duyệt phải cập nhật tài liệu thiết kế, kịch bản kiểm thử, hướng dẫn đào tạo và kế hoạch triển khai nếu có tác động.

### 6.3. Ba dạng xung đột điển hình

**Xung đột 1 — “Nghiệp vụ bảo cứ làm, IT bảo không an toàn.”** Process owner mô tả nhu cầu và mức quan trọng; IT chỉ rõ rủi ro quyền truy cập/SoD và các biện pháp thay thế; đối tác đề xuất cách cấu hình; cấp phê duyệt quản trị rủi ro xử lý phần ngoài thẩm quyền. Không cấp quyền rộng chỉ để vượt qua UAT.

**Xung đột 2 — “Đối tác nói data lỗi từ nguồn, nghiệp vụ nói công cụ chuyển đổi lỗi.”** Data owner xác nhận quy tắc và kết quả mong đợi; IT/đối tác so sánh bản ghi nguồn, mapping, log biến đổi và bản ghi đích; kết luận bằng bằng chứng theo từng bước thay vì dựa vào nhận định cá nhân.

**Xung đột 3 — “Key user chạy UAT đạt nhưng trưởng bộ phận chưa chấp nhận.”** Kiểm tra UAT có bao phủ đầy đủ quy trình, ngoại lệ và kiểm soát cần thiết không; process owner xem bằng chứng, yêu cầu bổ sung ca thử hoặc ký chấp nhận. Phiếu “pass” của từng người chạy thử không tự động trở thành nghiệm thu cuối.

## 7. Cơ chế vận hành trách nhiệm trong dự án

**Chỉ định vai trò bằng tên người và người thay thế.** Một chức danh có thể kiêm nhiều vai trò trong doanh nghiệp nhỏ, nhưng từng quyết định vẫn phải ghi rõ người đang mang “mũ” nào. Với phê duyệt nhạy cảm, cần người kiểm tra độc lập theo kiểm soát nội bộ; không để một cá nhân tự lập, tự kiểm thử và tự chấp thuận ngoại lệ của mình nếu quy định yêu cầu tách nhiệm vụ.

**Duy trì ba hồ sơ xuyên suốt:** ma trận RACI có phiên bản; nhật ký quyết định/điểm chưa thống nhất; danh sách rủi ro, vấn đề và thay đổi với người xử lý, hạn và trạng thái. Gắn mỗi quyết định quan trọng với tài liệu liên quan (thiết kế, mapping, test case, biên bản).

**Bố trí thời gian thật cho key user và data owner.** Nếu chỉ mời tham dự khi gần go-live, nhóm sẽ phát hiện muộn tình huống ngoại lệ, mã dữ liệu sai hoặc quyền truy cập thiếu. Kế hoạch dự án cần dành thời lượng khảo sát, làm sạch dữ liệu, UAT, đào tạo và nghiệm thu có người chịu trách nhiệm cụ thể.

**Thống nhất tiêu chí nghiệm thu trước khi thực hiện.** Chẳng hạn: luồng nghiệp vụ trọng yếu nào phải pass; loại sai lệch nào buộc khắc phục; số liệu nguồn–đích so sánh theo thời điểm nào; ai ký; lỗi tồn đọng được chấp nhận theo điều kiện nào. Khi tiêu chí đổi, phải có quyết định quản lý thay đổi.

### Bảng kiểm trước go-live

| Câu hỏi kiểm tra | Đầu mối xác nhận chính | Bằng chứng cần có |
|---|---|---|
| Quy trình end-to-end và ngoại lệ quan trọng đã được kiểm thử, chấp nhận? | Process owner | Kịch bản UAT, kết quả, danh sách lỗi tồn đọng, biên bản chấp nhận |
| Người dùng vận hành được thao tác và kênh hỗ trợ sau chuyển đổi? | Process owner, thông qua key user | Kế hoạch/biên bản đào tạo, hướng dẫn, danh sách hỗ trợ |
| Dữ liệu đã được làm sạch, chuyển đúng và đối soát? | Data owner từng miền | Mapping, báo cáo đối soát, ngoại lệ và xác nhận |
| Tích hợp, phân quyền, giám sát, sao lưu, khôi phục đáp ứng yêu cầu? | IT | SIT, kiểm tra quyền/SoD, runbook, kết quả diễn tập phù hợp |
| Đối tác đã bàn giao cấu hình, tài liệu, hướng dẫn và năng lực hỗ trợ? | IT hoặc đầu mối nhận bàn giao theo hạng mục | Danh mục bàn giao, hướng dẫn, biên bản chuyển giao, hợp đồng/SOW |
| Tồn đọng và rủi ro vận hành còn lại đã được trình đúng cấp quyết định? | PM tập hợp; sponsor/ban chỉ đạo quyết định | Báo cáo sẵn sàng, danh sách tồn đọng, quyết định go/no-go |

## 8. Tự luyện tập và tự đối chiếu

### Bài tập 1 — Chỉ ra A và R

ERP đã chuyển thành công 15.000 dòng vật tư nhưng có 80 mã đơn vị tính không tương thích với thiết kế mới. Đối tác muốn đổi tự động sang đơn vị mặc định để kịp lịch. Ai phải quyết định quy tắc đổi, ai sửa chương trình và ai kiểm tra dữ liệu sau đổi?

**Gợi ý tự đối chiếu:** Data owner vật tư phải phê duyệt quy tắc và cách xử lý ngoại lệ (A cho ý nghĩa/chất lượng dữ liệu); đối tác có thể sửa chương trình chuyển đổi (R), IT chạy và kiểm soát thực thi (R/C tùy công việc), key user đối chiếu các chứng từ và phép quy đổi thực tế (R). Nếu đổi đơn vị tính làm ảnh hưởng quy trình mua, kho hoặc định giá, cần process owner tham vấn/phê duyệt thay đổi quy tắc nghiệp vụ tương ứng. Không mặc định mọi mã thiếu đều có cùng đơn vị.

### Bài tập 2 — Phân biệt UAT và SIT

API đồng bộ đơn hàng không báo lỗi, nhưng đơn của khách VIP được giảm giá hai lần sau khi kết hợp khuyến mại. Kết quả SIT pass có đủ để nghiệm thu hay không? Ai chịu trách nhiệm phát hiện, ai quyết định quy tắc sửa?

**Gợi ý tự đối chiếu:** Chưa đủ. SIT xác nhận các điều kiện kỹ thuật theo phạm vi test; UAT phải kiểm tra kết quả kinh doanh. Key user cần dựng ca kiểm thử đơn VIP, process owner xác định quy tắc khuyến mại đúng, IT và đối tác truy vết lỗi kỹ thuật/cấu hình và sửa theo quyết định đã duyệt, rồi chạy kiểm thử lại phù hợp.

### Bài tập 3 — Khi các ý kiến go-live khác nhau

Process owner đánh giá UAT đạt; IT xác nhận môi trường sẵn sàng; data owner công nợ chưa ký đối soát do còn một sai lệch chưa giải trình. Ai có quyền tuyên bố toàn dự án “đã sẵn sàng”?

**Gợi ý tự đối chiếu:** Không vai trò nào trong ba xác nhận riêng được mặc nhiên thay thế xác nhận còn thiếu. PM tổng hợp tình trạng và tác động; data owner trình số liệu, mức rủi ro; process owner và IT nêu hệ quả nghiệp vụ/kỹ thuật; sponsor hoặc ban chỉ đạo ra quyết định theo cơ chế go/no-go. Nếu chấp nhận ngoại lệ, phải có điều kiện kiểm soát, chủ sở hữu, thời hạn và phê duyệt đúng thẩm quyền.

## Ghi nhớ

Trong triển khai ERP, **process owner sở hữu kết quả quy trình; key user chứng minh hệ thống đáp ứng công việc thực tế; data owner sở hữu chất lượng và ý nghĩa dữ liệu; IT sở hữu khả năng vận hành kỹ thuật; đối tác thực thi và bàn giao giải pháp theo cam kết**. Phân vai chỉ phát huy tác dụng khi được gắn với công việc cụ thể, một đầu mối chịu trách nhiệm cuối cùng, tiêu chí nghiệm thu và bằng chứng có thể kiểm tra.
