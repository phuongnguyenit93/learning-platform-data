# Lịch đào tạo phù hợp ca làm việc, địa điểm và wave

## 1. Mục tiêu lập lịch đào tạo ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khi hệ thống mới thay đổi cách tạo chứng từ, phê duyệt, xử lý giao dịch, tra cứu báo cáo hoặc phối hợp giữa các phòng ban, người dùng cần được đào tạo đủ sớm để thực hiện công việc trên quy trình và cấu hình đã được nghiệm thu.

Lập lịch đào tạo ERP là việc sắp xếp người học, nội dung, giảng viên, địa điểm, thiết bị, môi trường thực hành và thời điểm học thành một kế hoạch có thể thực hiện được. Lịch phải đáp ứng đồng thời:

- Người học được đào tạo theo vai trò và công việc thực tế.
- Các ca làm việc đều có cơ hội tham gia mà không làm gián đoạn hoạt động thiết yếu.
- Địa điểm, pháp nhân và đơn vị được bao phủ theo từng đợt triển khai (deployment wave).
- Nội dung được dạy trên phiên bản quy trình, cấu hình và dữ liệu phù hợp với wave.
- Có đủ chỗ, giảng viên, thiết bị và môi trường thực hành.
- Người vắng mặt có lịch bù; người chưa đạt năng lực có kế hoạch bổ sung.
- Kết quả đào tạo được theo dõi để xác nhận mức độ sẵn sàng trước cutover/go-live.

Một lịch chỉ ghi ngày và tên khóa học chưa phải kế hoạch đào tạo hoàn chỉnh. Cần biết ai phải học, học nội dung nào, tại đâu, theo ca nào, với phiên bản tài liệu nào, ai xác nhận hoàn thành và điều kiện nào phải đạt trước khi được cấp quyền làm việc trên production.

**Nguyên tắc:** Lịch đào tạo được thiết kế từ vai trò và phạm vi wave, sau đó mới bố trí thời gian, lớp và nguồn lực. Không xếp một lớp chung cho tất cả nhân viên nếu nhiệm vụ, ca làm, địa điểm hoặc quyền trên ERP khác nhau.

## 2. Phân biệt lịch đào tạo, kế hoạch năng lực và lịch triển khai

Ba kế hoạch phải liên kết nhưng có mục đích khác nhau:

| Kế hoạch | Nội dung | Câu hỏi chính |
|---|---|---|
| Training calendar | Ngày, giờ, lớp, người học, giảng viên, địa điểm và hình thức học. | Ai học lúc nào và ở đâu? |
| Training/capability plan | Vai trò, năng lực cần có, nội dung, phương pháp, đánh giá và tiêu chí đạt. | Người dùng phải biết và làm được gì? |
| Deployment/cutover plan | Wave, migration, freeze, go-live, hypercare và phụ thuộc vận hành. | Đơn vị nào chuyển hệ thống vào thời điểm nào? |

Training calendar phải được xây từ capability plan và căn theo deployment plan. Ví dụ, nhân viên kho cần thực hành nhận hàng và xuất kho trước khi plant của họ go-live; kế toán phải thu cần biết cách xử lý hóa đơn và đối chiếu trước khi company code chuyển sang hệ thống mới.

### 2.1. Các mốc cần phân biệt

- **Awareness:** người dùng biết lý do, phạm vi và thời điểm thay đổi.
- **Role-based training:** người dùng học quy trình và thao tác theo vai trò.
- **Practice/assessment:** người học thực hành và được đánh giá.
- **Readiness confirmation:** quản lý xác nhận người dùng đủ năng lực cho nhiệm vụ được giao.
- **Cutover support:** hỗ trợ khi chuyển từ quy trình cũ sang ERP.
- **Hypercare/refresher:** củng cố kiến thức và xử lý khoảng trống sau go-live.

Không coi việc tham dự buổi giới thiệu là hoàn thành đào tạo vai trò. Awareness có thể dành cho đông người; thực hành giao dịch, phân quyền và đánh giá năng lực cần nhóm học phù hợp hơn.

## 3. Xác định nhóm người học và nhu cầu đào tạo

### 3.1. Lập learner inventory

Trước khi xếp lịch, lập danh sách người học hoặc nhóm người học từ nguồn nhân sự và tổ chức được xác nhận. Các thuộc tính cần thiết có thể gồm:

- Mã nhân viên hoặc định danh học tập.
- Vai trò nghiệp vụ và công việc thực tế.
- Phòng ban, pháp nhân, đơn vị, plant, kho hoặc địa điểm.
- Ca làm việc, ngày làm việc và thời gian bàn giao ca.
- Wave triển khai và ngày go-live của đơn vị.
- Khóa học bắt buộc và mức độ ưu tiên.
- Ngôn ngữ, nhu cầu hỗ trợ tiếp cận hoặc phương thức học phù hợp.
- Quản lý trực tiếp và người có thể xác nhận hoàn thành.
- Trạng thái đăng ký, tham dự, đánh giá và học bù.

Chỉ thu thập dữ liệu cần để lập lịch và theo dõi đào tạo. Thông tin cá nhân, lịch làm việc và kết quả đánh giá phải được phân quyền phù hợp; không phát tán danh sách nhân sự chi tiết rộng hơn nhu cầu tổ chức lớp.

### 3.2. Phân nhóm theo vai trò

Một người có thể có nhiều nhiệm vụ, nhưng chương trình nên phân nhóm theo công việc và giao dịch cần thực hiện:

| Nhóm người học | Nội dung đào tạo thường cần |
|---|---|
| Requester/Business user | Tạo yêu cầu, tra cứu trạng thái, bổ sung thông tin và xử lý thông báo. |
| Approver/Manager | Kiểm tra nội dung, hạn mức, workflow, từ chối và ủy quyền. |
| Buyer/Procurement | PR, sourcing, PO, thay đổi đơn mua và theo dõi nhà cung cấp. |
| Warehouse/Receiving | Nhận, xuất, chuyển kho, batch/serial, UOM và kiểm kê. |
| Production/Quality | Lệnh sản xuất, tiêu hao, xác nhận công đoạn và quyết định chất lượng. |
| AP/AR/Finance | Hóa đơn, công nợ, thanh toán, thu tiền, đối chiếu và ghi sổ. |
| Treasury | Lô thanh toán, trạng thái ngân hàng, sao kê và reconciliation. |
| HR/Payroll | Hồ sơ nhân sự, thời gian, bảng lương và kiểm soát dữ liệu nhạy cảm. |
| Master Data Steward | Tạo/sửa dữ liệu chủ, validation, phê duyệt và lịch sử thay đổi. |
| IT/Integration Support | Interface, job, log, retry, lỗi và hỗ trợ vận hành. |
| Report/Power User | Báo cáo, phân tích, dashboard và quyền xem dữ liệu. |
| System/Security Administrator | Role, access, cấu hình và quy trình đặc quyền theo phạm vi được phép. |

Không gộp người lập và người duyệt thành một nhóm nếu nội dung, trách nhiệm hoặc kiểm soát khác nhau. Nhóm có quyền nhạy cảm như duyệt thanh toán, thay đổi dữ liệu ngân hàng hoặc quản trị đặc quyền cần chương trình và xác nhận năng lực riêng.

### 3.3. Phân nhóm theo địa điểm và ca làm

Vai trò giống nhau ở các địa điểm có thể cần lịch khác nhau do:

- Ca ngày, ca đêm, ca xoay hoặc lịch trực.
- Thời điểm bàn giao ca và thời gian nghỉ.
- Khoảng thời gian nhà máy/kho phải duy trì đủ nhân sự.
- Khoảng cách giữa địa điểm và khả năng di chuyển.
- Khả năng truy cập mạng, máy tính và phòng đào tạo.
- Ngôn ngữ sử dụng và mức độ quen thuộc với công nghệ.
- Quy định lao động, nghỉ giữa ca và giới hạn làm thêm.

Một nhân viên kho ca đêm không thể mặc định tham gia lớp lúc 09:00 như nhân viên văn phòng. Có thể tổ chức lớp lặp lại trước hoặc sau ca, lớp tại chỗ theo nhóm nhỏ, hoặc phiên trực tuyến có giảng viên hỗ trợ; cần bảo đảm người học không bị yêu cầu tham gia ngoài giờ mà không có sắp xếp phù hợp.

### 3.4. Phân tích khoảng trống năng lực

Với mỗi vai trò, xác định:

- Công việc hiện tại và công việc sau ERP.
- Giao dịch, báo cáo và quyết định cần thực hiện.
- Thay đổi so với quy trình cũ.
- Kiến thức tiên quyết.
- Mức rủi ro nếu thao tác sai.
- Hình thức thực hành và tiêu chí đạt.

Có thể phân loại năng lực thành awareness, knowledge, guided practice và independent execution. Người chỉ cần tra cứu thông tin không cần cùng thời lượng đào tạo với người thực hiện posting, điều chỉnh tồn kho hoặc phê duyệt giao dịch.

## 4. Lập ma trận vai trò – khóa học – wave

### 4.1. Training curriculum matrix

Ma trận liên kết vai trò với khóa học bắt buộc:

| Vai trò | Khóa học | Hình thức | Đánh giá |
|---|---|---|---|
| Requester | Tạo PR và theo dõi yêu cầu | Demo + thực hành | Tạo PR đúng dữ liệu và gửi đúng workflow. |
| Approver | Duyệt PR/PO theo thẩm quyền | Scenario + thực hành | Phê duyệt/từ chối đúng hạn mức và lý do. |
| Warehouse | Nhận hàng, xuất kho, UOM và batch | Thực hành tại lab | Ghi nhận đúng PO, số lượng, vị trí và trạng thái. |
| AP | Kiểm tra hóa đơn và xử lý block | Case-based practice | Đối chiếu PO–receipt–invoice và xử lý ngoại lệ. |
| Treasury | Thanh toán và sao kê | Mô phỏng | Phân loại trạng thái, chống gửi trùng và đối soát. |
| Power User | Báo cáo và hỗ trợ người dùng | Workshop | Hướng dẫn đúng phạm vi và escalation. |
| Administrator | Vận hành và phân quyền | Lab chuyên sâu | Thực hiện thao tác theo role và kiểm soát được phê duyệt. |

Mỗi khóa học cần có Course ID, mục tiêu học tập, thời lượng, điều kiện tiên quyết, phiên bản nội dung, giảng viên, hình thức và tiêu chí hoàn thành.

### 4.2. Mapping với deployment wave

Training matrix cần có ít nhất:

- Wave và đơn vị áp dụng.
- Vai trò/người học thuộc wave.
- Khóa học bắt buộc.
- Ngày go-live dự kiến.
- Cửa sổ đào tạo trước go-live.
- Ngày hoàn tất muộn nhất.
- Mốc refresh nếu cấu hình thay đổi.
- Kế hoạch bù và xử lý người chưa đạt.

Không dùng một ngày go-live chung cho toàn module nếu các pháp nhân hoặc plant chuyển theo nhiều wave. Mỗi wave cần có danh sách người học và tiêu chí sẵn sàng riêng.

### 4.3. Xác định mức bắt buộc

Có thể phân loại:

- **Mandatory:** phải hoàn thành trước khi thực hiện nhiệm vụ trên ERP.
- **Role-dependent:** bắt buộc nếu người dùng có vai trò hoặc quyền tương ứng.
- **Awareness:** cần biết thay đổi nhưng không cần thực hành giao dịch.
- **Optional/advanced:** dành cho power user hoặc người cần kỹ năng chuyên sâu.

Quy tắc phải rõ ràng để không cấp quyền production cho người chưa hoàn thành đào tạo bắt buộc đối với vai trò rủi ro cao. Nếu có ngoại lệ, phải có người phê duyệt, phạm vi, thời hạn và kiểm soát bù.

## 5. Thu thập ràng buộc lịch làm việc

### 5.1. Dữ liệu ca làm

Với từng địa điểm, thu thập:

- Tên ca và giờ bắt đầu/kết thúc.
- Ngày làm việc trong tuần và chu kỳ xoay ca.
- Thời điểm bàn giao giữa ca.
- Giờ nghỉ và thời gian di chuyển nội bộ.
- Số người tối thiểu phải duy trì ở vị trí vận hành.
- Các ngày bảo trì, kiểm kê hoặc sản xuất cao điểm.
- Quy định làm thêm và thời gian nghỉ sau ca.

Lịch ca phải được xác nhận bởi quản lý vận hành/HR tại địa điểm. Không suy luận từ lịch văn phòng hoặc tự giả định tất cả nhà máy có cùng mô hình ca.

### 5.2. Tránh xung đột với hoạt động kinh doanh

Không xếp lớp vào thời điểm:

- Nhận/xuất hàng cao điểm.
- Chuyển ca hoặc bàn giao tiền/quỹ/chứng từ.
- Chốt đơn, chạy MRP hoặc lịch sản xuất quan trọng.
- Kiểm kê, bảo trì thiết bị hoặc đóng kỳ.
- Trả lương, thanh toán, giao hàng hoặc thực hiện nghĩa vụ có hạn.
- Cutover, migration rehearsal hoặc go-live.

Có thể dùng các phiên ngắn lặp lại, chia nhóm luân phiên hoặc bố trí lớp ngay tại site để giảm thời gian rời vị trí. Tuy nhiên, lịch học vẫn phải bảo đảm người học đủ tỉnh táo và có thời gian thực hành; không nên xếp lớp dài ngay sau ca đêm hoặc trong thời gian nghỉ bắt buộc.

### 5.3. Lịch nghỉ và khác biệt địa phương

Kiểm tra ngày nghỉ lễ, lịch nghỉ riêng của từng địa phương, lịch kiểm kê, mùa cao điểm và lịch của đối tác. Với wave đa quốc gia hoặc nhiều múi giờ, ghi rõ timezone trong mọi lời mời; không dùng giờ địa phương của trụ sở làm giờ mặc định cho tất cả site.

### 5.4. Khả năng tham gia

Đánh giá:

- Người học có thể rời vị trí trong bao lâu?
- Có thể học tại phòng đào tạo hay cần tại chỗ?
- Có máy tính dùng riêng hay phải chia sẻ?
- Có đủ tài khoản lab và quyền thực hành không?
- Có mạng ổn định và thiết bị ngoại vi cần thiết không?
- Có cần phụ đề, tài liệu in, phiên dịch hoặc hỗ trợ tiếp cận không?

Nếu không thể đưa toàn bộ nhóm đến một địa điểm, có thể chia thành các lớp nhỏ tại site hoặc tổ chức hybrid. Phải kiểm tra chất lượng âm thanh, khả năng quan sát demo và hỗ trợ người học từ xa trước khi áp dụng.

## 6. Lập lịch theo deployment wave

### 6.1. Nguyên tắc xếp lịch wave

Mỗi wave nên có kế hoạch đào tạo riêng theo:

- Ngày cutover/go-live đã được phê duyệt.
- Quy trình và module được bật trong wave.
- Đơn vị, pháp nhân, site và người dùng bị ảnh hưởng.
- Mức độ thay đổi và rủi ro của vai trò.
- Mức ổn định của cấu hình và dữ liệu đào tạo.
- Khả năng bố trí giảng viên và môi trường.

Đào tạo cần diễn ra sau khi nội dung đủ ổn định để dạy và đủ gần go-live để người học còn nhớ. Nếu đào tạo quá sớm, cấu hình hoặc quy trình có thể đổi; nếu quá muộn, người dùng không có thời gian thực hành và học bù.

### 6.2. Các mốc đào tạo quanh go-live

Một cấu trúc tham chiếu:

| Giai đoạn | Hoạt động | Mục tiêu |
|---|---|---|
| Trước wave | Awareness, giới thiệu thay đổi, thông báo lịch | Người dùng hiểu phạm vi và trách nhiệm. |
| Trước go-live | Role-based training và thực hành | Người dùng thao tác được theo vai trò. |
| Trước cutover | Assessment, lớp bù, readiness review | Xác nhận độ bao phủ và năng lực. |
| Cutover | Quick reference và hỗ trợ tại chỗ | Giải đáp trong thời điểm chuyển đổi. |
| Hypercare | Coaching, refresher và cập nhật hướng dẫn | Khắc phục lỗi thao tác và củng cố thói quen. |
| Sau wave | Đánh giá, lesson learned và cập nhật tài liệu | Cải thiện nội dung cho wave tiếp theo. |

Khoảng cách thời gian cụ thể cần dựa trên độ phức tạp, khả năng ghi nhớ, số ca và lịch go-live. Đào tạo role-based nên hoàn tất trước khi người dùng phải thực hiện công việc thật; lớp nhắc lại hoặc hướng dẫn nhanh có thể đặt sát cutover hơn.

### 6.3. Đào tạo nhóm hỗ trợ trước nhóm người dùng

Nhóm cần đào tạo sớm thường gồm:

- Super user/key user.
- Trainer nội bộ và người hướng dẫn tại site.
- Service desk và đội hypercare.
- Process owner, module owner và người quản trị.
- Người duyệt hoặc người xử lý ngoại lệ.

Nhóm này cần thời gian thực hành, hiểu luồng end-to-end và chuẩn bị trả lời câu hỏi trước khi triển khai đại trà. Train-the-trainer phải có tài liệu và phiên bản thống nhất.

### 6.4. Đồng bộ lịch đào tạo giữa các wave

Với chương trình nhiều wave:

- Dùng curriculum chung cho phần quy trình chuẩn.
- Tạo nội dung bổ sung cho khác biệt pháp nhân/site.
- Quản lý phiên bản tài liệu theo release.
- Chỉ mở lớp khi môi trường và dữ liệu lab sẵn sàng.
- Giữ khoảng đệm cho thay đổi cấu hình hoặc lỗi nghiêm trọng.
- Ghi nhận lesson learned từ wave trước và cập nhật trước wave sau.

Không tự động tái sử dụng bản ghi đào tạo cũ nếu màn hình, role, workflow hoặc quy trình đã thay đổi đáng kể.

## 7. Tính sức chứa lớp và nguồn lực

### 7.1. Ước tính số lớp

Với số người cần học \(N\), sức chứa tối đa một lớp \(C\), số lớp tối thiểu:

\[
\text{Số lớp}=\left\lceil\frac{N}{C}\right\rceil
\]

Ví dụ, 137 nhân viên kho cần thực hành trong lớp tối đa 16 người:

\[
\left\lceil\frac{137}{16}\right\rceil=9\text{ lớp}
\]

Đây mới là số lớp theo sức chứa. Kế hoạch thực tế còn phải xét ca làm, địa điểm, ngôn ngữ, giảng viên, phòng học và số máy thực hành. Nếu chia thành các nhóm ca/site khác nhau, tổng số lớp có thể cao hơn.

### 7.2. Tính số chỗ cần bố trí theo ca

Không nên rút người khỏi vận hành cùng lúc vượt mức cho phép. Với mỗi ca/site, xác định số người có thể rời vị trí trong một khoảng thời gian. Nếu một kho có 30 nhân viên trong ca nhưng chỉ được phép rút 6 người cùng lúc, cần ít nhất 5 lượt cho cùng nhóm đó, trước khi xét sức chứa phòng.

Có thể tính số lượt theo coverage:

\[
\text{Số lượt tối thiểu}=\left\lceil\frac{\text{Số người cần học}}{\text{Số người có thể rời vị trí mỗi lượt}}\right\rceil
\]

Sau đó so sánh với sức chứa phòng và giảng viên; lấy ràng buộc chặt nhất để xác định số phiên.

### 7.3. Tỷ lệ giảng viên/người học

Tỷ lệ phù hợp phụ thuộc loại khóa:

- Awareness hoặc webinar: có thể dùng lớp đông nếu có điều phối chat và hỏi đáp.
- Giới thiệu quy trình: lớp vừa phải để thảo luận.
- Thực hành ERP: nhóm nhỏ để giảng viên quan sát từng người.
- Đào tạo thao tác rủi ro cao: cần người hướng dẫn hoặc người giám sát bổ sung.

Không áp dụng một tỷ lệ duy nhất cho tất cả khóa học. Cần thử lớp pilot để đánh giá thời gian hỗ trợ mỗi người, mức độ khó và số lỗi thao tác.

### 7.4. Tính tải giảng viên

Khi một giảng viên dạy nhiều site hoặc nhiều wave, lịch cần tính:

- Thời lượng đứng lớp.
- Chuẩn bị và cập nhật nội dung.
- Thời gian di chuyển.
- Nghỉ giữa các lớp.
- Chấm bài và hỗ trợ sau lớp.
- Thời gian dự phòng khi lớp kéo dài hoặc có sự cố.

Không xếp hai lớp liên tiếp ở hai địa điểm xa nhau nếu không có thời gian di chuyển thực tế. Với đào tạo trực tuyến nhiều múi giờ, cần luân phiên khung giờ để không luôn đặt gánh nặng ngoài giờ lên cùng một nhóm giảng viên hoặc người học.

### 7.5. Nguồn lực dự phòng

Lịch nên có phương án khi:

- Giảng viên nghỉ đột xuất.
- Phòng học hoặc mạng không sử dụng được.
- Môi trường training ngừng hoạt động.
- Lớp vượt số người đăng ký.
- Ca sản xuất phát sinh làm người học không thể rời vị trí.
- Wave hoặc ngày go-live thay đổi.

Có thể chuẩn bị trainer backup, phòng thay thế, phiên online dự phòng và một số slot học bù. Không đặt toàn bộ khóa bắt buộc vào một buổi duy nhất.

## 8. Chọn hình thức và thời lượng đào tạo

### 8.1. Chọn hình thức theo mục tiêu

| Hình thức | Phù hợp khi | Lưu ý |
|---|---|---|
| Classroom/in-person | Cần tương tác, thực hành nhóm hoặc hỗ trợ tại site. | Cần phòng, máy, lịch ca và giảng viên. |
| Instructor-led virtual | Người học ở nhiều địa điểm, cần hỏi đáp trực tiếp. | Cần kết nối, breakout room và hỗ trợ kỹ thuật. |
| Self-paced e-learning | Nội dung awareness, kiến thức nền hoặc thao tác ít phức tạp. | Cần theo dõi hoàn thành và kiểm tra hiểu biết. |
| Hands-on lab | Người dùng cần thao tác trên ERP theo vai trò. | Cần tài khoản, dữ liệu và môi trường ổn định. |
| On-the-job coaching | Công việc thực tế khó mô phỏng hoặc cần kèm cặp. | Phải có người hướng dẫn và giới hạn giao dịch thật. |
| Train-the-trainer | Cần nhân rộng đào tạo đến nhiều site/ca. | Trainer nội bộ phải được đánh giá năng lực. |
| Refresher/microlearning | Củng cố một thao tác hoặc lỗi thường gặp. | Nội dung ngắn, đúng phiên bản và dễ tìm. |

Có thể kết hợp e-learning trước lớp, thực hành có giảng viên và coaching tại chỗ sau go-live.

### 8.2. Chia thời lượng thành mô-đun

Một buổi có thể gồm:

1. Mục tiêu và bối cảnh quy trình.
2. Vai trò và trách nhiệm.
3. Demo luồng nghiệp vụ.
4. Thực hành theo kịch bản.
5. Xử lý lỗi và ngoại lệ.
6. Kiểm tra kiến thức/năng lực.
7. Hỏi đáp và chỉ dẫn hỗ trợ.

Thời lượng phải dựa trên task analysis và pilot. Không kéo dài lớp chỉ để truyền đạt toàn bộ tính năng; tập trung vào những thao tác người học thực sự cần thực hiện. Với ca làm việc, có thể chia nội dung thành các phiên ngắn nhưng vẫn bảo đảm người học hoàn tất đủ chuỗi thực hành.

### 8.3. Bảo đảm thời gian thực hành

Với vai trò tạo chứng từ, xử lý kho, AP/AR hoặc quản trị, phần thực hành cần đủ để người học tự thao tác. Demo giảng viên không thay thế việc người học thực hiện trên tài khoản riêng.

Một lớp thực hành nên có:

- Kịch bản theo quy trình.
- Dữ liệu giả lập phù hợp vai trò.
- Các lỗi/ngoại lệ thường gặp.
- Hướng dẫn khi thao tác sai.
- Tiêu chí chấm và cách lưu kết quả.

Không dùng dữ liệu production hoặc credential thật trong môi trường đào tạo nếu chưa có phê duyệt và kiểm soát dữ liệu.

## 9. Bố trí địa điểm và hình thức học đa site

### 9.1. Lớp tại chỗ

Đối với kho, nhà máy hoặc cửa hàng, lớp tại chỗ có thể giảm thời gian di chuyển và giúp thực hành sát công việc. Cần kiểm tra:

- Phòng đủ chỗ và điều kiện an toàn.
- Máy tính, màn hình, bàn phím, thiết bị quét hoặc máy in cần thiết.
- Mạng và quyền truy cập training tenant.
- Bố trí người thay thế vị trí trong ca.
- Tiếng ồn, ánh sáng và khả năng quan sát.
- Lối đi và quy định an toàn tại khu vực vận hành.

Không tổ chức lớp trong khu vực sản xuất/kho nếu không bảo đảm an toàn hoặc gây cản trở luồng hàng.

### 9.2. Lớp tập trung

Lớp tập trung phù hợp với quản lý, key user hoặc nhóm có cùng quy trình. Khi yêu cầu di chuyển:

- Gom các lớp theo khu vực để giảm thời gian đi lại.
- Có kế hoạch đi lại và lưu trú theo chính sách doanh nghiệp.
- Tránh lịch học sát ca đêm hoặc ngày nghỉ sau chuyến đi dài.
- Xác nhận người thay thế tại site.
- Dự phòng thay đổi chuyến đi và lịch lớp.

Không coi việc người học được mời đến trụ sở là bằng chứng mọi ca tại site đã được đào tạo.

### 9.3. Hybrid và remote

Khi một phần lớp tham dự từ xa:

- Có moderator hỗ trợ người học online.
- Dùng tài liệu và môi trường thực hành chung phiên bản.
- Kiểm tra âm thanh, màn hình, phụ đề và quyền truy cập.
- Không để người ở xa chỉ nghe mà không có cơ hội thực hành.
- Thu thập attendance và assessment riêng cho từng người.

### 9.4. Ngôn ngữ và khả năng tiếp cận

Tại các site khác nhau, cần xác định ngôn ngữ đào tạo, thuật ngữ ERP, phụ đề, tài liệu hình ảnh và nhu cầu hỗ trợ. Nếu dùng phiên dịch, cần thống nhất từ điển thuật ngữ để tên trường, trạng thái và chứng từ không bị dịch khác nhau giữa các lớp.

## 10. Sắp xếp lịch theo ca làm việc

### 10.1. Mô hình lớp lặp lại

Với ba ca, có thể tổ chức cùng một nội dung thành các phiên khác nhau:

- Phiên cho ca ngày trước hoặc sau khung cao điểm.
- Phiên cho ca chiều trong thời gian bàn giao được cho phép.
- Phiên cho ca đêm trước khi bắt đầu ca hoặc theo lịch phù hợp đã thỏa thuận.

Không mặc định ca đêm phải học sau khi tan ca. Cần tham vấn HR và quản lý site để bảo đảm thời gian nghỉ, an toàn và điều kiện làm việc.

### 10.2. Đào tạo luân phiên

Nếu mỗi ca phải duy trì số nhân sự tối thiểu, chia nhóm luân phiên:

1. Xác định số người tối đa có thể rời vị trí.
2. Chia danh sách theo vai trò và kỹ năng.
3. Xếp các lượt không trùng giờ cao điểm.
4. Bố trí người thay thế và kiểm tra năng lực trước khi cho vận hành.
5. Theo dõi người vắng và xếp lớp bù.

Đào tạo luân phiên cần phối hợp với kế hoạch sản xuất, lịch nhận hàng, giao hàng và ca trực IT. Không để toàn bộ người có cùng quyền xử lý một nghiệp vụ vắng mặt cùng lúc.

### 10.3. Bảo vệ các vai trò tối thiểu tại chỗ

Một số vai trò cần luôn có người trực:

- Người có quyền duyệt hoặc người thay thế được ủy quyền.
- Người điều phối kho/nhà máy.
- Người phụ trách an toàn.
- Người trực hệ thống và hỗ trợ tích hợp.
- Người có quyền xử lý ngoại lệ nghiệp vụ.

Lịch phải kiểm tra coverage theo từng khoảng thời gian, không chỉ tổng số người đã đăng ký lớp. Một site có 100 nhân viên đã học nhưng thiếu approver trong ca đêm vẫn chưa sẵn sàng vận hành.

## 11. Quản lý đăng ký, xác nhận và lớp bù

### 11.1. Quy trình đăng ký

1. Lập danh sách bắt buộc theo vai trò và wave.
2. Quản lý trực tiếp xác nhận người học, ca và khả năng tham gia.
3. Người học chọn slot còn chỗ hoặc được xếp lớp.
4. Hệ thống gửi xác nhận, địa điểm, thời lượng, yêu cầu chuẩn bị và tài liệu.
5. Nhắc lịch trước buổi học theo chính sách.
6. Ghi nhận tham dự, vắng, đến muộn hoặc rời lớp sớm.
7. Gửi kết quả đánh giá và bước tiếp theo.

### 11.2. Trạng thái học tập

Nên phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Required | Người dùng thuộc diện phải học. |
| Invited | Đã gửi lời mời. |
| Registered | Đã xác nhận slot. |
| Attended | Đã tham dự theo điều kiện thời lượng/chuyên cần. |
| Completed | Hoàn thành các thành phần bắt buộc của khóa. |
| Passed | Đạt tiêu chí đánh giá năng lực. |
| Not passed | Chưa đạt, cần bổ sung. |
| Absent | Không tham dự. |
| Rescheduled | Đã chuyển sang slot khác. |
| Waived | Được miễn theo chính sách và có phê duyệt/bằng chứng. |

Attendance không tự động đồng nghĩa Completed hoặc Passed. Miễn học cần tiêu chí, người phê duyệt và bằng chứng tương đương như chứng nhận còn hiệu lực hoặc đánh giá năng lực.

### 11.3. Lớp bù

Lớp bù dành cho:

- Người vắng có lý do.
- Người được điều động vào ca/hoạt động khẩn cấp.
- Người chưa đạt bài kiểm tra.
- Người mới vào làm sau đợt đào tạo chính.
- Người đổi vai trò hoặc được cấp quyền mới.

Lớp bù phải có nội dung và phiên bản tương ứng với wave. Nếu cấu hình đã đổi, người học có thể cần học lại phần bị ảnh hưởng thay vì dùng bản ghi cũ.

### 11.4. Quản lý người vắng và chưa đạt

Danh sách vắng/chưa đạt cần có owner, lý do, hạn hoàn thành và escalation. Với vai trò bắt buộc trước go-live, không nên cấp quyền production chỉ vì người dùng đã đăng ký lớp. Nếu không thể hoàn thành trước cutover, process owner quyết định phương án thay thế: bố trí người đủ năng lực, giới hạn quyền, hoãn nhiệm vụ hoặc chấp nhận ngoại lệ theo governance.

## 12. Chuẩn bị giảng viên, tài liệu và môi trường thực hành

### 12.1. Giảng viên

Giảng viên có thể là tư vấn triển khai, SME, key user hoặc trainer nội bộ. Cần xác nhận:

- Hiểu quy trình đầu-cuối và cấu hình đúng wave.
- Có khả năng hướng dẫn theo vai trò.
- Biết xử lý câu hỏi và escalation.
- Dùng tài liệu đã được duyệt.
- Không hướng dẫn thao tác ngoài quyền hoặc bỏ qua kiểm soát.
- Có trainer backup và lịch chuẩn bị.

### 12.2. Train-the-trainer

Chương trình train-the-trainer nên bao gồm:

- Đào tạo sâu nội dung và quy trình.
- Thực hành toàn bộ scenario.
- Hướng dẫn cách giảng và kiểm tra năng lực.
- Cách ghi nhận attendance/assessment.
- Quy tắc trả lời câu hỏi và chuyển vấn đề chưa rõ.
- Phiên bản tài liệu, thông báo thay đổi và quản lý lớp.

Trainer nội bộ cần được đánh giá bằng thực hành hoặc teach-back, không chỉ tham dự khóa học.

### 12.3. Tài liệu học

Mỗi khóa nên có:

- Learning objectives.
- Agenda và thời lượng.
- Slide/demo script.
- Work instruction và quick reference.
- Scenario/practice data.
- Exercise và đáp án/tiêu chí chấm.
- FAQ và lỗi thường gặp.
- Link hỗ trợ và escalation.
- Version, ngày hiệu lực và owner.

Tài liệu phải khớp phiên bản ERP dự kiến dùng trong wave. Nếu release thay đổi trường, workflow hoặc trạng thái, cần đánh giá tác động đến slide, ảnh chụp màn hình và bài tập.

### 12.4. Môi trường training

Trước mỗi lớp:

- Xác nhận tenant/client và build.
- Tạo tài khoản theo persona/role.
- Kiểm tra quyền đúng phạm vi.
- Nạp dữ liệu lab có thể reset.
- Kiểm tra số lượng tài khoản đồng thời.
- Thử toàn bộ bài thực hành.
- Có hướng dẫn reset khi dữ liệu bị thay đổi.
- Có phương án khi môi trường ngừng hoạt động.

Không dùng tài khoản chung nếu cần đánh giá từng người hoặc kiểm soát thao tác. Không cho người học truy cập production để luyện tập.

## 13. Đánh giá năng lực và điều kiện sẵn sàng

### 13.1. Đánh giá theo mục tiêu học tập

Đánh giá nên đo khả năng thực hiện nhiệm vụ:

- Knowledge check: hiểu quy tắc, vai trò và trạng thái.
- Scenario test: chọn đúng bước xử lý trong tình huống.
- Hands-on assessment: tự thao tác trên môi trường lab.
- Error handling: phát hiện và xử lý lỗi/ngoại lệ.
- Manager sign-off: quản lý xác nhận người học đủ năng lực cho công việc.

Với nhiệm vụ rủi ro cao, bài kiểm tra nên yêu cầu thao tác đúng và không vi phạm kiểm soát. Ví dụ, người duyệt phải biết từ chối khi thiếu chứng từ; nhân viên kho phải chọn đúng UOM và vị trí; AP phải biết giữ hóa đơn khi receipt chưa đạt điều kiện.

### 13.2. Tiêu chí đạt

Tiêu chí phải được xác định trước khóa học, ví dụ:

- Hoàn thành các mô-đun bắt buộc.
- Đạt ngưỡng bài kiểm tra kiến thức đã được phê duyệt.
- Hoàn thành đúng các bước critical trong scenario.
- Không mắc lỗi nghiêm trọng về quyền, dữ liệu hoặc phê duyệt.
- Biết tìm SOP, quick reference và kênh hỗ trợ.

Không đặt ngưỡng tùy ý sau khi xem kết quả. Ngưỡng và lỗi critical cần được process owner/learning owner thống nhất trước khi đánh giá.

### 13.3. Training readiness gate

Trước go-live, rà soát:

- Tỷ lệ người thuộc diện bắt buộc đã hoàn thành.
- Tỷ lệ đạt assessment theo vai trò.
- Các ca/site/wave còn thiếu coverage.
- Approver, super user và người trực đã sẵn sàng.
- Người vắng/chưa đạt có phương án và owner.
- Tài liệu và môi trường khớp release.
- Kênh hỗ trợ và lớp bù sẵn sàng.

Tỷ lệ hoàn thành toàn doanh nghiệp có thể che giấu một site hoặc ca quan trọng chưa được đào tạo. Readiness phải xem theo từng vai trò, đơn vị, ca và wave.

### 13.4. Liên kết với cấp quyền

Với vai trò có rủi ro cao, có thể yêu cầu hoàn thành khóa học và đạt đánh giá trước khi cấp quyền production. Quy tắc phải được thể hiện trong access governance và được thực thi có kiểm soát. Không cấp quyền rộng chỉ vì người dùng sắp đến ca hoặc cần hoàn thành công việc gấp.

## 14. Truyền thông lịch và thay đổi lịch

### 14.1. Nội dung lời mời

Mỗi lời mời cần nêu:

- Tên khóa và mục tiêu.
- Nhóm/vai trò và wave áp dụng.
- Ngày, giờ, timezone và thời lượng.
- Địa điểm/phòng hoặc link trực tuyến.
- Ca làm liên quan và cách bố trí người thay thế.
- Yêu cầu thiết bị, tài khoản hoặc chuẩn bị trước.
- Tài liệu cần đọc.
- Quy tắc vắng mặt, đổi slot và lớp bù.
- Đầu mối hỗ trợ.

### 14.2. Quản lý thay đổi lịch

Khi đổi lịch do go-live, giảng viên hoặc site:

1. Ghi lý do và người phê duyệt thay đổi.
2. Đánh giá ảnh hưởng đến coverage, ca và mốc readiness.
3. Kiểm tra phòng, giảng viên và môi trường thay thế.
4. Cập nhật calendar/register ở nguồn chính thức.
5. Thông báo trực tiếp đến người học và quản lý.
6. Hủy hoặc thay lời mời cũ để tránh nhầm.
7. Kiểm tra người chưa nhận được thông báo.

Không chỉ sửa lịch trên file cá nhân của trainer. Cần một nguồn lịch chuẩn và lịch sử thay đổi.

### 14.3. Nhắc lịch và xác nhận

Có thể dùng nhắc lịch theo các mốc trước buổi học và yêu cầu quản lý xác nhận coverage. Với ca làm, nên nhắc qua kênh người lao động thực sự sử dụng, đồng thời bảo đảm thông tin không làm lộ kết quả học tập cá nhân cho người không có quyền.

## 15. Mẫu lịch đào tạo đa địa điểm và nhiều wave

### 15.1. Bối cảnh giả định

Một doanh nghiệp triển khai ERP theo ba wave tại trụ sở, một nhà máy và hai kho. Lịch ví dụ dưới đây chỉ minh họa cách lập kế hoạch; ngày, số lượng và ca phải được thay bằng dữ liệu được tổ chức xác nhận.

| Wave | Phạm vi | Go-live giả định | Nhóm chính |
|---|---|---|---|
| Wave 1 | Trụ sở và Finance | 01/09 | Finance, Procurement, approver, IT support. |
| Wave 2 | Nhà máy P100 | 01/10 | Production, Warehouse, Quality, Planning. |
| Wave 3 | Kho WH02 và WH03 | 01/11 | Receiving, picking, inventory, logistics. |

### 15.2. Lịch khung theo wave

| Thời điểm tham chiếu | Hoạt động | Đối tượng |
|---|---|---|
| T-6 đến T-5 tuần | Awareness, xác nhận learner inventory và lịch ca | Quản lý, toàn bộ nhóm bị ảnh hưởng. |
| T-5 đến T-4 tuần | Train-the-trainer và đào tạo super user | Key user, trainer, service desk. |
| T-4 đến T-2 tuần | Role-based class và hands-on lab | Người dùng theo vai trò, site và ca. |
| T-2 đến T-1 tuần | Assessment, lớp bù và rà soát readiness | Người chưa học/chưa đạt, approver, manager. |
| T-1 tuần đến cutover | Quick reference, hỗ trợ tại chỗ và nhắc quy trình | Người dùng thuộc wave. |
| T+1 đến T+4 tuần | Hypercare coaching, refresher và lesson learned | Người dùng và super user. |

Khoảng thời gian trên là khung tham chiếu. Với quy trình phức tạp hoặc người dùng ít tiếp xúc máy tính, cần thêm thời gian thực hành; với thay đổi nhỏ, có thể dùng mô-đun ngắn hơn.

### 15.3. Mẫu lớp theo ca tại nhà máy

Giả sử nhà máy có ba ca và cần đào tạo 72 nhân viên kho, sức chứa lớp thực hành tối đa 12 người. Nếu mỗi lượt chỉ có thể rút 6 người khỏi vận hành, cần ít nhất:

\[
\left\lceil\frac{72}{6}\right\rceil=12\text{ lượt}
\]

Số lượt theo coverage (12) cao hơn số lớp theo sức chứa phòng (6), do đó coverage ca là ràng buộc quyết định. Có thể tổ chức các phiên lặp lại cho ca ngày/chiều/đêm, mỗi phiên 6 người, và bổ sung lớp bù cho người vắng.

| Phiên minh họa | Nhóm | Thời điểm bố trí |
|---|---|---|
| P100-WH-D1 | Kho ca ngày, nhóm 1 | Khung thấp điểm đã được quản lý ca xác nhận. |
| P100-WH-D2 | Kho ca ngày, nhóm 2 | Phiên lặp lại, không rút cùng lúc với nhóm 1. |
| P100-WH-E1 | Kho ca chiều, nhóm 1 | Trước/ sau ca theo thỏa thuận và quy định nghỉ. |
| P100-WH-E2 | Kho ca chiều, nhóm 2 | Phiên lặp lại. |
| P100-WH-N1 | Kho ca đêm, nhóm 1 | Khung phù hợp trước ca hoặc thời điểm được phê duyệt. |
| P100-WH-N2 | Kho ca đêm, nhóm 2 | Phiên lặp lại. |

Tên phiên và thời điểm thực tế phải được thay bằng ngày/giờ cụ thể sau khi kiểm tra roster, lịch sản xuất và nguồn lực. Không coi bảng này là lịch ca thực tế của một nhà máy.

Nếu một ca có người nghỉ đúng tuần đào tạo, cần tính riêng nhóm có thể tham gia và nhóm phải học bù. Ví dụ ca đêm có 30 người nhưng 8 người nghỉ trong tuần đó: có thể đào tạo 22 người trong 5 lượt (mỗi lượt tối đa 5), sau đó xếp 8 người còn lại vào 2 lượt khi họ trở lại. Nếu có thể đợi đến khi đủ 30 người, 6 lượt sẽ bao phủ cả ca. Lựa chọn phụ thuộc mốc readiness và khả năng bố trí coverage; người nghỉ không được tính là đã hoàn thành.

### 15.4. Mẫu calendar register

| Trường | Ví dụ minh họa |
|---|---|
| Session ID | P100-WH-D1 |
| Course ID | ERP-WH-RECEIVING |
| Wave/site | Wave 2 / P100 |
| Learner group | Warehouse – ca ngày – nhóm 1 |
| Date/time | Ngày/giờ đã được quản lý ca xác nhận |
| Duration | Theo curriculum và thời gian thực hành |
| Location | Phòng đào tạo P100 hoặc khu lab được phê duyệt |
| Trainer/backup | Trainer chính và trainer dự phòng |
| Capacity | 6 người theo coverage của phiên |
| Environment | Training tenant, build và data set version |
| Material version | SOP/WI/courseware version |
| Status | Planned/Confirmed/Delivered/Rescheduled |
| Attendance/assessment | Liên kết hồ sơ học tập có phân quyền |

## 16. KPI và báo cáo quản trị đào tạo

### 16.1. Độ bao phủ

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Required learner coverage | Người có slot hoặc đã hoàn thành / tổng người bắt buộc. | Đo độ bao phủ kế hoạch. |
| Attendance rate | Người tham dự / người đã đăng ký. | Đo khả năng tham gia. |
| Completion rate | Người hoàn tất khóa / người thuộc diện phải học. | Đo mức hoàn thành. |
| Pass rate | Người đạt assessment / người đã được đánh giá. | Đo mức đạt năng lực. |
| Make-up closure rate | Người vắng/chưa đạt đã hoàn thành bù / tổng người cần bù. | Đo khả năng xử lý thiếu hụt. |

### 16.2. Đo theo ca, site, vai trò và wave

Mọi KPI readiness nên có chiều:

- Wave và ngày go-live.
- Pháp nhân, site, plant, warehouse.
- Ca làm và nhóm vận hành.
- Vai trò và khóa học.
- Nhóm critical/mandatory.
- Trainer và hình thức học.

Không chỉ báo cáo tỷ lệ toàn module. Ví dụ 96% hoàn thành chung vẫn có thể che giấu 40% nhân viên ca đêm tại một kho chưa học.

### 16.3. Hiệu quả và năng lực

Theo dõi thêm:

- Tỷ lệ làm đúng ngay lần đầu trong giao dịch sau đào tạo.
- Số lỗi thao tác hoặc ticket hỗ trợ theo vai trò.
- Tỷ lệ giao dịch bị trả do thiếu/sai thông tin.
- Thời gian xử lý giao dịch trước và sau đào tạo.
- Tỷ lệ người dùng phải được coaching lại.
- Mức độ tự tin và phản hồi của người học.
- Số lỗi liên quan đến tài liệu/phiên bản cũ.

Không quy mọi lỗi vận hành cho đào tạo. Cần phân biệt thiếu kỹ năng với defect hệ thống, dữ liệu sai, phân quyền sai hoặc SOP không rõ.

### 16.4. Dashboard readiness

Dashboard cho steering committee nên hiển thị:

- Tổng số người bắt buộc và đã xác nhận.
- Completion/pass theo wave, site, ca và role.
- Các nhóm critical còn thiếu người đạt.
- Số người vắng, chưa đạt và lịch bù.
- Trạng thái trainer, tài liệu và training environment.
- Mốc đào tạo so với go-live.
- Rủi ro và quyết định ngoại lệ cần phê duyệt.

## 17. Rủi ro thường gặp và biện pháp kiểm soát

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Chỉ xếp lớp giờ hành chính | Ca đêm/ca xoay không được đào tạo. | Lập lịch riêng theo roster và lặp lớp theo ca. |
| Đào tạo tất cả cùng lúc | Thiếu người vận hành tại site. | Coverage planning và đào tạo luân phiên. |
| Dùng một lịch cho mọi wave | Nội dung không khớp ngày go-live hoặc cấu hình. | Calendar riêng theo wave, có version. |
| Lớp quá đông | Không đủ thời gian thực hành và hỗ trợ. | Tính capacity theo loại khóa và tỷ lệ hướng dẫn. |
| Thiếu tài khoản/môi trường lab | Người học chỉ xem demo, không thực hành. | Readiness checklist và test trước lớp. |
| Trainer duy nhất | Hủy lớp khi trainer vắng hoặc quá tải. | Trainer backup và train-the-trainer. |
| Lịch thay đổi không được thông báo | Người học đến sai giờ/địa điểm. | Một nguồn lịch chuẩn, thông báo và xác nhận. |
| Không có lớp bù | Người vắng vẫn thiếu năng lực khi go-live. | Slot dự phòng, owner và escalation. |
| Đo attendance thay cho năng lực | Người dự học nhưng không thao tác được. | Hands-on assessment và manager sign-off. |
| Đào tạo trên phiên bản cũ | Người dùng làm theo màn hình/quy trình sai. | Khóa version tài liệu và refresh sau change. |
| Không tính người trực/approver | Ca hoạt động thiếu vai trò thiết yếu. | Kiểm tra coverage theo chức năng trong từng ca. |
| Coi tỷ lệ toàn doanh nghiệp là đủ | Một site/wave quan trọng vẫn chưa sẵn sàng. | Dashboard drill-down theo site, ca, role và wave. |

## 18. Quy trình lập, duyệt và duy trì training calendar

### 18.1. Các bước thực hiện

1. Nhận deployment plan, wave, cutover và ngày go-live đã xác nhận.
2. Thu thập learner inventory và roster ca theo từng site.
3. Xác định curriculum, vai trò, khóa bắt buộc và tiêu chí đạt.
4. Tính số người, sức chứa lớp, coverage, trainer và phòng.
5. Xác định khung giờ không ảnh hưởng hoạt động thiết yếu.
6. Xếp lịch theo wave, site, role và ca; chừa slot bù.
7. Xác nhận môi trường, tài liệu, thiết bị và giảng viên.
8. Review với HR, quản lý site, process owner và change lead.
9. Phê duyệt, công bố lịch và mở đăng ký.
10. Theo dõi attendance, assessment và thay đổi lịch.
11. Đóng khoảng trống trước readiness gate.
12. Rà soát sau wave và cập nhật lịch wave tiếp theo.

~~~~mermaid
flowchart TD
    A[Deployment wave và ngày go-live] --> B[Learner inventory theo role/site/shift]
    B --> C[Curriculum và tiêu chí đạt]
    C --> D[Kiểm tra ca, coverage và blackout dates]
    D --> E[Tính lớp, trainer, phòng và lab capacity]
    E --> F[Xếp lịch chính và slot bù]
    F --> G[Review với HR, site và process owner]
    G --> H{Đủ nguồn lực và coverage?}
    H -- Không --> E
    H -- Có --> I[Phê duyệt và công bố]
    I --> J[Đào tạo, attendance và assessment]
    J --> K[Readiness review theo wave/site/shift/role]
    K --> L[Hypercare và lesson learned]
~~~~

### 18.2. Ma trận phê duyệt

| Nội dung | Người xác nhận/chịu trách nhiệm |
|---|---|
| Danh sách người học và vai trò | HR/line manager/process owner |
| Ca làm và coverage vận hành | Site/shift manager |
| Nội dung và tiêu chí đạt | Process owner/SME/QA |
| Curriculum và trainer | Training/change lead |
| Môi trường và tài khoản lab | System/training environment owner |
| Lịch tổng thể và phụ thuộc wave | Project manager/deployment lead |
| Ngoại lệ readiness | Người có thẩm quyền theo governance |

Training lead điều phối lịch nhưng không tự xác nhận thay cho quản lý vận hành rằng site đủ người trực hoặc thay process owner xác nhận tiêu chí năng lực.

### 18.3. Quản lý thay đổi sau khi lịch đã công bố

Mọi thay đổi cần ghi:

- Session ID và lịch cũ/mới.
- Lý do và người yêu cầu.
- Ảnh hưởng đến người học, ca và coverage.
- Trainer/phòng/môi trường thay thế.
- Người phê duyệt.
- Thời điểm và kênh thông báo.
- Người chưa xác nhận đã nhận thay đổi.

Nếu ngày go-live đổi, phải đánh giá cả việc đào tạo quá sớm hoặc quá sát ngày mới. Có thể cần refresher, assessment lại hoặc thay tài liệu nếu cấu hình đã thay đổi.

## 19. Checklist trước, trong và sau đào tạo

### 19.1. Trước khi mở lớp

- [ ] Wave, site, role và người học đã được xác nhận.
- [ ] Ca làm, ngày nghỉ và khung giờ vận hành đã được kiểm tra.
- [ ] Coverage tại site đủ trong thời gian lớp.
- [ ] Sức chứa phòng, thiết bị và giảng viên phù hợp.
- [ ] Tài khoản, quyền và dữ liệu training đã sẵn sàng.
- [ ] Build, workflow và tài liệu đúng phiên bản wave.
- [ ] Agenda, learning objectives và assessment đã được duyệt.
- [ ] Có trainer backup, phương án kỹ thuật và slot bù.
- [ ] Người học và quản lý đã nhận thông báo.

### 19.2. Trong lớp

- [ ] Xác nhận danh tính và vai trò người học.
- [ ] Điểm danh và ghi nhận thời lượng tham dự.
- [ ] Học đúng nội dung và phiên bản đã duyệt.
- [ ] Mỗi người có cơ hội thực hành theo tài khoản riêng.
- [ ] Ghi nhận lỗi môi trường, câu hỏi và nội dung chưa rõ.
- [ ] Thực hiện assessment theo tiêu chí.
- [ ] Ghi nhận người cần coaching hoặc học bù.

### 19.3. Sau lớp

- [ ] Cập nhật attendance, completion và pass/fail.
- [ ] Gửi tài liệu và đường dẫn bản hiện hành.
- [ ] Xếp lịch bù cho người vắng/chưa đạt.
- [ ] Báo cáo coverage theo wave/site/ca/role.
- [ ] Chuyển câu hỏi chưa giải quyết đến owner.
- [ ] Cập nhật FAQ/job aid nếu có thay đổi được phê duyệt.
- [ ] Đánh giá readiness và các ngoại lệ trước go-live.

## 20. Bài tập áp dụng

Một doanh nghiệp triển khai ERP theo hai wave:

- Wave A gồm trụ sở và trung tâm phân phối, go-live sau 5 tuần.
- Wave B gồm nhà máy P200 với ba ca, go-live sau 9 tuần.
- Nhóm kho P200 có 90 người, chia đều ba ca; mỗi ca chỉ có thể rút tối đa 5 người trong một lượt.
- Lớp thực hành tối đa 10 người; mỗi lớp cần một giảng viên và một môi trường có đủ 10 tài khoản.
- Có 6 super user và 2 trainer nội bộ tại P200.
- Nhân viên kho phải đạt bài thực hành nhận hàng, xuất kho và xử lý UOM trước khi được giao nhiệm vụ độc lập.
- Ngày cuối tháng là thời điểm kiểm kê và đóng kỳ, không được xếp lớp vận hành kho hoặc Finance vào khung này.

Trong quá trình chuẩn bị:

1. Một giảng viên bên ngoài chỉ có thể đến P200 trong tuần thứ ba trước go-live.
2. Môi trường training chỉ sẵn sàng sau khi refresh dữ liệu, dự kiến hoàn tất trước lớp đầu tiên 4 ngày.
3. Có 8 nhân viên ca đêm nghỉ phép trong tuần dự kiến đào tạo.
4. Một số nhân viên đã tham dự awareness nhưng chưa thực hành.
5. Cấu hình UOM được thay đổi sau một vòng UAT, làm tài liệu hướng dẫn cũ không còn đúng.

Hãy trả lời:

1. Cần thu thập và xác nhận thêm dữ liệu nào trước khi chốt lịch?
2. Tính số lượt tối thiểu để đào tạo 90 nhân viên nếu mỗi lượt chỉ rút tối đa 5 người.
3. Lập phương án lớp theo ba ca, có tính đến người nghỉ phép và sức chứa lớp.
4. Phân bổ vai trò cho 6 super user, 2 trainer nội bộ và giảng viên bên ngoài.
5. Điều kiện nào phải đạt trước khi mở lớp thực hành?
6. Xử lý thế nào với người đã học awareness nhưng chưa thực hành?
7. Cần làm gì khi tài liệu UOM thay đổi sau UAT?
8. Đề xuất readiness gate trước go-live cho nhóm kho P200.

## 21. Gợi ý tự đối chiếu

1. Cần roster chính xác theo từng ca/ngày, lịch nghỉ, thời điểm bàn giao ca, số người tối thiểu phải trực, lịch sản xuất/nhận hàng, vai trò và mức độ bắt buộc, thời lượng khóa, ngày giảng viên có mặt, phòng/thiết bị, tài khoản lab, ngày refresh và ngày hiệu lực cấu hình.
2. Mỗi lượt rút tối đa 5 người nên số lượt tối thiểu theo coverage là \(90/5=18\) lượt (6 lượt cho mỗi ca nếu 30 người/ca đều tham gia được). Coverage là ràng buộc chặt nhất; lớp thực hành 10 chỗ chưa phải giới hạn.
3. Chia theo ca và lịch roster thực tế, mỗi lượt không quá 5 người. Với 8 người ca đêm nghỉ phép, có thể đào tạo 22 người trong 5 lượt và bố trí 8 người học bù trong 2 lượt sau khi trở lại; khi đó tổng là 19 lượt nếu các lớp khác giữ nguyên. Nếu có thể xếp toàn bộ 30 người ca đêm sau kỳ nghỉ, ca này cần 6 lượt và tổng là 18. Không tính người nghỉ là đã được bao phủ. Cần kiểm tra số người từng ca có thể rời vị trí và số phiên thực tế có thể cao hơn nếu phải tách vai trò/địa điểm.
4. Sáu super user có thể chia theo ba ca và các nhóm nghiệp vụ, mỗi ca có đầu mối hỗ trợ; hai trainer nội bộ phụ trách lớp lặp lại, theo dõi attendance/assessment và thay thế khi cần. Giảng viên bên ngoài hướng dẫn nội dung chuyên sâu và train-the-trainer trong tuần có mặt. Phải có lịch dự phòng sau khi giảng viên rời site.
5. Môi trường đã refresh, đúng build/config UOM, tài khoản và quyền theo persona hoạt động, dữ liệu lab reset được, bài thực hành đã được chạy thử, tài liệu phiên bản mới được duyệt, giảng viên sẵn sàng và có phương án khi môi trường lỗi.
6. Awareness chỉ ghi nhận hoàn thành phần nhận thức. Người dùng vẫn phải học role-based training, thực hành và đạt assessment trước khi làm việc độc lập.
7. Thu hồi/đánh dấu tài liệu cũ, cập nhật work instruction, slide, dữ liệu lab và assessment; review với process owner/system owner; chạy lại scenario UOM; phát hành phiên bản mới; thông báo và tổ chức refresher cho người đã học nội dung cũ nếu thay đổi ảnh hưởng thao tác.
8. Xác nhận 100% vai trò critical có người đạt hoặc có người thay thế được phê duyệt; coverage đủ cho ba ca; người nghỉ/chưa đạt có kế hoạch; assessment nhận hàng/xuất kho/UOM đạt; tài liệu đúng version; môi trường và super user sẵn sàng; các ngoại lệ có owner, thời hạn và quyết định của người có thẩm quyền.

**Điểm cần ghi nhớ:** Lịch đào tạo ERP phải gắn với vai trò, ca làm, địa điểm và wave triển khai. Tính đủ chỗ học chưa đủ; cần bảo đảm coverage vận hành, giảng viên, môi trường thực hành, tài liệu đúng phiên bản và lớp bù. Readiness cần được đo theo từng site, ca và vai trò trọng yếu bằng kết quả thực hành, không chỉ bằng danh sách tham dự. Chỉ khi người dùng thực hiện được nhiệm vụ trước thời điểm chuyển đổi và các khoảng trống có phương án được phê duyệt, lịch đào tạo mới hỗ trợ go-live an toàn.
