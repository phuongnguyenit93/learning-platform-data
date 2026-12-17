# So sánh chi phí vòng đời và khả năng xuất dữ liệu khi thay giải pháp

> **Chương:** Lựa chọn giải pháp  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. So sánh các phương án ERP theo **tổng chi phí vòng đời (Total Cost of Ownership — TCO)**, bao gồm cả vận hành, nâng cấp và chi phí rời khỏi giải pháp.
2. Phân biệt **sao lưu/khôi phục** với **xuất dữ liệu có thể sử dụng để chuyển đổi**; nhận diện các hình thức phụ thuộc nhà cung cấp (vendor lock-in).
3. Lập yêu cầu xuất dữ liệu trong RFP/hợp đồng, kiểm chứng bằng thử nghiệm thực tế và đánh giá mức độ đầy đủ, chính xác, nhất quán, an toàn của dữ liệu.
4. Đánh giá đồng thời mức đáp ứng nghiệp vụ, chi phí, rủi ro chuyển đổi và khả năng duy trì quyền kiểm soát dữ liệu khi lựa chọn ERP.
5. Thiết kế kế hoạch thoát giải pháp (exit plan) để thay nhà cung cấp, chuyển mô hình triển khai hoặc kết thúc hợp đồng có kiểm soát.

## 2. Vì sao giá mua ban đầu không đủ để chọn ERP?

Một giải pháp có phí thuê bao hoặc phí triển khai thấp có thể phát sinh chi phí lớn trong năm thứ ba khi số người dùng tăng, cần tùy biến, nâng cấp hoặc tích hợp thêm nhà máy. Đến khi thay giải pháp, doanh nghiệp còn có thể phải trả tiền **trích xuất dữ liệu, giải mã cấu trúc riêng, tái dựng các quan hệ chứng từ, lưu trữ lịch sử và chạy song song hai hệ thống**.

Do đó, khi đánh giá nhà cung cấp, cần hỏi đồng thời:

- **Nếu sử dụng giải pháp này trong kỳ đánh giá, tổng chi phí kinh tế là bao nhiêu và phát sinh vào năm nào?**
- **Nếu cần chuyển sang giải pháp khác, tổ chức có thể tự lấy dữ liệu nào, dưới dạng nào, nhanh đến mức nào, với phí và quyền truy cập ra sao?**
- **Phần dữ liệu lấy ra có đủ để vận hành, đối soát, kiểm toán, tra cứu và chuyển tiếp quy trình nghiệp vụ hay không?**
- **Có thể chứng minh các cam kết bằng hợp đồng và thử nghiệm hay chỉ nhận được lời giới thiệu trong bản chào hàng?**

TCO đo phần chi phí có thể ước lượng; khả năng xuất dữ liệu giúp xác định **chi phí tương lai, thời gian chuyển đổi và rủi ro phụ thuộc**. Một phương án rẻ hơn về hiện giá vẫn có thể không đạt điều kiện tối thiểu về dữ liệu hoặc tuân thủ. Ngược lại, không nên loại một phương án chỉ vì nó dùng định dạng riêng nếu nhà cung cấp cung cấp được cơ chế xuất, tài liệu và bằng chứng chuyển đổi đủ tin cậy.

### Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **TCO** | Chi phí để mua, triển khai, sử dụng, bảo trì và kết thúc giải pháp trong một kỳ xác định là bao nhiêu? | Triển khai, thuê bao, nhân sự nội bộ, tích hợp, vận hành, xuất dữ liệu |
| **Data portability — khả năng di chuyển dữ liệu** | Dữ liệu có được bàn giao ở dạng đủ đầy, được mô tả và xử lý được bên ngoài hệ thống cũ không? | CSV/JSON kèm lược đồ, API xuất, file đính kèm, lịch sử thay đổi và quan hệ chứng từ |
| **Exit readiness — mức sẵn sàng rời giải pháp** | Tổ chức có quyền, năng lực và kế hoạch để chuyển đổi mà không làm gián đoạn nghiệp vụ không? | Điều khoản bàn giao, thử xuất dữ liệu, người phụ trách, kế hoạch cutover và vận hành song song |

**Lưu ý:** Có quyền sở hữu dữ liệu theo hợp đồng không tự bảo đảm có thể xuất đủ dữ liệu; cũng như có nút “Export” không có nghĩa dữ liệu có thể nhập vào ERP khác.

## 3. Xác định cùng phạm vi và kỳ so sánh trước khi tính TCO

Các phương án chỉ so sánh được khi có **cùng phạm vi chức năng, cùng mức dịch vụ mục tiêu và cùng kỳ tính toán**, hoặc các khác biệt đã được điều chỉnh và giải thích.

Ví dụ, báo giá SaaS chỉ bao gồm mua hàng, bán hàng và kho, còn báo giá tự quản trị bao gồm cả tài chính, tích hợp ngân hàng và báo cáo quản trị: không được so trực tiếp tổng giá của hai báo giá để kết luận phương án nào rẻ hơn.

Trước khi đánh giá, thống nhất:

| Nhóm giả định | Cần chốt |
|---|---|
| **Phạm vi nghiệp vụ** | Quy trình đầu cuối, phân hệ, pháp nhân, đơn vị, địa điểm, nhóm người dùng, ngoại lệ |
| **Mức dịch vụ** | Số giao dịch, khả năng đáp ứng, thời gian gián đoạn chấp nhận, hỗ trợ, dự phòng và khôi phục |
| **Tích hợp** | WMS, POS, CRM, ngân hàng, thuế/hóa đơn, nhân sự và hệ thống dữ liệu liên quan |
| **Dữ liệu** | Đối tượng phải chuyển vào ERP, độ sâu lịch sử, dữ liệu phải lưu giữ, đối tượng phải xuất được khi rời ERP |
| **Thời gian** | Năm 0 đầu tư, thời điểm go-live, số năm vận hành, gia hạn và giả định kết thúc/thay giải pháp |
| **Tài chính** | Đồng tiền, tỷ giá, lạm phát, thuế, giá danh nghĩa hay giá cố định, tỷ lệ chiết khấu |
| **Nguồn lực nội bộ** | PM, kiến trúc, key user, bảo mật, dữ liệu, UAT, đào tạo, đội vận hành và backfill |
| **Rủi ro** | Phụ thuộc nhà cung cấp, tùy biến, tăng giá, ngừng dịch vụ, quyền truy cập sau hết hạn |

Trong giai đoạn lựa chọn, cần khảo sát **fit-gap** để biết chức năng nào dùng chuẩn, chức năng nào cần cấu hình, tích hợp, thay đổi quy trình hoặc phát triển riêng. Các quyết định này ảnh hưởng trực tiếp đến cả TCO và khả năng chuyển dữ liệu về sau.

## 4. Các thành phần chi phí vòng đời ERP

### 4.1. TCO theo giai đoạn

| Giai đoạn | Chi phí cần đưa vào | Điểm dễ bị bỏ sót |
|---|---|---|
| **Lựa chọn và ký hợp đồng** | Phân tích yêu cầu, RFP, demo/PoC, đánh giá bảo mật, pháp lý và đàm phán | Phí khảo sát hoặc phí khởi tạo ban đầu, chi phí tư vấn và thẩm định |
| **Triển khai ban đầu** | License/phí thiết lập, fit-gap, cấu hình, phát triển, tích hợp, báo cáo, dữ liệu, UAT, đào tạo, cutover | Giờ của key user, làm sạch master data, kiểm thử quyền, chạy thử cutover |
| **Ổn định sau go-live** | Hypercare, hỗ trợ ngoài giờ, lỗi tồn đọng, tăng cường hạ tầng | Chạy song song hệ thống cũ và mới, hỗ trợ ở nhiều kho/nhà máy |
| **Vận hành thường xuyên** | Thuê bao, hosting/cloud, support, quản trị nội bộ, tích hợp, lưu trữ, sao lưu, giám sát | Giá theo giao dịch, người dùng, dung lượng, API, môi trường thử nghiệm |
| **Thay đổi và nâng cấp** | Nâng phiên bản, kiểm thử hồi quy, điều chỉnh báo cáo/phân quyền, bổ sung địa điểm/phân hệ | Tùy biến cũ cần sửa lại, ứng dụng bên thứ ba không còn tương thích |
| **Gia hạn** | Phí gia hạn, tăng giá, điều chỉnh gói hỗ trợ, thương lượng lại SLA | Bậc giá sau hết ưu đãi, mức tăng giá không có trần |
| **Rời giải pháp/thoát hợp đồng** | Xuất dữ liệu, tài liệu lược đồ, hỗ trợ chuyển đổi, đối soát, vận hành song song, lưu trữ lịch sử, đóng tài khoản | Phí egress, phí dịch vụ chuyên gia, thời hạn truy cập ngắn, thiếu quyền xuất bản ghi đã khóa |

### 4.2. So sánh chi phí theo mô hình triển khai

| Khoản mục | SaaS/cloud do nhà cung cấp quản lý | ERP tự quản trị/on-premise hoặc tự quản trị trên cloud |
|---|---|---|
| Ban đầu | Thường có phí thiết lập, cấu hình, tích hợp và đào tạo | Thường có chi phí hạ tầng, license, triển khai và vận hành ban đầu |
| Định kỳ | Thuê bao và các khoản theo người dùng, giao dịch, lưu trữ, API | Hạ tầng, bản quyền/bảo trì, nhân sự vận hành, sao lưu, bảo mật |
| Nâng cấp | Nhà cung cấp vận hành nền tảng nhưng khách hàng vẫn kiểm thử tích hợp/tùy biến | Khách hàng tổ chức nhiều công việc nâng cấp, kiểm thử và bảo trì |
| Mở rộng | Theo bậc giá, gói dịch vụ hoặc hợp đồng | Theo tài nguyên, thiết bị, license và năng lực IT |
| Kết thúc | Cần rõ quyền xuất, định dạng, chi phí hỗ trợ và thời hạn bàn giao | Cần quyền truy cập hệ thống và dữ liệu, khả năng lấy cấu trúc, license đọc lịch sử |

Đây là **xu hướng khả dĩ**, không phải quy luật: chi phí thực tế phụ thuộc hợp đồng, kiến trúc, mức tùy biến, dung lượng dữ liệu, phương thức tích hợp và năng lực vận hành của từng doanh nghiệp.

### 4.3. Công thức TCO và giá trị hiện tại

Trong kỳ đánh giá từ năm 0 đến năm N:

\[
\mathrm{TCO}=\sum_{t=0}^{N}\left(I_t+O_t+X_t\right)
\]

\[
\mathrm{PV(TCO)}=\sum_{t=0}^{N}\frac{I_t+O_t+X_t}{(1+r)^t}
\]

Trong đó:

- **Iₜ:** chi phí đầu tư, triển khai và thay đổi được ghi nhận ở năm t.
- **Oₜ:** chi phí vận hành và hỗ trợ ở năm t.
- **Xₜ:** chi phí kết thúc/di chuyển dữ liệu, nếu tình huống đánh giá giả định có exit ở năm t.
- **r:** tỷ lệ chiết khấu hằng năm phù hợp quy ước tài chính.

Không tự động cho chi phí exit vào tất cả năm: chỉ tính ở thời điểm và kịch bản có khả năng phát sinh, hoặc đưa vào kịch bản rủi ro riêng. Với dự án so sánh **hai giải pháp cùng có kế hoạch thay ở cuối năm 5**, cả hai phải cùng tính chi phí thoát ở năm 5. Nếu dự án chỉ xét sử dụng liên tục và chưa có ý định thay, có thể trình bày **TCO sử dụng** và **TCO trong kịch bản exit**, ghi rõ sự khác nhau.

**Không đếm trùng:** nếu phí chuyển đổi đã gồm trong hợp đồng triển khai giải pháp mới, không ghi lại toàn bộ phí đó như khoản độc lập của hệ thống cũ. Nếu chi phí nhà cung cấp bao gồm hạ tầng, không tự thêm phí hạ tầng trùng lặp. Phân biệt chi phí đã phát sinh không thể thu hồi (sunk cost) với dòng tiền còn thay đổi được khi quyết định giữa các phương án.

## 5. Các dạng phụ thuộc nhà cung cấp và chi phí chuyển đổi

Vendor lock-in không chỉ đến từ định dạng tệp dữ liệu. Một giải pháp có thể xuất dữ liệu tốt nhưng vẫn gây khó khăn khi thay vì quy tắc nghiệp vụ, tích hợp hoặc quy trình vận hành gắn chặt vào nền tảng đó.

| Dạng phụ thuộc | Biểu hiện | Hệ quả khi thay ERP |
|---|---|---|
| **Dữ liệu** | Chỉ xuất được bản ghi hiện tại; thiếu khóa liên kết, lịch sử duyệt, file đính kèm | Phải tái dựng quan hệ và lịch sử, tăng đối soát |
| **Định dạng/công cụ** | Tệp riêng không có tài liệu hoặc đòi hỏi phần mềm nhà cung cấp để đọc | Tăng phụ thuộc chuyên gia, chi phí chuyển đổi |
| **Tùy biến** | Nghiệp vụ cốt lõi nằm trong code/script riêng, không có tài liệu | Khó chuyển logic sang sản phẩm mới |
| **Tích hợp** | API đóng, kết nối phụ thuộc middleware hoặc tài khoản của nhà cung cấp | Phải viết lại/di chuyển các giao diện |
| **Danh tính và quyền** | Vai trò, quyền, luồng duyệt chỉ mô tả trong hệ thống cũ | Khó tái lập phân quyền và kiểm soát SoD |
| **Vận hành/hợp đồng** | Thiếu thời gian truy cập sau chấm dứt, phí hỗ trợ xuất không xác định | Tăng chi phí, rủi ro gián đoạn và mất quyền tra cứu |
| **Kiến thức** | Chỉ đối tác triển khai hiểu cấu hình, tài liệu không bàn giao | Khó đánh giá dữ liệu và tổ chức chuyển đổi độc lập |

Có thể ước lượng **chi phí chuyển đổi** bằng:

\[
\mathrm{SwitchingCost} =
\mathrm{Export}+\mathrm{Transform}+\mathrm{Rebuild}+
\mathrm{Reconcile}+\mathrm{ParallelRun}+\mathrm{Retention}
\]

Đây là các **nhóm chi phí cần khảo sát**, không phải một công thức cố định cho mọi dự án. Ví dụ phí trích xuất có thể bằng 0 nhưng chi phí làm sạch và tái thiết lập liên kết chứng từ vẫn lớn. Một số doanh nghiệp có thể phải tiếp tục thuê quyền truy cập chỉ đọc trong nhiều năm theo nhu cầu lưu giữ và tra cứu.

## 6. Phải xuất được những dữ liệu nào?

Để thoát giải pháp hiệu quả, cần xây dựng **danh mục đối tượng dữ liệu xuất (export inventory)** tương ứng với quy trình, phân hệ và nghĩa vụ lưu trữ của doanh nghiệp.

### 6.1. Danh mục khuyến nghị

| Nhóm dữ liệu | Ví dụ | Kiểm tra khi xuất |
|---|---|---|
| **Dữ liệu chủ** | Khách hàng, nhà cung cấp, hàng hóa, đơn vị tính, kho, tài khoản kế toán, trung tâm chi phí | Mã định danh, trạng thái hiệu lực, các mã thay thế/đối chiếu |
| **Dữ liệu giao dịch** | Yêu cầu/đơn mua, phiếu nhập/xuất, đơn bán, hóa đơn, bút toán, thanh toán | Số chứng từ, dòng chi tiết, ngày, kỳ, tiền tệ, số lượng, trạng thái |
| **Giao dịch còn mở** | PO chưa nhận đủ, đơn bán chưa giao, công nợ chưa tất toán, tồn đầu kỳ | Số dư còn lại, quan hệ với bản ghi gốc, ngoại lệ đang xử lý |
| **Lịch sử và trạng thái luồng duyệt** | Người tạo, người duyệt, thời điểm duyệt, lý do từ chối, phiên bản chứng từ | Có đủ bằng chứng tái dựng đường đi nghiệp vụ không? |
| **Tệp đính kèm** | Hóa đơn, hợp đồng, ảnh, chứng từ scan, bảng tính, biên bản | File gốc, checksum, tên/loại tệp, liên kết đến chứng từ, quyền truy cập |
| **Cấu hình và tham chiếu** | Cơ cấu tổ chức, mã thuế, mapping tài khoản, rule phê duyệt, mã trạng thái | Có bản mô tả đủ để tái cấu hình trên hệ thống mới không? |
| **Người dùng và quyền** | Danh sách vai trò, nhóm, phạm vi đơn vị/kho và quyền hành động | Bản xuất có phản ánh SoD và quyền tại thời điểm chốt không? |
| **Audit trail và nhật ký** | Thay đổi quan trọng, truy cập, tác vụ tích hợp, dấu vết xử lý lỗi | Có đúng thời gian, tác nhân, hành động và chính sách lưu giữ không? |
| **Báo cáo/lưu trữ** | Báo cáo đã khóa, sổ chi tiết, đối soát, chỉ tiêu lịch sử | Có thể tra cứu, xuất và chứng minh kết quả tại thời điểm gốc không? |

Không phải mọi dữ liệu đều cần **nạp vào ERP kế tiếp**. Cần chia ba loại:

1. **Dữ liệu vận hành chuyển tiếp:** cần nằm trong giải pháp mới để tiếp tục giao dịch, như đơn mở, công nợ và số dư.
2. **Dữ liệu lịch sử cần tra cứu/kiểm toán:** có thể lưu trong kho dữ liệu lưu trữ độc lập đủ bảo mật, truy xuất và thời hạn theo quy định.
3. **Dữ liệu phải hủy theo lịch lưu giữ:** không chuyển tiếp vô hạn chỉ vì xuất dữ liệu dễ; cách xóa/lưu giữ phải phù hợp chính sách và nghĩa vụ áp dụng.

### 6.2. Định dạng xuất có đủ để dùng được không?

Các cách cung cấp thường gặp:

| Cách xuất | Ưu điểm | Hạn chế cần xác minh |
|---|---|---|
| **CSV/TSV, Excel** | Dễ đọc, xử lý bảng dữ liệu; phù hợp nhiều master data | Có thể mất cấu trúc cha-con, kiểu dữ liệu, zero đầu mã, Unicode hoặc phần thập phân khi mở sai |
| **JSON/XML** | Có khả năng mô tả dữ liệu phân cấp và liên kết | Cần lược đồ và quy ước phiên bản; không mặc nhiên đầy đủ lịch sử |
| **API xuất dữ liệu** | Hỗ trợ tự động hóa và xuất tăng dần | Giới hạn phân trang, số lần gọi, thời hạn token, quyền và tốc độ |
| **Database dump** | Có thể lấy nhiều bảng và dữ liệu kỹ thuật | Có thể phụ thuộc schema, phiên bản DB, license, dữ liệu mã hóa hoặc logic ứng dụng |
| **Bản sao lưu hệ thống** | Phục vụ khôi phục về môi trường tương thích | Chưa chắc đọc/nhập được ngoài ERP cũ; không thay thế một cơ chế export |
| **Bộ dữ liệu bàn giao kèm manifest** | Kiểm kê file, mô tả bản ghi, phiên bản, checksum và liên kết | Phải kiểm tra thực sự có đủ đối tượng, quy ước và khả năng khôi phục ngữ nghĩa |

**Khả năng khôi phục từ backup** và **khả năng chuyển sang ERP mới** là hai bài kiểm tra khác nhau. Một bản backup chỉ có thể khôi phục trên môi trường do nhà cung cấp sở hữu không chứng minh tính di động.

Mỗi loại xuất nên kèm:

- **Data dictionary/schema:** tên trường, loại dữ liệu, độ dài, giá trị hợp lệ, trường bắt buộc, bảng mã và mã tham chiếu.
- **Khóa và quan hệ:** ID ổn định, liên kết giữa header–line, chứng từ nguồn–chứng từ kế toán, quan hệ đối tượng–tệp.
- **Thông tin ngữ nghĩa:** các trạng thái nghiệp vụ, dấu âm/dương, tỷ giá và tiền tệ, quy tắc làm tròn, múi giờ và thời gian hiệu lực.
- **Khả năng tái chạy:** xuất toàn bộ, xuất phần thay đổi (delta), checkpoint, thời điểm snapshot nhất quán.
- **Bảo mật:** phương thức xác thực, mã hóa truyền/lưu trữ, kiểm soát người nhận, ghi nhật ký xuất và thời hạn xóa gói xuất.

Định dạng “mở” giúp giảm phụ thuộc nhưng **không tự bảo đảm tương thích ngữ nghĩa**. Ví dụ dữ liệu PO trong CSV cần mô tả rõ số lượng đặt, số lượng đã nhận, số lượng đã hủy và đơn vị tính để giải pháp mới tái lập trạng thái đúng.

## 7. Tiêu chí đo khả năng xuất dữ liệu

Không đánh giá bằng nhãn “có API” hoặc “export được Excel”. Nên xây bộ tiêu chí kiểm chứng và bằng chứng.

| Tiêu chí | Câu hỏi kiểm chứng | Bằng chứng chấp nhận |
|---|---|---|
| **Độ bao phủ** | Có xuất đầy đủ các đối tượng trong export inventory, kể cả bản ghi đã khóa/đã hủy và tệp đính kèm cần lưu giữ? | Ma trận đối tượng × chức năng xuất, kiểm kê trường hợp ngoại lệ |
| **Tính toàn vẹn** | ID, quan hệ header–line, số dư, giá trị tiền tệ và dấu vết có giữ nguyên? | Đối soát số bản ghi, khóa, tổng tiền và liên kết |
| **Khả năng diễn giải** | Có data dictionary, mã trạng thái, quy tắc tiền tệ/múi giờ, quy tắc chuyển đổi? | Bộ schema, tài liệu và mapping đã thử được |
| **Tốc độ và quy mô** | Xuất được dữ liệu thật ở quy mô dự kiến trong cửa sổ cutover? | Kết quả chạy thử có thời gian, throughput và lỗi |
| **Khả năng độc lập** | Khách hàng có thể tự khởi tạo export sau khi được phân quyền; có phụ thuộc chuyên gia/phí phát sinh? | Demo trực tiếp bằng tài khoản khách hàng và hợp đồng |
| **An toàn** | Dữ liệu truyền đi có bảo vệ, ghi nhật ký, phân quyền và kiểm soát xóa? | Báo cáo kiểm thử quyền, bằng chứng kiểm soát truyền/lưu |
| **Tính sẵn có khi kết thúc** | Có quyền truy cập và hỗ trợ xuất trong thời hạn xác định sau khi thông báo chấm dứt? | Điều khoản hợp đồng, phụ lục exit và SLA |
| **Tính lặp lại** | Có xuất lại được cùng mốc snapshot, sửa lỗi thiếu và xuất delta trước cutover? | Log thử xuất, manifest, phiên bản và quy trình retry |

Đối với đối tượng trọng yếu như số dư công nợ và tồn kho, ngưỡng đối soát nên **rất chặt và được chủ dữ liệu phê duyệt**, có phương pháp xử lý chênh lệch được ghi lại. Không dùng một tỷ lệ “99% dữ liệu” cho mọi loại: 1% bản ghi lỗi có thể tương đương hàng nghìn giao dịch hoặc một số dư trọng yếu.

## 8. Thiết kế bằng chứng trước khi ký hợp đồng

### 8.1. Đưa yêu cầu ra RFP và chứng minh bằng PoC

Yêu cầu nhà cung cấp trả lời theo cấu trúc:

| Mã | Yêu cầu RFP minh họa | Bằng chứng bắt buộc |
|---|---|---|
| EXP-01 | Xuất toàn bộ khách hàng, nhà cung cấp và sản phẩm với ID ổn định và khóa liên kết | File mẫu + data dictionary + sơ đồ quan hệ |
| EXP-02 | Xuất chứng từ mua/bán, dòng chi tiết, trạng thái và lịch sử luồng duyệt thuộc phạm vi | File mẫu + kết quả đối chiếu chứng từ end-to-end |
| EXP-03 | Xuất tệp đính kèm cùng ánh xạ tới đúng chứng từ | Gói dữ liệu + manifest và checksum |
| EXP-04 | Có cơ chế xuất tăng dần hoặc phương án giảm thời gian dừng giao dịch | Mô tả API/delta, giới hạn kỹ thuật, thời gian chạy thử |
| EXP-05 | Khách hàng được thực hiện export với vai trò và quyền được quản lý | Demo thao tác, ma trận quyền, audit log |
| EXP-06 | Bàn giao dữ liệu và hỗ trợ kết thúc hợp đồng trong thời hạn, phí và SLA xác định | Dự thảo phụ lục exit có điều kiện rõ ràng |
| EXP-07 | Hỗ trợ xuất ở quy mô dữ liệu dự kiến khi kết thúc năm thứ N | Kết quả thử khối lượng, giới hạn dung lượng và thời gian |

Chỉ ghi “Compliant/Đáp ứng” khi có căn cứ. Tách rõ **đáp ứng sẵn**, **phải phát triển bổ sung**, **đối tác thực hiện**, **chưa hỗ trợ**, **chưa được chứng minh**. Với các khoảng trống, yêu cầu chi phí, thời hạn và quyết định phạm vi trước khi chốt so sánh TCO.

### 8.2. Kịch bản thử xuất dữ liệu

Giả sử PoC sử dụng dữ liệu giả lập hoặc đã che thông tin nhạy cảm, gồm:

- 500 nhà cung cấp và 1.000 mã hàng, có mã tiếng Việt và ký tự Unicode.
- 20.000 đơn mua với nhiều dòng chi tiết; có đơn đã hủy, đơn nhận một phần và đơn hoàn tất.
- 3.000 chứng từ nhập kho; một số có lô, kho và vị trí lưu trữ.
- 2.000 hóa đơn phải trả, nhiều loại tiền tệ, số thập phân và liên kết với PO/phiếu nhận.
- 6.000 tệp đính kèm liên kết đến chứng từ.

Đây là **bộ dữ liệu thử minh họa**, không phải cấu hình hoặc ngưỡng bắt buộc cho mọi ERP. Quy mô PoC phải tương xứng nhu cầu thực tế và cần có bài thử tải riêng trước khi cam kết cửa sổ cutover.

Quy trình thử:

1. **Tạo baseline:** chụp số lượng bản ghi, tổng số tiền theo tiền tệ, số dòng, trạng thái và các quan hệ quan trọng tại một thời điểm xác định.
2. **Thực hiện xuất:** dùng tài khoản và quyền mà doanh nghiệp sẽ có khi vận hành; ghi thời gian bắt đầu/kết thúc, API/file, phiên bản và lỗi.
3. **Kiểm tra kết cấu:** schema, mã ký tự, ngày giờ, số thập phân, độ dài trường, khóa, tệp đính kèm và manifest.
4. **Đối soát nghiệp vụ:** kiểm tra đếm bản ghi, đối chiếu tổng số lượng/số tiền theo đối tượng, so khóa header–line và chứng từ liên quan.
5. **Tái nhập thử:** nạp một tập con vào kho dữ liệu trung gian hoặc mô hình hệ thống đích thử nghiệm; phục hồi trạng thái của các quy trình P2P/O2C mẫu.
6. **Thử xuất delta:** tạo thêm và sửa một số giao dịch được phép; kiểm tra có thể phân biệt bản ghi mới, cập nhật và hủy.
7. **Báo cáo sai lệch:** lập danh sách thiếu dữ liệu, trường mất nghĩa, thời gian vượt giới hạn, chi phí thao tác và hướng xử lý.

### 8.3. Ví dụ biên bản đối soát

| Đối tượng thử | Dữ liệu nguồn | Kết quả xuất | Điều kiện cần đạt |
|---|---:|---:|---|
| Nhà cung cấp | 500 | 500 | 500 ID duy nhất, đủ trường bắt buộc, không sai mã |
| Đơn mua | 20.000 | 20.000 | Đủ header và line, không mất liên kết |
| Hóa đơn AP | 2.000 | 2.000 | Đủ số lượng và tổng giá trị theo tiền tệ/kỳ, sai lệch được giải trình |
| Tệp đính kèm | 6.000 | 6.000 | Đủ file, checksum và liên kết đến chứng từ |

Các con số ở cột **Kết quả xuất** là **đích nghiệm thu kỳ vọng của bộ dữ liệu thử**, không phải kết quả thực nghiệm đã xảy ra. Dự án phải ghi số thực tế từ PoC vào biên bản trước khi quyết định.

Đối với các số tiền, không chỉ so tổng toàn bộ: cần so theo pháp nhân, tài khoản, tiền tệ, kỳ và trạng thái để tránh sai lệch bù trừ. Với dữ liệu tài chính, chênh lệch do quy tắc làm tròn phải được mô tả và chủ dữ liệu phê duyệt.

## 9. Ví dụ tính TCO: chi phí rời giải pháp có thể đổi kết luận

> **Tình huống giả định:** Công ty Minh Hải lựa chọn ERP cho một pháp nhân, hai kho và các quy trình mua–bán–tồn kho–tài chính. Hai phương án đã được kiểm tra đáp ứng cùng phạm vi tối thiểu. Công ty xét sử dụng năm 0–5 và **giả định cần xuất dữ liệu, kết thúc giải pháp ở cuối năm 5** để so sánh khả năng chuyển đổi. Số liệu chỉ phục vụ học tính, không phải báo giá thị trường.

### 9.1. Giả định

- **Phương án A:** ERP SaaS do nhà cung cấp quản lý; đầu tư năm 0 thấp, chi phí vận hành tăng theo nhu cầu.
- **Phương án B:** ERP do doanh nghiệp tự quản trị; đầu tư ban đầu cao hơn, có quyền truy cập dữ liệu/công cụ xuất phù hợp.
- Đơn vị: **tỷ VND**; các khoản đã ước tính theo cùng phạm vi và theo giá cố định trong mô hình, chưa xét thuế và không mô hình hóa lạm phát.
- Chi phí năm 0 phát sinh đầu kỳ; chi phí các năm 1–5 phát sinh cuối năm. **Tỷ lệ chiết khấu 10%/năm**, dùng nhất quán cho hai phương án.
- Chi phí exit là **phí trích xuất, xử lý, đối soát và hỗ trợ chuyển đổi có thể quy cho hệ thống được thay**. Không tính đầu tư giải pháp thay thế tương lai vì chưa xác định, và không dùng con số này làm lời hứa của nhà cung cấp.
- Hai phương án cùng có giả định **bàn giao dữ liệu cuối năm 5**. Mọi mức phí exit chưa được kiểm chứng phải được đánh dấu thành giả định/rủi ro.

### 9.2. TCO trong kịch bản exit ở cuối năm 5

| Khoản/năm | A — SaaS | B — Tự quản trị | Ghi chú |
|---|---:|---:|---|
| **Năm 0:** triển khai, dữ liệu, tích hợp, đào tạo | 3,00 | 5,00 | Có cả nguồn lực nội bộ và điều kiện hạ tầng phù hợp |
| **Năm 1:** vận hành | 1,50 | 1,70 | Hỗ trợ, hosting/license, nhân lực |
| **Năm 2:** vận hành | 1,60 | 1,80 | Theo tăng trưởng giả định |
| **Năm 3:** vận hành | 1,80 | 1,90 | Gồm bảo trì và tích hợp |
| **Năm 4:** vận hành | 2,00 | 2,00 | Theo nhu cầu vận hành |
| **Năm 5:** vận hành | 2,20 | 2,10 | Chưa gồm exit |
| **Cuối năm 5:** exit, xuất dữ liệu và chuyển giao | 1,20 | 0,50 | Giả định hợp đồng và khả năng export khác nhau |
| **TCO chưa chiết khấu** | **13,30** | **15,00** | Tổng dòng chi theo năm |
| **PV(TCO), r = 10%** | **10,515** | **12,441** | Giá trị hiện tại của chi phí |

Đối soát chưa chiết khấu:

- A: 3,00 + 1,50 + 1,60 + 1,80 + 2,00 + 2,20 + 1,20 = **13,30 tỷ VND**.
- B: 5,00 + 1,70 + 1,80 + 1,90 + 2,00 + 2,10 + 0,50 = **15,00 tỷ VND**.

Ví dụ tính PV của A:

\[
\begin{aligned}
\mathrm{PV(TCO_A)} ={}& 3,00
+\frac{1,50}{1,10}
+\frac{1,60}{1,10^2}
+\frac{1,80}{1,10^3}\\
&+\frac{2,00}{1,10^4}
+\frac{2,20+1,20}{1,10^5}
\approx10,515\ \text{tỷ VND}
\end{aligned}
\]

**Kết quả cơ sở:** A có TCO và PV(TCO) thấp hơn B trong bộ giả định trên. Đây mới là **kết quả chi phí**; quyết định chọn giải pháp còn phụ thuộc yêu cầu chức năng, dữ liệu, an toàn, điều kiện hợp đồng và mức rủi ro.

### 9.3. Kịch bản exit xấu làm thay đổi thứ hạng

Giả sử ở A, khoản xuất dữ liệu phải trả cao hơn do thiếu công cụ tự trích xuất, dữ liệu giao dịch khó giải mã, phải thuê chuyên gia tái dựng quan hệ, vận hành song song lâu hơn. Chi phí exit của A **tăng từ 1,20 lên 4,50 tỷ VND tại cuối năm 5**; các dòng khác giữ nguyên để đo tác động của **một biến**.

| Chỉ tiêu | A — Cơ sở | A — Exit khó | B — Cơ sở |
|---|---:|---:|---:|
| Exit ở cuối năm 5 | 1,20 | 4,50 | 0,50 |
| TCO chưa chiết khấu | 13,30 | **16,60** | 15,00 |
| PV(TCO) tại 10% | 10,515 | **12,565** | 12,441 |

Trong kịch bản A exit khó, A **không còn là phương án có PV(TCO) thấp nhất**; B thấp hơn khoảng **0,124 tỷ VND theo giá trị hiện tại**. Mức 4,50 tỷ chỉ là **giả định kiểm tra độ nhạy**, không được tự gán làm xác suất hoặc chi phí chắc chắn.

Với các dòng vận hành giữ nguyên, chi phí exit của A tại cuối năm 5 vượt khoảng **4,30 tỷ VND** sẽ khiến PV(TCO) của A cao hơn B. Con số ngưỡng giúp đặt câu hỏi mua hàng: nhà cung cấp có thể **ràng buộc phí exit, định dạng và mức hỗ trợ** để thu hẹp bất định không?

**Cách diễn giải đúng:** TCO thấp ở kịch bản cơ sở làm A hấp dẫn về chi phí. Nhưng nếu phương án A không chứng minh được quyền và năng lực xuất dữ liệu, doanh nghiệp cần lượng hóa kịch bản xấu, kiểm thử và đàm phán. Không thể mặc nhiên áp chi phí exit xấu cho A chỉ vì A là SaaS; B cũng có thể tốn chi phí rất lớn nếu schema, mã nguồn tùy biến hoặc quyền truy cập không được bàn giao.

## 10. Tích hợp tiêu chí chi phí và portability vào lựa chọn giải pháp

Chọn ERP là quyết định **nhiều tiêu chí**, nhưng những yêu cầu bảo vệ dữ liệu quan trọng có thể là điều kiện bắt buộc, thay vì cho phép một điểm giá tốt bù cho việc không lấy được dữ liệu.

### 10.1. Hai tầng đánh giá

**Tầng 1 — Điều kiện bắt buộc (pass/fail):**

- Đáp ứng quy trình nghiệp vụ và yêu cầu pháp lý/tuân thủ tối thiểu.
- Có phương án khả thi cho dữ liệu, tích hợp, phân quyền và kiểm toán theo phạm vi.
- Cung cấp quyền truy cập, xuất và bàn giao các dữ liệu trọng yếu vào cuối hợp đồng theo điều kiện rõ ràng.
- Chấp nhận thử export và đối soát; không giữ dữ liệu làm công cụ gây sức ép ngoài nghĩa vụ hợp đồng.
- Có giải pháp bảo mật, hỗ trợ và khôi phục được chấp nhận theo mức rủi ro doanh nghiệp.

**Tầng 2 — Xếp hạng các phương án đã đạt điều kiện:** so mức fit-gap, khả năng triển khai, TCO theo hiện giá và kịch bản, tính linh hoạt tích hợp, độ trưởng thành của nhà cung cấp, vận hành và khả năng exit. Có thể dùng trọng số nếu được phê duyệt trước; phải có lý do và bằng chứng cho từng điểm.

### 10.2. Mẫu ma trận đánh giá

| Nhóm tiêu chí | Minh họa cách đánh giá | Bằng chứng |
|---|---|---|
| Fit nghiệp vụ | Luồng P2P/O2C/R2R hoạt động với dữ liệu và ngoại lệ thật | Kịch bản demo, fit-gap, biên bản key user |
| Kiến trúc và tích hợp | API, giám sát lỗi, danh tính, phân quyền, mở rộng | Tài liệu kiến trúc, PoC tích hợp |
| TCO/giá trị | PV(TCO), điều kiện gia hạn, kịch bản tăng trưởng và exit | Mô hình chi phí, hợp đồng, bảng độ nhạy |
| Dữ liệu và khả năng rời giải pháp | Độ bao phủ export, lược đồ, độc lập, phí, SLA và thử tái nhập | Export inventory, PoC, phụ lục exit |
| Vận hành, bảo mật và hỗ trợ | SLA, RTO/RPO, phương án sự cố, tuân thủ, năng lực hỗ trợ | Kiểm tra bảo mật, SLA, tham chiếu khách hàng |
| Năng lực triển khai | Kinh nghiệm ngành, đội chuyên gia, quản lý thay đổi và tri thức bàn giao | Hồ sơ dự án, tài liệu phương pháp, nhân sự |

**Tránh đếm trùng:** khi chi phí exit đã được lượng hóa trong PV(TCO), không nên cộng lại một lần nữa dưới dạng “điểm phạt chi phí” ở tiêu chí portability. Phần điểm portability bổ sung nên phản ánh **rủi ro phi tiền tệ chưa định giá**, như thiếu quyền xuất, không có schema, không đạt đối soát hoặc không thể xuất đúng hạn.

## 11. Điều khoản hợp đồng và kế hoạch rời giải pháp

Không nên để việc bàn giao dữ liệu trở thành một cuộc thương lượng chỉ bắt đầu khi hợp đồng sắp hết hạn. Bảo đảm quyền và khả năng export cần được đưa vào **RFP, phụ lục hợp đồng, thiết kế dữ liệu và các lần kiểm thử định kỳ**.

### 11.1. Nội dung cần làm rõ trong hợp đồng/phụ lục exit

| Chủ đề | Nội dung đàm phán cần cụ thể hóa |
|---|---|
| **Quyền kiểm soát dữ liệu** | Phạm vi dữ liệu của khách hàng được quyền lấy, sử dụng, lưu trữ và chuyển cho bên tiếp nhận được ủy quyền |
| **Phạm vi export** | Danh mục đối tượng, thời gian lịch sử, chứng từ mở, dữ liệu chủ, file, audit, metadata và dữ liệu tùy biến |
| **Định dạng và tài liệu** | Định dạng máy đọc được, schema, data dictionary, mô tả khóa, trạng thái và các quy tắc chuyển đổi |
| **Cách xuất** | Tự phục vụ, API, export hàng loạt, snapshot, delta, giới hạn hiệu năng và thời điểm cho phép |
| **Phí** | Phí chuẩn đã gồm, phí chuyên gia, lưu trữ/egress, giới hạn điều chỉnh và cơ chế phê duyệt phát sinh |
| **Thời hạn và hỗ trợ** | Thời gian báo trước, thời gian xuất, lịch hỗ trợ, quyền truy cập sau chấm dứt, xử lý sự cố xuất dữ liệu |
| **Kiểm chứng và nghiệm thu** | Quyền chạy thử, bộ dữ liệu và các bài đối soát, nghĩa vụ khắc phục thiếu sót, bằng chứng bàn giao |
| **Bảo mật và lưu giữ** | Mã hóa, người nhận, nhật ký chuyển giao, thời gian giữ bản sao, xác nhận xóa theo nghĩa vụ áp dụng |
| **Hoạt động liên tục** | Hỗ trợ chạy song song, cutover, truy cập chỉ đọc, xử lý rollback trong giới hạn đã thống nhất |
| **Tình huống đặc biệt** | Chấm dứt sớm, nhà cung cấp ngừng dịch vụ, mất khả năng hỗ trợ, thay đổi quyền sở hữu dịch vụ |

Các câu chữ phải được bộ phận pháp lý, bảo mật và chủ dữ liệu rà soát theo luật và hợp đồng áp dụng. Ví dụ, không thể hứa xóa ngay mọi bản sao nếu doanh nghiệp vẫn có nghĩa vụ lưu giữ hồ sơ; cần quy định **phân loại dữ liệu, thời hạn và cơ chế bảo vệ**.

### 11.2. Kế hoạch exit tối thiểu

Một exit plan khả thi nên có các bước:

1. **Xác định mục tiêu:** thay nhà cung cấp, chuyển từ SaaS sang mô hình khác, hợp nhất hệ thống hay chỉ đóng hệ thống cũ.
2. **Chốt dữ liệu cần chuyển và dữ liệu lưu trữ:** phân loại chủ, giao dịch mở, lịch sử, chứng từ và nhật ký.
3. **Chỉ định chủ sở hữu:** business owner, data owner, IT, an toàn thông tin, Finance, đội tiếp nhận và nhà cung cấp cũ/mới.
4. **Xác định phương án chuyển:** export toàn bộ, export delta, mapping, làm sạch, đối soát, tải vào hệ thống đích.
5. **Lập lịch cutover:** thời điểm khóa giao dịch, xuất cuối, đối soát, mở hệ thống mới, vận hành song song và điều kiện quay lui.
6. **Thử trước:** diễn tập xuất/nhập dữ liệu, kiểm tra giao diện, phân quyền, báo cáo, đối chiếu số dư và thời gian cần thiết.
7. **Nghiệm thu bàn giao:** có manifest, checksum, log, ký xác nhận các đối tượng bắt buộc và hồ sơ xử lý sai lệch.
8. **Đóng hệ thống cũ:** chuyển sang tra cứu chỉ đọc khi cần, thu hồi quyền, lưu hồ sơ và thực hiện xóa dữ liệu theo chính sách.

**Chọn thời điểm kiểm thử:** thử cơ chế xuất ngay trong quá trình PoC và một lần nữa trước go-live; sau đó định kỳ kiểm tra khi thay đổi lớn schema, tính năng hoặc hợp đồng. Kế hoạch thực tế phải điều chỉnh theo mức độ rủi ro và khả năng chịu gián đoạn của doanh nghiệp.

## 12. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ so phí license năm đầu | Bỏ sót nhân lực triển khai, thuê bao, tăng giá, tích hợp, vận hành | Tính TCO cùng phạm vi, kỳ và điều kiện |
| Mặc định SaaS luôn rẻ hơn hoặc on-prem luôn dễ xuất dữ liệu | Đánh giá theo nhãn mô hình thay vì bằng chứng | Yêu cầu giá hợp đồng, PoC export và đánh giá thực tế |
| Có backup nên coi như chuyển đổi được | Không tái nhập được dữ liệu ngoài hệ thống cũ | Thử export có schema và tái nhập tập con độc lập |
| Xuất được danh sách master data nên coi đã đủ | Mất giao dịch, lịch sử duyệt, đính kèm và quan hệ hạch toán | Lập export inventory theo quy trình và nghĩa vụ lưu giữ |
| API có mặt trong tài liệu nên coi xuất được quy mô lớn | Bị hạn chế phân trang, quota, thời gian hoặc quyền | Thử khối lượng, snapshot và xuất delta |
| “Dữ liệu thuộc về khách hàng” nhưng hợp đồng không ghi phương thức bàn giao | Tranh chấp phí và thời hạn khi chấm dứt | Phụ lục exit với định dạng, phạm vi, SLA, phí và bằng chứng |
| Giả định chi phí exit bằng 0 vì chưa có kế hoạch thay | Đánh giá thấp rủi ro lock-in | Tách TCO duy trì và kịch bản exit, ước tính có kiểm soát |
| Cộng chi phí rủi ro vào TCO rồi trừ điểm thêm lần nữa | Làm méo kết quả lựa chọn | Tách chi phí đã định giá và rủi ro chưa định giá |
| Đợi đến hết hợp đồng mới yêu cầu xuất | Không đủ thời gian đối soát, cutover hoặc tra cứu hồ sơ | Đàm phán và diễn tập exit từ giai đoạn lựa chọn |

## 13. Bài tập thực hành

### Đề bài

Công ty Minh Hải ở mục 9 nhận thêm thông tin từ nhà cung cấp A:

- Gói phí export chuẩn cuối năm 5 bao gồm **dữ liệu chủ và giao dịch hiện hành**, nhưng chưa chứng minh được xuất **lịch sử phê duyệt và tệp đính kèm**.
- Nhà cung cấp đề nghị tính phí bổ sung theo khối lượng dữ liệu khi thực hiện export.
- Nhà cung cấp B có tài liệu schema và khả năng tự xuất nhưng chưa thử được dữ liệu ở quy mô thực tế.

Hãy trả lời:

1. Có nên chấm A đạt tiêu chí portability chỉ vì export được master data và giao dịch hiện hành không? Cần yêu cầu thêm bằng chứng gì?
2. Những dòng chi phí nào có thể biến động khi phải xuất lịch sử duyệt, file đính kèm và đối soát dữ liệu từ A?
3. Nếu exit của A tăng lên 4,50 tỷ ở năm 5, phương án nào thấp hơn về PV(TCO)? Chênh lệch xấp xỉ bao nhiêu?
4. Nhà cung cấp B đã đủ điều kiện thông qua chỉ vì có schema và quyền tự xuất chưa? Hãy nêu một PoC cần thực hiện.

### Gợi ý tự đối chiếu

1. **Chưa đủ.** Cần export inventory, data dictionary, lịch sử luồng duyệt, quan hệ giao dịch, file đính kèm, điều khoản hỗ trợ/phí, thử export và tái nhập độc lập.
2. Phí trích xuất, lưu lượng và dung lượng, công cụ đọc file, mapping cấu trúc, đối soát, khôi phục liên kết, lưu trữ, nhân lực nội bộ và vận hành song song.
3. **B** thấp hơn về PV(TCO): B khoảng **12,441 tỷ**, A khoảng **12,565 tỷ**; chênh lệch khoảng **0,124 tỷ VND** theo các giả định của ví dụ.
4. **Chưa đủ.** B cần chạy thử tập dữ liệu có chứng từ, tệp, nhiều trạng thái, so số bản ghi và số tiền, kiểm tra quan hệ và thời gian xuất tại quy mô hợp lý.

## 14. Checklist để đưa vào quyết định lựa chọn ERP

- [ ] Hai hoặc nhiều phương án được so trên **cùng phạm vi nghiệp vụ, mức dịch vụ và kỳ đánh giá**.
- [ ] TCO bao gồm chi phí triển khai, dữ liệu, tích hợp, nội lực, vận hành, nâng cấp, gia hạn và kịch bản exit rõ ràng.
- [ ] Các giả định tăng giá, số lượng người dùng, giao dịch, thời điểm go-live và tỷ lệ chiết khấu được ghi nguồn và người xác nhận.
- [ ] Chi phí exit có các cấu phần, thời điểm, giới hạn và kịch bản độ nhạy; không đếm trùng.
- [ ] Có export inventory cho dữ liệu chủ, giao dịch, chứng từ mở, lịch sử, đính kèm, vai trò và audit liên quan.
- [ ] Có bằng chứng export **đầy đủ, giữ đúng quan hệ, có thể diễn giải và có thể tái nhập thử**.
- [ ] Định dạng, schema, API/giới hạn xuất, thời hạn, phí, quyền truy cập và hỗ trợ được ghi trong RFP/hợp đồng.
- [ ] PoC có báo cáo đối soát, lỗi, thời gian chạy và quyết định xử lý các điểm chưa đạt.
- [ ] Điều kiện bắt buộc về dữ liệu/bảo mật được đánh giá trước khi xếp hạng theo chi phí.
- [ ] Đã phân công người duy trì exit plan và thử lại khi có thay đổi dữ liệu, kiến trúc hoặc hợp đồng.

**Điểm cốt lõi:** Khi lựa chọn ERP, doanh nghiệp cần đánh giá đồng thời **chi phí sử dụng trong cả vòng đời** và **khả năng lấy dữ liệu ra với đầy đủ ngữ nghĩa, an toàn và có thể kiểm chứng**. Một quyết định có trách nhiệm chỉ đưa ra sau khi TCO, hợp đồng, PoC dữ liệu và rủi ro chuyển đổi được đặt trên cùng một cơ sở so sánh.
