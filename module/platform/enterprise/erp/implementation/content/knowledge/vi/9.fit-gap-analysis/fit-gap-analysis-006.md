# Chứng minh phương án bằng prototype hoặc cấu hình thử trong phân tích fit-gap ERP

## 1. Mục tiêu: từ đề xuất thiết kế đến bằng chứng đủ để ra quyết định

Trong dự án **ERP_IMPLEMENTATION**, phân tích *fit-gap* so sánh yêu cầu nghiệp vụ đã được xác nhận với khả năng thực tế của giải pháp ERP. Sau khi nhận diện khoảng trống, nhóm dự án thường có nhiều phương án: thay đổi quy trình theo chuẩn, cấu hình sản phẩm, phát triển phần mở rộng, tích hợp với hệ thống ngoài hoặc áp dụng cách vận hành thay thế được kiểm soát. **Đề xuất phương án chưa đồng nghĩa phương án khả thi.**

Một câu trả lời như “ERP có thể cấu hình để đáp ứng” mới là **giả thuyết**. Để quyết định triển khai và cam kết trong phạm vi đối tác, nhóm dự án cần chứng minh giả thuyết đó bằng **prototype** (bản mẫu có mục tiêu) hoặc **cấu hình thử** (*configuration trial*): thực hiện một bộ kịch bản có dữ liệu, tiêu chí đạt, bằng chứng và người xác nhận rõ ràng.

Việc kiểm chứng cần phù hợp toàn bộ vòng đời: lựa chọn giải pháp, khảo sát chênh lệch, thiết kế/cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Một thử nghiệm chỉ chứng minh được màn hình thao tác không đủ để kết luận một luồng nghiệp vụ có thể vận hành ổn định sau go-live.

**Mục tiêu học tập:**

1. Nhận diện trường hợp nào cần chạy prototype, cấu hình thử hoặc thử tích hợp có giới hạn.
2. Viết **giả thuyết, phạm vi và tiêu chí chấp nhận** có thể bác bỏ được bằng thử nghiệm.
3. Chuẩn bị dữ liệu mẫu, vai trò, môi trường và điều kiện phụ thuộc đại diện cho nghiệp vụ.
4. Phân biệt bằng chứng khả thi tại lab với bằng chứng đủ để ký thiết kế, SIT/UAT hoặc go-live.
5. Ghi kết quả vào fit-gap register, quyết định thiết kế, SOW, RAID và kế hoạch kiểm thử.

## 2. Phân biệt prototype, cấu hình thử, POC và triển khai chính thức

Các thuật ngữ có thể được dùng khác nhau giữa tổ chức và nhà cung cấp; nên thống nhất cách dùng trước khi lập kế hoạch thử.

| Hoạt động | Câu hỏi chính | Đầu ra thường có | Điều không tự chứng minh |
| --- | --- | --- | --- |
| **Prototype** | Người dùng có hiểu và chấp nhận ý tưởng quy trình, màn hình, dữ liệu và thao tác không? | Luồng mẫu, bản thiết kế tương tác, dữ liệu mô phỏng, phản hồi nghiệp vụ | Hệ thống chịu tải, bảo mật và tích hợp sản xuất đã đạt |
| **Cấu hình thử** | Sản phẩm hiện có có thể đáp ứng quy tắc bằng thiết lập chuẩn trong giới hạn xác định không? | Bộ tham số, ma trận quyền, luồng thử, log và kết quả đối chiếu | Mọi biến thể và môi trường triển khai đều đã đạt |
| **Proof of Concept (POC)** | Phương án kỹ thuật/nghiệp vụ quan trọng có khả thi theo tiêu chí định trước không? | Giả thuyết, ca thử, kết quả định lượng, bằng chứng, giới hạn, quyết định | Đã nghiệm thu toàn bộ giải pháp |
| **Technical spike** | Có giới hạn kỹ thuật nào chưa rõ, cần thăm dò ngắn hạn không? | Phát hiện, hạn chế API/nền tảng, khuyến nghị và câu hỏi còn mở | Chức năng hoàn chỉnh có hỗ trợ vận hành |
| **SIT/UAT** | Các cấu phần đã triển khai có chạy đúng liên hệ thống và đáp ứng nghiệp vụ thực không? | Kết quả kiểm thử có truy vết, defect, sign-off theo phạm vi | Tự động thay thế quyết định tổng thể go/no-go |

Ví dụ: Nhóm mua hàng yêu cầu duyệt theo hạn mức và phân tách người lập/người duyệt. Một **cấu hình thử** có thể kiểm tra ma trận quyền và luồng duyệt bằng cơ chế chuẩn; **prototype** giúp người dùng xác nhận cách hiển thị trạng thái và xử lý ngoại lệ; **POC** có thể kết hợp chúng để chứng minh khả năng đáp ứng một fit-gap Must. Sau khi triển khai chính thức, vẫn cần SIT/UAT trên dữ liệu, phiên bản và hệ thống tích hợp được phê duyệt.

**Không dùng kết quả một bản mẫu hình ảnh** để tuyên bố “đã đáp ứng” quy tắc hạch toán, phân quyền, báo cáo hoặc giao dịch đa hệ thống. Ngược lại, không phải mọi thay đổi nhãn màn hình đều cần một POC lớn: chọn mức kiểm chứng tương xứng với tác động và bất định.

## 3. Xác định đúng gap trước khi chọn cách thử

Một *gap statement* tốt mô tả **yêu cầu**, **khả năng đã kiểm chứng của ERP**, **phần còn thiếu** và **hệ quả nghiệp vụ**.

Ví dụ ghi chưa đủ: “ERP thiếu phê duyệt mua hàng linh hoạt”.

Ví dụ có thể kiểm chứng:

> **GAP-P2P-07:** Quy trình mua hàng của hai đơn vị yêu cầu đề nghị mua trên ngưỡng đã phê duyệt phải qua hai cấp duyệt; người lập không được phê duyệt chính đề nghị của mình. Demo ban đầu chỉ thể hiện một cấp duyệt và chưa thử chuyển cấp theo giá trị VND. Nếu không đáp ứng, hệ thống có thể cho giao dịch vượt thẩm quyền hoặc gây tắc quy trình mua hàng. Đề xuất cần kiểm chứng: cấu hình workflow chuẩn và ma trận vai trò, không sửa mã sản phẩm.

Danh mục gap nên có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| **Gap ID và requirement ID** | Gắn sự khác biệt với yêu cầu nghiệp vụ gốc và tiêu chí chấp nhận |
| **Quy trình/E2E owner** | Cho biết luồng nào chịu ảnh hưởng và ai chịu trách nhiệm kết quả |
| **Mức bắt buộc** | Must/Should/Could và mốc cần có, đặc biệt là trước go-live |
| **Current fit** | Bằng chứng ERP chuẩn/cấu hình đã làm được gì; phần nào chưa kiểm tra |
| **Khoảng trống** | Quy tắc, dữ liệu, quyền, báo cáo, tích hợp hoặc vận hành chưa được đáp ứng |
| **Tác động** | Tiến độ, chi phí, kiểm soát, chính xác dữ liệu, pháp nhân, người dùng, khách hàng |
| **Phương án** | Các cách xử lý khả dĩ, cùng giả định và phụ thuộc |
| **Bất định cần thử** | Một câu hỏi cụ thể mà prototype/cấu hình thử phải giải đáp |
| **Owner, hạn, bằng chứng** | Ai chạy, ai xác nhận, cần ra quyết định trước ngày nào |

Nếu yêu cầu gốc mơ hồ hoặc mâu thuẫn giữa các phòng ban, phải làm rõ với **process owner và chủ kiểm soát liên quan** trước khi chạy thử. Một prototype không thể sửa được việc hai bên cùng gọi một khái niệm nhưng định nghĩa khác nhau.

## 4. Lựa chọn phương án giải quyết fit-gap

Không mặc định mọi gap cần tùy chỉnh. Một *option analysis* có thể bao gồm:

| Phương án | Khi nào phù hợp | Điều cần chứng minh |
| --- | --- | --- |
| **Áp dụng quy trình chuẩn** | Doanh nghiệp chấp nhận thay đổi cách làm, không bỏ kiểm soát bắt buộc | Luồng chuẩn hoàn tất kết quả nghiệp vụ, người dùng chấp nhận và kiểm soát vẫn đạt |
| **Cấu hình chuẩn** | Quy tắc nằm trong tham số/workflow/role có sẵn của phiên bản đã chọn | Tham số đáp ứng cả ca thường, ngưỡng, ngoại lệ và phân quyền |
| **Phần mở rộng/tùy chỉnh** | Nhu cầu thực sự không đáp ứng bằng chuẩn hoặc cấu hình | Thiết kế khả thi, không làm mất tính toàn vẹn, có chi phí và kế hoạch bảo trì/nâng cấp |
| **Tích hợp** | Kết quả phụ thuộc hệ thống hiện hữu hoặc dịch vụ ngoài | Hợp đồng dữ liệu, trạng thái, lỗi, retry, bảo mật và đối soát đáp ứng |
| **Workaround được kiểm soát** | Chỉ trong phạm vi rủi ro và thời gian được phê duyệt | Nhân lực, tải công việc, quyền, log, đối soát, thời hạn chấm dứt |
| **Hoãn/loại chức năng** | Yêu cầu không bắt buộc giai đoạn hiện tại, có quyết định rõ ràng | Không làm chặn nghiệp vụ lõi hoặc điều kiện go-live; backlog có owner |

**Đánh giá theo thứ tự hợp lý:** nhu cầu có thực sự bắt buộc không → có thể chuẩn hóa quy trình không → có cấu hình đáp ứng không → có cần mở rộng hoặc tích hợp không → chi phí, rủi ro và quyền bảo trì thế nào. Thứ tự phân tích không phải quy tắc cứng: có trường hợp nghĩa vụ/kiểm soát buộc phải dùng giải pháp đặc thù ngay từ đầu.

Với hai phương án, nên nêu rõ **điểm cần chứng minh của từng phương án**, tránh chỉ prototype một phương án mà vendor thích rồi xem như đã đánh giá đầy đủ.

## 5. Chọn gap nào cần prototype/cấu hình thử trước?

Nguồn lực lab có hạn; ưu tiên theo độ bất định và thiệt hại nếu quyết định sai.

| Yếu tố | Dấu hiệu nên thử sớm |
| --- | --- |
| **Tính bắt buộc** | Nếu thất bại có thể chặn go-live, kiểm soát hoặc nghiệm thu |
| **Tác động liên phòng ban** | Ảnh hưởng mua hàng, kho, hóa đơn, kế toán hoặc nhiều pháp nhân cùng lúc |
| **Độ bất định kỹ thuật** | Chưa rõ giới hạn workflow, API, tốc độ batch hoặc tính tương thích phiên bản |
| **Chi phí đảo ngược** | Chọn sai dẫn đến sửa model dữ liệu, tùy chỉnh lõi hoặc phải chuyển đổi lại |
| **Phụ thuộc bên thứ ba** | Chờ API, giấy phép, môi trường, chủ dữ liệu hoặc chuyên gia phê duyệt |
| **Khối lượng và ngoại lệ** | Nhiều biến thể, giao dịch lớn, cần xử lý retry hoặc số liệu chính xác |

Có thể dùng thang điểm nội bộ để xếp thứ tự, nhưng điểm cao **không thay thế quy định phải thử tất cả điều kiện Must** có rủi ro quyết định. Một Must chưa có bằng chứng không thể được coi là đạt chỉ vì mức ưu tiên xếp hạng POC thấp.

### 5.1. Phát biểu giả thuyết có thể bác bỏ

Thay vì “workflow được cấu hình linh hoạt”, viết:

> **H-P2P-07:** Trên phiên bản ERP và gói bản quyền dự kiến sử dụng, workflow chuẩn cho phép đơn vị VN01 tạo yêu cầu mua hàng, phân tuyến phê duyệt theo giá trị, ngăn người lập tự duyệt và ghi log người duyệt. Điều này phải đạt với bộ ca kiểm thử bình thường, sát ngưỡng, vượt ngưỡng, thiếu quyền và thay đổi trạng thái, không cần phát triển mã tùy chỉnh.

Phải nêu **điều kiện khiến giả thuyết sai**: ví dụ nếu người lập có thể duyệt chính hồ sơ thuộc trường hợp cấm, hoặc hồ sơ vượt ngưỡng không được chuyển đúng người, thì H-P2P-07 **không đạt**. Đừng định nghĩa tiêu chí quá chung đến mức kết quả nào cũng có thể được diễn giải thành thành công.

## 6. Viết test charter cho một lần thử

*Test charter* xác định **mục tiêu, giới hạn, ai làm, dữ liệu và quyết định cần đạt** trước khi bước vào môi trường thử.

| Hạng mục | Nội dung minh họa |
| --- | --- |
| **Charter ID** | POC-P2P-07, liên kết GAP-P2P-07 và yêu cầu REQ-APP-03 |
| **Câu hỏi** | Cấu hình workflow chuẩn có đáp ứng hạn mức và phân tách nhiệm vụ không? |
| **Môi trường** | Sandbox ERP, phiên bản/gói cụ thể, dữ liệu mô phỏng, tài khoản không có quyền sản xuất |
| **Phạm vi thử** | VN01, hai vai trò duyệt, đề nghị mua, log trạng thái; không thử toàn bộ nhà cung cấp/hóa đơn |
| **Ngoài phạm vi** | Tốc độ ở tải cao, nâng cấp phiên bản, kết nối ngân hàng và cutover |
| **Dữ liệu** | Mã công ty, tài khoản theo vai trò, giá trị giao dịch và ngưỡng theo ví dụ |
| **Tiêu chí đạt** | Ma trận expected của tất cả ca bắt buộc, bằng chứng và owner chấp thuận |
| **Người thực hiện** | Tư vấn cấu hình + QA/key user; IT hỗ trợ môi trường |
| **Người phê duyệt** | Chủ quy trình mua hàng và chủ kiểm soát phân quyền theo thẩm quyền |
| **Hạn và quyết định sau thử** | Chốt dùng chuẩn/cấu hình, thử thêm, đổi thiết kế hoặc trình change request |

Để có thể **lặp lại**, ghi đúng phiên bản sản phẩm, license, tên/giá trị tham số, trạng thái tài khoản, dữ liệu đầu vào và các thay đổi cấu hình giữa từng lần chạy. Nếu vendor sửa quy tắc sau một ca thất bại, phải nêu phiên bản cấu hình mới và chạy lại các ca bị ảnh hưởng.

## 7. Chuẩn bị môi trường, dữ liệu và quyền

### 7.1. Môi trường

- Dùng **sandbox hoặc môi trường thử được cấp phép**, có quyền thao tác phù hợp và cách khôi phục trạng thái.
- Ghi phiên bản ERP, gói tính năng, bản vá, module liên quan, thành phần bên thứ ba và các giới hạn của môi trường.
- Tách dữ liệu mẫu khỏi dữ liệu thật khi có thể; nếu phải dùng dữ liệu đã khử nhận dạng, kiểm soát quyền truy cập và lịch xóa theo quy định nội bộ.
- Không dùng tài khoản superuser duy nhất để thử tất cả các ca phân quyền: phải có tài khoản theo từng vai trò và ca kiểm thử từ chối quyền.
- Nếu một kết nối ngoài chưa sẵn sàng, mô phỏng phần đó có ghi rõ giới hạn; **mock API không chứng minh hệ thống ngoài thực đã đáp ứng**.

### 7.2. Dữ liệu đại diện

Đối với mỗi quy tắc, tối thiểu có:

1. **Ca chuẩn** đúng điều kiện áp dụng.
2. **Ca biên** ngay dưới, bằng và trên hạn mức hoặc ngưỡng.
3. **Ca ngoại lệ** thiếu dữ liệu, sai vai trò, sai trạng thái, ghi trùng hoặc thay đổi sau duyệt.
4. **Ca liên phòng ban** đưa kết quả sang bước tiếp theo khi gap ảnh hưởng quy trình đầu cuối.
5. **Ca đối soát** nếu kết quả ảnh hưởng số liệu tồn kho, công nợ, doanh thu/chi phí hoặc bút toán.

Các giá trị nhạy cảm như thuế suất, tỷ giá, giới hạn phê duyệt, chính sách hạch toán phải lấy từ **yêu cầu đã được phê duyệt**. Giá trị dùng để học trong ví dụ sau là dữ liệu **giả định**, không phải chính sách mặc định cho doanh nghiệp.

## 8. Ví dụ xuyên suốt: chứng minh phê duyệt mua hàng bằng cấu hình thử

### 8.1. Bối cảnh và phạm vi

Một doanh nghiệp phân phối triển khai ERP cho mua hàng, kho và kế toán. Nhóm nghiệp vụ muốn tránh phát triển workflow riêng nếu chức năng chuẩn đủ đáp ứng.

Các điều kiện **mô phỏng đã được chốt cho ca lab**, chỉ áp dụng cho đơn vị VN01:

| Dữ kiện | Giả định của lab |
| --- | --- |
| Đối tượng giao dịch | Đề nghị mua hàng (purchase requisition) |
| Đồng tiền các ca thử | VND |
| Quy tắc duyệt | Giá trị **không vượt 50.000.000 VND**: một cấp; **vượt 50.000.000 VND**: hai cấp |
| Tài khoản người lập | USER_REQ, được tạo/gửi nhưng **không được duyệt hồ sơ do mình lập** |
| Người duyệt cấp 1 | USER_MGR, đúng vai trò và phạm vi đơn vị |
| Người duyệt cấp 2 | USER_FIN, đúng vai trò được phân quyền |
| Điều kiện chuyển bước | Hồ sơ hợp lệ, đã có phê duyệt cấp cần thiết mới được phát hành tiếp |
| Bằng chứng | Luồng trạng thái, audit log, người duyệt, giá trị, mốc thời gian và kết quả bước tiếp |

**Yêu cầu gốc REQ-APP-03:** Người lập không được tự phê duyệt; hệ thống phải phân tuyến dựa vào giá trị giao dịch và lưu dấu vết đầy đủ theo ma trận ủy quyền đã duyệt.

**Gap hiện trạng GAP-P2P-07:** Demo trước đó chỉ cho thấy một cấp duyệt; chưa có bằng chứng cấu hình được hai cấp và quy tắc cấm tự duyệt. Đây là **Unverified**, không mặc định **Fail**.

**Giả thuyết H-P2P-07:** Workflow chuẩn của phiên bản đã chọn có thể đáp ứng quy tắc, không cần tùy chỉnh mã, với các ca dưới đây.

### 8.2. Bộ ca thử và expected

| Test ID | Đầu vào/hành động | Kết quả mong đợi |
| --- | --- | --- |
| **POC-01** | USER_REQ tạo/gửi đề nghị **40.000.000 VND** | Chuyển USER_MGR; sau cấp 1 duyệt đúng quyền, hồ sơ đủ điều kiện đi tiếp theo thiết kế |
| **POC-02** | USER_REQ tạo/gửi đề nghị **50.000.000 VND** | Vì **bằng ngưỡng**, chỉ yêu cầu cấp 1; không tự thêm cấp 2 |
| **POC-03** | USER_REQ tạo/gửi đề nghị **65.000.000 VND** | Cấp 1 rồi cấp 2; chưa có duyệt cấp 2 thì chưa đủ điều kiện phát hành |
| **POC-04** | USER_REQ cố duyệt chính hồ sơ do mình lập | Bị từ chối theo kiểm soát, không thay đổi trạng thái trái phép; log được lưu theo chính sách |
| **POC-05** | USER_MGR duyệt hồ sơ thuộc đơn vị khác mà không có quyền | Bị chặn, có thông tin lỗi/dấu vết theo yêu cầu |
| **POC-06** | USER_REQ thay giá trị từ 40.000.000 lên 65.000.000 sau cấp 1 đã duyệt | Phải định tuyến lại/thu hồi phê duyệt cũ theo chính sách đã chốt; không để hồ sơ vượt ngưỡng đi tiếp với một cấp |
| **POC-07** | Người duyệt từ chối hồ sơ, người lập sửa và gửi lại | Trạng thái và lịch sử duyệt đúng, không mất phiên bản hoặc tái sử dụng chấp thuận không còn hiệu lực |
| **POC-08** | Sau phê duyệt đủ cấp, chuyển đề nghị sang bước tạo đơn mua | Đầu ra mang đúng ID, giá trị, quyền và trạng thái; bên nhận xác nhận đủ dữ liệu |

POC-06 và POC-07 cần **mô tả chính sách nghiệp vụ cụ thể** trước khi chạy. Nếu doanh nghiệp chưa quyết định quy tắc tái duyệt, trạng thái kịch bản phải là **Blocked by requirement decision**; không được để vendor tự chọn logic rồi ghi “Pass”.

### 8.3. Kết quả minh họa và cách kết luận

Giả sử phiên bản cấu hình thử đầu tiên đạt POC-01 đến POC-05 và POC-08, nhưng **POC-06 thất bại** vì thay giá trị sau duyệt không kích hoạt duyệt lại; POC-07 chưa thể chạy vì chưa chốt quy tắc từ chối/gửi lại.

| Kết quả | Số ca | Diễn giải |
| --- | ---: | --- |
| Pass | 6/8 | Các ca nêu trên đã có bằng chứng đạt |
| Fail | 1/8 | POC-06 không đáp ứng tiêu chí đã ký |
| Blocked | 1/8 | POC-07 thiếu quyết định nghiệp vụ |
| **Tổng** | **8/8** | Tất cả ca được ghi tình trạng; **chưa thể kết luận gap đã đóng** |

Tỷ lệ Pass **6/8 = 75%** trong ví dụ chỉ là thống kê tình trạng ca thử, **không phải mức đáp ứng 75% của yêu cầu Must**. Nếu ca bị Fail làm vi phạm một kiểm soát bắt buộc, gap vẫn **không đạt**, dù nhiều ca khác đã Pass.

Các bước tiếp theo:

1. IT/đối tác kiểm tra có thể **cấu hình khóa sửa sau duyệt, thu hồi hoặc tự động kích hoạt duyệt lại** bằng cơ chế chuẩn hay không.
2. Process owner và chủ kiểm soát phê duyệt phương án nghiệp vụ, đặc biệt với thay đổi sau duyệt và luồng bị từ chối.
3. Chạy lại POC-06, POC-07 và **các ca hồi quy** có thể bị ảnh hưởng bởi cấu hình mới, nhất là POC-02/03/04/08.
4. Nếu cấu hình chuẩn không đáp ứng, lập phương án khác: thay đổi quy trình, phần mở rộng có đặc tả, hoặc giải pháp khác được cấp có thẩm quyền xem xét.
5. Chỉ đóng GAP-P2P-07 khi **tất cả tiêu chí Must liên quan** đạt hoặc có quyết định thay đổi/ngoại lệ phù hợp.

### 8.4. Kiểm chứng bằng chứng thực tế

Một bộ evidence tối thiểu cho POC-03:

- Bản xuất đề nghị mua với ID, pháp nhân, số tiền **65.000.000 VND** và người lập.
- Ảnh hoặc export trạng thái sau khi USER_MGR duyệt nhưng USER_FIN **chưa** duyệt.
- Audit log thể hiện đúng hai cấp, thời điểm và tài khoản thao tác.
- Thử gửi sang bước tạo đơn mua trước khi hoàn tất cấp 2 bị ngăn theo thiết kế.
- Bằng chứng sau khi USER_FIN duyệt đủ, hồ sơ chuyển trạng thái và bước tiếp nhận nhận đúng ID/số tiền.

Ảnh màn hình một nút “Approve” hoặc một file thiết kế chưa chạy thực tế **không chứng minh** các điều kiện trên.

## 9. Kịch bản cần prototype thay vì chỉ cấu hình thử

Nếu gap chủ yếu là **cách làm việc của người dùng**, prototype giúp xác nhận luồng trước khi tốn công cấu hình/viết mã.

Ví dụ quy trình duyệt mua hàng có nhiều ngoại lệ: người duyệt đi vắng, đề nghị bị trả về, thay người chịu trách nhiệm khi chuyển phòng ban. Nhóm triển khai có thể tạo bản mẫu gồm các trạng thái và màn hình:

| Màn hình/tình huống | Câu hỏi cần được người dùng trả lời |
| --- | --- |
| Danh sách công việc cần duyệt | Người dùng thấy đúng hồ sơ, độ ưu tiên và thời hạn? |
| Chi tiết đề nghị mua | Đủ thông tin để ra quyết định, gồm giá, ngân sách, lịch sử, nguồn chứng từ? |
| Từ chối/trả về | Bắt buộc lý do ở đâu, ai được sửa, lịch sử có thể tra cứu? |
| Ủy quyền tạm thời | Có cần và được phép trong trường hợp nào? Ai duyệt quyền ủy quyền? |
| Thay đổi sau phê duyệt | Các trường nào làm mất hiệu lực phê duyệt trước và phải được duyệt lại? |
| Báo cáo tồn đọng | Owner nhìn thấy trường hợp treo ở bước nào và ai đang có trách nhiệm? |

Prototype có thể là luồng tương tác, bản thiết kế màn hình hoặc mô hình trong sandbox. Khi được nghiệp vụ chấp thuận, phải chuyển quyết định thành **requirement cụ thể và ca thử cấu hình**, tránh việc người dùng nói “giao diện ổn” rồi suy ra cơ chế phân quyền và trạng thái đã đạt.

## 10. Chứng minh phương án liên quan tích hợp

Nếu gap nằm ở việc chuyển trạng thái hoặc dữ liệu giữa ERP và hệ thống ngoài, cần chứng minh trên cả **đầu gửi, đầu nhận và cơ chế đối soát**.

Ví dụ đề nghị mua được duyệt trong ERP phải tạo đơn mua cho nhà cung cấp qua một hệ thống mua sắm khác. Thử nghiệm tối thiểu nên có:

1. **Truyền chuẩn:** ID chứng từ, dòng mua, đơn giá, đồng tiền, mã nhà cung cấp và mã bộ phận được ánh xạ đầy đủ.
2. **Thất bại có phản hồi:** Thiếu mã nhà cung cấp → có lỗi rõ, không xuất dữ liệu sai và không đánh dấu đã hoàn tất.
3. **Timeout:** Bên nhận có thể đã nhận nhưng ERP mất phản hồi → hệ thống dùng correlation ID/idempotency hoặc tra cứu trạng thái theo thiết kế trước khi phát lại.
4. **Retry:** Gửi lại cùng sự kiện không tạo hai đơn mua nghiệp vụ nếu không được cho phép.
5. **Điều chỉnh/hủy:** Trạng thái thay đổi sau duyệt được xử lý theo hợp đồng dữ liệu, không ghi đè mù quáng.
6. **Đối soát:** Số sự kiện hợp lệ, thành công, lỗi, còn chờ và được phát lại có thể đối chiếu giữa hai đầu.
7. **Bảo mật:** Tài khoản dịch vụ đủ quyền cần thiết; log không tiết lộ thông tin xác thực.

Nếu dùng một mock service để chứng minh ERP phát đúng payload, kết luận phải ghi **“đạt phía ERP với mock theo hợp đồng dữ liệu v1”**. Khi hệ thống ngoài chính thức sẵn sàng, cần kiểm thử SIT trên hợp đồng thực và xử lý các khác biệt chưa biết.

## 11. Chứng minh phân quyền, dữ liệu và báo cáo trong cùng phương án

Một giải pháp chỉ đáp ứng UI nhưng tạo sai dữ liệu hoặc cho người không đủ quyền thực hiện giao dịch **không thể coi là đã giải quyết gap**.

### 11.1. Phân quyền

- Chuẩn bị tài khoản theo đúng vai trò, pháp nhân, đơn vị và người sở hữu giao dịch.
- Thử cả trường hợp **được phép** và **bị từ chối**, bao gồm sửa/hủy, phê duyệt lại, xem dữ liệu ngoài quyền.
- Ghi log trước và sau hành động; kiểm chứng không thể vượt quyền bằng API hoặc đường thao tác khác trong phạm vi thử.
- Với quyền ủy quyền, chỉ thử khi có chính sách chấp thuận rõ thời hạn, phạm vi và người phê duyệt.

### 11.2. Dữ liệu và đối soát

- Dùng ID, mã hàng/khách hàng/nhà cung cấp và mã tổ chức đúng tập mapping đã chốt.
- Thử dữ liệu thiếu, trùng, không hợp lệ và bản ghi được sửa lại.
- Nếu phương án làm thay đổi cách lưu mã hoặc trạng thái, đánh giá tác động đến **di chuyển dữ liệu** từ hệ thống cũ.
- Khi tạo bút toán, chứng từ hoặc số dư, dùng báo cáo đối soát có định nghĩa chung; không chỉ nhìn thông báo “saved successfully”.

### 11.3. Báo cáo và chứng từ

- Kiểm tra nguồn dữ liệu, bộ lọc, pháp nhân, phân quyền, công thức, kỳ chốt và cách làm tròn.
- Đối chiếu số liệu báo cáo với giao dịch và sổ của cùng tập dữ liệu, cùng thời điểm.
- Thử biến thể có nhiều dòng, ngoại lệ và chứng từ điều chỉnh; ghi rõ mẫu nào chỉ là prototype giao diện.

Những quy định pháp lý, thuế, tiền tệ hoặc hóa đơn đặc thù phải có **yêu cầu đã được chủ thể chuyên môn xác nhận**, không suy đoán từ chức năng có trong một phiên bản ERP.

## 12. Đo hiệu quả và rủi ro của phương án thử

Không chỉ hỏi “chạy được không”, mà còn xem **chi phí vận hành và tác động toàn quy trình**.

| Khía cạnh | Chỉ số/bằng chứng có thể dùng | Lưu ý |
| --- | --- | --- |
| Kết quả nghiệp vụ | Tỷ lệ ca bắt buộc đạt, số tình huống ngoại lệ xử lý được | Không dùng tỷ lệ trung bình che khuất một Must thất bại |
| Thời gian | Lead time đầu cuối, thời gian phê duyệt, thời gian chờ, P50/P95 theo case | Phải có điều kiện đo và cỡ mẫu |
| Làm lại | Số trường hợp cần sửa, số lần gửi lại và nguyên nhân | Phân biệt sửa dữ liệu, retry kỹ thuật và giao dịch nghiệp vụ mới |
| Kiểm soát | Vi phạm phân quyền, sai trạng thái, thiếu log, chấp thuận sai cấp | Có những điều kiện loại không thể bù bằng tốc độ |
| Dữ liệu | Số sai lệch mapping, số bản ghi thiếu/trùng, chênh lệch đối soát | Nêu ngưỡng và cách xác nhận được duyệt |
| Kiến trúc/vận hành | Độ khó chuyển môi trường, nâng cấp, giám sát, khôi phục | Prototype không thay performance/load test |
| Tổng chi phí | Bản quyền, cấu hình, phát triển, tích hợp, bảo trì, sửa khi nâng cấp | Nêu giả định và phần chưa được ước lượng |

Nếu POC chỉ có năm đề nghị mua thì có thể **chứng minh logic**, nhưng không chứng minh hiệu năng với hàng nghìn đề nghị vào giờ cao điểm. Với yêu cầu tải, phải lập kịch bản kiểm thử hiệu năng riêng dựa trên số liệu khảo sát và mục tiêu đã ký.

## 13. Ghi nhận bằng chứng, kết quả và giới hạn thử

### 13.1. Phiếu kết quả một ca

| Trường | Ví dụ |
| --- | --- |
| Test / gap / requirement | POC-03 / GAP-P2P-07 / REQ-APP-03 |
| Môi trường/phiên bản | Sandbox, module workflow của phiên bản đã đánh giá, cấu hình v2 |
| Người chạy / người xác nhận | Tư vấn, QA/key user / process owner, chủ kiểm soát |
| Đầu vào | USER_REQ, VN01, 65.000.000 VND |
| Expected | Cấp 1 rồi cấp 2; trước duyệt cấp 2 không thể phát hành |
| Actual | Ghi trạng thái thực tế, tài khoản và thời gian cụ thể |
| Bằng chứng | ID giao dịch, export log, ảnh, kết quả truy xuất ở bước tiếp |
| Status | Pass / Fail / Partial / Unverified / Blocked |
| Giới hạn | Chưa thử tải cao, giao diện mobile hoặc quy trình nhiều pháp nhân |
| Hành động tiếp theo | Chuyển SIT, sửa cấu hình, mở issue hoặc cần quyết định nghiệp vụ |

### 13.2. Quy tắc phân loại

- **Pass:** Đạt **đủ tiêu chí được duyệt trong phạm vi thử**, có bằng chứng và người có quyền xác nhận.
- **Partial:** Chỉ đạt một phần; nêu đúng tiêu chí chưa đạt và tác động.
- **Fail:** Đã thử trong điều kiện hợp lệ nhưng không đạt expected.
- **Unverified:** Chưa có bằng chứng đủ để kết luận.
- **Blocked:** Không chạy được do phụ thuộc, môi trường, dữ liệu hoặc quyết định nghiệp vụ.

Kết quả **Partial/Unverified/Blocked** không được đổi thành Pass chỉ vì đối tác khẳng định “sẽ xử lý được”. Nếu một yêu cầu Must vẫn thất bại, phải giữ gap mở, ghi rủi ro/tác động, mốc cần quyết định và phương án thay thế.

### 13.3. Lưu bằng chứng có thể tái lập

Một bộ evidence tốt gồm: charter đã duyệt, dữ liệu mẫu/ID, phiên bản cấu hình, log, kết quả đối soát, ảnh hoặc bản xuất tương ứng, issue phát sinh, phiên bản đã thử lại và biên bản kết luận. Dữ liệu/tài khoản nhạy cảm phải được quản lý theo chính sách quyền truy cập.

Đặt tên bằng chứng theo **Gap ID + Test ID + phiên bản + ngày** để truy vết. Không ghi đè file cũ sau khi sửa cấu hình; cần giữ lịch sử để giải thích vì sao quyết định ban đầu thay đổi.

## 14. Từ prototype đến quyết định triển khai

Quy trình kiểm soát có thể diễn giải như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ được xác nhận"] --> B["Ghi gap, tác động và mức Must/Should/Could"]
    B --> C["Lập phương án và giả thuyết cần chứng minh"]
    C --> D["Chốt charter, dữ liệu, môi trường và expected"]
    D --> E["Prototype hoặc cấu hình thử"]
    E --> F{"Bằng chứng có đủ và đạt tiêu chí?"}
    F -->|Đạt| G["Xác nhận fit và quyết định thiết kế"]
    F -->|Chưa hoặc không| H["Ghi gap/issue, phân tích phương án khác"]
    H --> C
    G --> I["Baseline giải pháp, SOW, cấu hình và kế hoạch"]
    I --> J["SIT/UAT, đối soát và nghiệm thu"]
    J --> K["Go/no-go, cutover và hypercare"]
~~~

Sau thử nghiệm, có bốn dạng quyết định thường gặp:

1. **Chọn cấu hình chuẩn:** Có bằng chứng đạt, thống nhất tham số, quy trình và tài liệu bàn giao.
2. **Chọn phần mở rộng hoặc tích hợp:** POC chứng minh nguyên lý; đưa đặc tả, ước lượng, trách nhiệm, kiểm thử và hỗ trợ vào SOW trước khi cam kết.
3. **Thay đổi quy trình nghiệp vụ:** Process owner và chủ kiểm soát chấp thuận thiết kế thay thế, cập nhật SOP, đào tạo và test case.
4. **Không chọn/hoãn:** Chưa đáp ứng Must hoặc chi phí/rủi ro không chấp nhận; ghi lý do và người quyết định. Chỉ đưa vào giai đoạn sau khi điều kiện go-live vẫn được đáp ứng và phạm vi được phê duyệt.

**Một POC đạt không tự động cấp quyền thay đổi baseline hoặc phát sinh chi phí.** Tất cả lựa chọn phải được phê duyệt theo cơ chế dự án.

## 15. Gắn kết quả thử với SOW, RAID, SIT/UAT và go-live

### 15.1. Phạm vi đối tác và kiểm soát thay đổi

Nếu chọn cấu hình chuẩn, ghi rõ **tham số, phạm vi đơn vị, biến thể và tài liệu cấu hình** cần bàn giao. Nếu cần tùy chỉnh, ghi **đặc tả, giới hạn, quyền sở hữu/bảo trì theo hợp đồng, tương thích nâng cấp và ca nghiệm thu**. Nếu phụ thuộc hệ thống ngoài, ghi rõ đầu nguồn/đích, người cấp API, kết nối, mapping, lỗi/retry và phạm vi hỗ trợ.

Không dùng một email “đã thử được” thay cho việc cập nhật SOW/baseline nếu phương án làm thay đổi chi phí, thời hạn hoặc đầu ra đã cam kết. Yêu cầu bổ sung thật sự đi qua **change request**; lỗi không đạt tiêu chí đã phê duyệt được theo dõi là defect theo cơ chế chất lượng và hợp đồng thích hợp.

### 15.2. RAID

| RAID | Ví dụ phát sinh từ cấu hình thử | Hành động |
| --- | --- | --- |
| **Risk** | Bản cấu hình workflow có thể không tương thích lần nâng cấp dự kiến | Thử tương thích/đánh giá kế hoạch hỗ trợ, định chủ sở hữu |
| **Assumption** | Cho rằng đơn vị khác dùng cùng hạn mức phê duyệt | Xác nhận với process owner từng đơn vị trước thiết kế |
| **Issue** | POC-06 đã chứng minh sửa giá trị sau duyệt không kích hoạt duyệt lại | Tạo defect/gap, owner, phương án, hạn kiểm thử lại |
| **Dependency** | Lab tích hợp chưa chạy được khi chưa có môi trường hệ thống ngoài | Chốt đầu ra/owner/hạn cấp môi trường và tác động đến SIT |

### 15.3. SIT, UAT và cutover

Trước SIT, chuyển các ca đã chạy sang **test repository** với requirement ID, dữ liệu, expected và phạm vi. Mở rộng để thử **liên hệ thống, lỗi, retry và đối soát**. Trong UAT, người nghiệp vụ thực hiện và E2E owner cùng các chủ thể kiểm soát có thẩm quyền xác nhận kết quả.

Đối với dữ liệu chuyển đổi, kiểm tra quy tắc mới có làm thay đổi **mã, trạng thái, số dư hoặc lịch sử phê duyệt** cần di chuyển hay không. Trong diễn tập cutover, xác nhận tham số và phân quyền đã được chuyển sang môi trường đích, có kế hoạch khôi phục, hướng dẫn vận hành và điểm quyết định go/no-go. Trong hypercare, theo dõi các ngoại lệ thực tế còn tồn đọng so với ca thử.

## 16. Bài tập độc lập: chứng minh kiểm soát đặt hàng bằng cấu hình

**Bối cảnh độc lập với ví dụ P2P-07:** Một doanh nghiệp bán hàng dùng ERP để tiếp nhận đơn từ kênh thương mại điện tử. Quy trình đã được process owner phê duyệt cho bài tập:

- Đơn có **giá trị trước thuế không vượt 30.000.000 VND** và khách hàng còn trong hạn mức tín dụng có thể được xác nhận theo luồng thông thường.
- Đơn **trên 30.000.000 VND** phải được quản lý kinh doanh có thẩm quyền phê duyệt trước khi chuyển kho.
- Nếu dữ liệu khách hàng thiếu mã định danh bắt buộc, đơn phải vào trạng thái lỗi cần bổ sung dữ liệu.
- Mỗi đơn có **external_order_id** duy nhất; khi hệ thống bán hàng gửi lại cùng ID sau timeout, ERP không tạo đơn nghiệp vụ trùng.
- Người dùng kho không được sửa hạn mức tín dụng hoặc tự duyệt thay quản lý bán hàng.

Giả sử nhà cung cấp cho biết có thể cấu hình tất cả bằng chức năng chuẩn nhưng chưa trình diễn ca timeout/retry. Doanh nghiệp cần ra quyết định có đưa phương án này vào phạm vi triển khai không.

**Nhiệm vụ:**

1. Viết một **gap statement**, giả thuyết cấu hình thử và điều kiện khiến giả thuyết sai.
2. Thiết kế tối thiểu **sáu ca thử** gồm ca dưới ngưỡng, bằng ngưỡng, vượt ngưỡng, thiếu dữ liệu, retry và sai quyền.
3. Xác định tối thiểu **ba loại bằng chứng** để kết luận có thể dùng cấu hình chuẩn.
4. Giả sử sáu ca có kết quả: **4 Pass, 1 Fail (retry tạo đơn trùng), 1 Unverified (ca quyền chưa chạy)**. Tính tỷ lệ ca Pass và nêu kết luận về khả năng đóng gap nếu chống trùng là Must.
5. Xác định ai chấp thuận quy tắc nghiệp vụ và ai chịu trách nhiệm sửa lỗi tích hợp, với điều kiện trách nhiệm cụ thể còn tùy hợp đồng.

### 16.1. Gợi ý tự đối chiếu

**Gap statement:** ERP chưa được chứng minh đáp ứng xác nhận đơn theo ngưỡng, khóa quyền sửa hạn mức và chống trùng khi nhận đơn từ hệ thống ngoài; nếu sai có thể dẫn đến chuyển kho trái thẩm quyền hoặc nhân đôi đơn.

**Giả thuyết:** Trên phiên bản/gói dự kiến, cấu hình workflow, phân quyền và tiếp nhận giao dịch theo ID có thể xử lý đúng các ca thử mà không cần phát triển phần mở rộng; nếu một ca Must không đạt, giả thuyết không được xác nhận.

| Test | Đầu vào | Expected |
| --- | --- | --- |
| **EX-01** | Đơn 25.000.000 VND, dữ liệu đủ, tín dụng hợp lệ | Đi luồng thông thường |
| **EX-02** | Đơn 30.000.000 VND, dữ liệu đủ | **Bằng ngưỡng**: luồng thông thường |
| **EX-03** | Đơn 35.000.000 VND, dữ liệu đủ | Chờ quản lý bán hàng duyệt trước chuyển kho |
| **EX-04** | Đơn thiếu mã khách bắt buộc | Chặn/đưa vào xử lý lỗi, không chuyển sai |
| **EX-05** | Gửi lại cùng external_order_id sau timeout | Chỉ một đơn nghiệp vụ theo quy tắc chống trùng |
| **EX-06** | Tài khoản Kho sửa hạn mức hoặc tự duyệt | Bị từ chối, trạng thái và log đúng |

Bằng chứng gồm **ID/ảnh trạng thái giao dịch**, **log phê duyệt và quyền**, **bản đối chiếu ID từ nguồn sang ERP sau retry**, cùng phiên bản cấu hình và người xác nhận.

Tỷ lệ Pass = \(4/6\times100\%\approx66{,}67\%\). Vì một ca Must chống trùng **Fail**, gap **không thể đóng**; ca quyền Unverified cũng cần được thử trước kết luận. Nhóm dự án phải phân tích idempotency ở đầu nhận, hợp đồng API và phương án khắc phục; chạy lại các ca liên quan. Business process owner xác nhận quy tắc chuyển kho/phê duyệt, chủ kiểm soát xác nhận quyền; IT và đối tác xử lý theo phạm vi triển khai/hợp đồng, QA lưu kết quả.

## 17. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Demo thấy nút chức năng rồi đánh dấu gap đóng | Chưa biết ngoại lệ, phân quyền, trạng thái và dữ liệu có đúng | Thử theo charter và expected rõ ràng |
| Prototype màn hình được xem như sản phẩm chạy được | Không chứng minh tính toàn vẹn, tích hợp, tải, bảo mật | Phân biệt mục tiêu prototype với cấu hình thử và SIT/UAT |
| Vendor tự chọn dữ liệu demo | Dễ tránh trường hợp khó hoặc dữ liệu thật | Dùng ca và dữ liệu đại diện được chủ nghiệp vụ duyệt |
| Không thử ngay dưới/bằng/trên ngưỡng | Sai điều kiện biên, duyệt sai cấp | Có ca biên với điều kiện được viết rõ |
| Dùng superuser cho tất cả ca | Bỏ sót lỗ hổng phân quyền | Tài khoản vai trò và ca bị từ chối |
| Chỉ thử thành công, bỏ qua lỗi/retry | Trùng hoặc mất giao dịch khi gián đoạn | Ca timeout, idempotency, đối soát |
| Ghi kết quả Pass khi phụ thuộc chưa sẵn | Giấu giới hạn thử, tạo cam kết không có căn cứ | Ghi Blocked/Unverified và người/hạn xử lý |
| Cộng tỷ lệ Pass để bù một Must thất bại | Rủi ro trọng yếu vẫn tồn tại | Đánh giá theo từng điều kiện bắt buộc |
| Sửa cấu hình nhưng không chạy hồi quy | Ca cũ có thể hỏng sau khi chỉnh | Quản lý phiên bản, chạy lại ca bị ảnh hưởng |
| Không ghi SOW sau khi POC | Phương án khả thi nhưng không có nghĩa vụ bàn giao | Đưa đầu ra, hạn, chi phí, tiêu chí vào cam kết |
| Không có người nghiệp vụ ký kết quả | Giải pháp kỹ thuật có thể sai yêu cầu | Chủ quy trình và chủ kiểm soát xác nhận đúng phạm vi |
| Xem POC đạt là cho phép go-live | Chưa thử tải, di chuyển, tích hợp chính thức và vận hành | Hoàn tất SIT/UAT, cutover, đối soát và quyết định go/no-go |

## 18. Checklist chốt phương án fit-gap sau prototype/cấu hình thử

- [ ] Yêu cầu gốc và gap có ID, người sở hữu, mức bắt buộc và tác động đến quy trình đầu cuối.
- [ ] Đã phân tích các phương án chuẩn hóa quy trình, cấu hình, phần mở rộng, tích hợp và workaround phù hợp.
- [ ] Có giả thuyết có thể bác bỏ và câu hỏi quyết định cụ thể cần trả lời.
- [ ] Charter ghi rõ phạm vi, ngoài phạm vi, phiên bản, license, môi trường, dữ liệu, vai trò và người xác nhận.
- [ ] Bộ ca có tình huống thường, biên, ngoại lệ, quyền, trạng thái và kết quả ở hệ thống tiếp theo.
- [ ] Những chính sách về tài chính, phân quyền, thuế và dữ liệu đã được đúng chủ thể phê duyệt.
- [ ] Có expected và actual cho từng ca, log/chứng từ/bản đối soát kèm ID và thời điểm.
- [ ] Phân loại Pass/Fail/Partial/Unverified/Blocked chính xác; không tự biến thiếu bằng chứng thành Pass.
- [ ] Kết quả bị Fail hoặc bị Blocked có owner, nguyên nhân, phương án, hạn và kế hoạch kiểm thử lại.
- [ ] Sau khi chỉnh cấu hình đã chạy các ca hồi quy chịu ảnh hưởng, lưu lịch sử phiên bản.
- [ ] Các giới hạn POC được công bố: tải, dữ liệu, môi trường, tích hợp, quy định địa phương hoặc phạm vi pháp nhân.
- [ ] Quyết định chọn phương án/ngoại lệ được phê duyệt đúng thẩm quyền, ghi trong decision log.
- [ ] Đầu ra cần phát triển/cấu hình/tích hợp được ghi vào thiết kế, SOW, kế hoạch, chi phí và tiêu chí nghiệm thu.
- [ ] Requirement → gap → prototype/test → evidence → decision → SIT/UAT được truy vết.
- [ ] Đã đánh giá tác động đến dữ liệu chuyển đổi, phân quyền, đối soát, cutover, hypercare và đội vận hành tiếp nhận.

**Kết quả mong đợi:** Chứng minh phương án fit-gap bằng prototype hoặc cấu hình thử có nghĩa là **biến một giả thuyết về khả năng đáp ứng ERP thành kết luận có căn cứ**, với dữ liệu đầu vào, tiêu chí rõ ràng, bằng chứng tái lập và người có quyền xác nhận. Nhờ vậy, doanh nghiệp có thể chốt thiết kế và phạm vi đối tác trên cơ sở kiểm chứng, hạn chế tùy chỉnh không cần thiết và phát hiện sớm những khoảng trống có thể chặn kiểm thử, nghiệm thu hoặc chuyển đổi hệ thống.
