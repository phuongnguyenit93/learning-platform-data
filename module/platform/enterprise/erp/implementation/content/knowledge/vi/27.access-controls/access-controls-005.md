# Quyền dữ liệu, báo cáo, xuất tệp và chức năng quản trị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quyền truy cập chức năng, quyền trên dữ liệu, quyền báo cáo, quyền xuất dữ liệu và quyền quản trị hệ thống.
2. Thiết kế quyền theo vai trò và phạm vi tổ chức, đồng thời kiểm soát quyền ở cấp bản ghi và trường dữ liệu.
3. Xác định ai được xem, tạo, sửa, duyệt, ghi sổ, xuất, chia sẻ hoặc xóa từng nhóm dữ liệu.
4. Áp dụng nguyên tắc quyền tối thiểu, phân tách nhiệm vụ và phê duyệt độc lập cho các quy trình ERP nhạy cảm.
5. Kiểm soát báo cáo, tệp tải xuống, API, tài khoản dịch vụ và chức năng quản trị.
6. Thiết lập quy trình cấp, thay đổi, rà soát, thu hồi quyền và truy cập khẩn cấp.
7. Xây dựng ma trận quyền, kịch bản kiểm thử âm/dương và bằng chứng nghiệm thu cho từng vai trò.

Bài thuộc chương **Phân quyền và kiểm soát** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm cấu hình quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Một người dùng có thể được phép mở màn hình đơn hàng nhưng không được xem giá vốn; có thể xem báo cáo doanh thu của chi nhánh mình nhưng không được xem lương; có thể tải báo cáo tổng hợp nhưng không được xuất danh sách khách hàng chứa thông tin cá nhân. Vì vậy, phân quyền phải kiểm soát đồng thời chức năng, dữ liệu, phạm vi tổ chức, báo cáo, xuất tệp và thao tác quản trị. Nếu chỉ cấp quyền theo tên chức danh hoặc menu, doanh nghiệp có thể vô tình để lộ dữ liệu hoặc cho phép một người tự thực hiện toàn bộ quy trình nhạy cảm.

## 1. Các lớp quyền trong ERP

### 1.1. Quyền chức năng (functional permission)

Quyền chức năng xác định người dùng được thực hiện hành động nào trong một phân hệ:

- Xem danh sách hoặc chi tiết.
- Tạo mới.
- Sửa khi chứng từ còn ở trạng thái cho phép.
- Gửi duyệt, phê duyệt hoặc từ chối.
- Ghi sổ, phát hành, đóng hoặc hủy.
- In, tải xuống, xuất tệp hoặc chia sẻ.
- Cấu hình, quản trị hoặc chạy tác vụ nền.

Có quyền mở màn hình không đồng nghĩa có quyền thực hiện mọi hành động trên màn hình. Ví dụ, nhân viên mua hàng có thể tạo yêu cầu mua nhưng không được phê duyệt yêu cầu của chính mình hoặc phát hành lệnh thanh toán.

### 1.2. Quyền dữ liệu (data permission)

Quyền dữ liệu xác định người dùng được truy cập đối tượng và trường nào, trong phạm vi nào:

- Đối tượng: khách hàng, nhà cung cấp, hàng hóa, đơn mua, đơn bán, tồn kho, công nợ, bút toán, nhân viên.
- Hành động: xem, tạo, sửa, xóa, duyệt, ghi sổ hoặc xuất.
- Phạm vi tổ chức: tập đoàn, pháp nhân, đơn vị kinh doanh, chi nhánh, kho, phòng ban, trung tâm chi phí.
- Cấp chi tiết: toàn bộ bản ghi, bản ghi do mình phụ trách, bản ghi thuộc nhóm hoặc đơn vị được giao.
- Trường dữ liệu: giá vốn, hạn mức tín dụng, số tài khoản, lương, thông tin cá nhân hoặc dữ liệu nhạy cảm khác.

Ví dụ, nhân viên kho K01 được xem số lượng và vị trí tồn tại K01 nhưng không xem giá vốn hoặc tồn kho của pháp nhân khác. Kế toán trưởng có thể xem giá trị tồn kho của các pháp nhân được giao nhưng không nhất thiết được sửa số lượng kiểm kê.

### 1.3. Quyền báo cáo (report permission)

Quyền báo cáo quyết định:

- Ai được mở báo cáo nào.
- Ai được xem bộ lọc hoặc dữ liệu chi tiết phía sau báo cáo.
- Ai được xem số liệu tổng hợp, drill-down hoặc dữ liệu cá nhân.
- Ai được lưu bộ lọc, lịch chạy, gửi báo cáo định kỳ hoặc chia sẻ dashboard.
- Báo cáo có tuân theo cùng phạm vi pháp nhân, kho, khách hàng và trường nhạy cảm như màn hình giao dịch hay không.

Một báo cáo có thể truy vấn nhiều phân hệ và kết hợp dữ liệu từ nhiều nguồn. Vì vậy, quyền trên báo cáo phải được đánh giá theo dữ liệu đầu vào và mức độ nhạy cảm của kết quả, không chỉ theo tên báo cáo.

### 1.4. Quyền xuất tệp và chia sẻ (export and sharing permission)

Quyền xuất xác định người dùng có thể đưa dữ liệu ra khỏi ERP dưới dạng Excel, CSV, PDF, API download hoặc tệp đính kèm hay không. Quyền này cần được kiểm soát riêng vì một người chỉ có quyền xem vài màn hình vẫn có thể tải hàng nghìn bản ghi rồi chia sẻ ra ngoài.

Các thao tác cần phân biệt:

- In một chứng từ phục vụ nghiệp vụ.
- Tải một báo cáo đã lọc.
- Xuất danh sách hàng loạt.
- Tải tệp đính kèm.
- Gửi báo cáo qua email hoặc liên kết chia sẻ.
- Tạo lịch xuất tự động.
- Truy cập dữ liệu qua API hoặc kết nối BI.

Không nên coi quyền xem và quyền xuất là một quyền duy nhất.

### 1.5. Quyền quản trị (administrative permission)

Quyền quản trị có thể ảnh hưởng đến nhiều người dùng, dữ liệu và cấu hình:

- Tạo, khóa, mở khóa và xóa tài khoản.
- Cấp role, nhóm quyền và phạm vi tổ chức.
- Thay đổi workflow phê duyệt.
- Cấu hình tài khoản kế toán, thuế, ngân hàng, giá và chính sách tồn kho.
- Quản lý tích hợp, khóa API, chứng thư và tài khoản dịch vụ.
- Thay đổi lịch sử, nhật ký, retention hoặc thiết lập bảo mật.
- Chạy import hàng loạt, sửa dữ liệu trực tiếp hoặc tác vụ quản trị.

Không gộp tất cả quyền này vào một role “Admin” dùng hằng ngày. Quyền quản trị nên được chia theo nhiệm vụ và cấp có kiểm soát.

## 2. Mô hình thiết kế quyền

### 2.1. RBAC — cấp quyền theo vai trò

Role-Based Access Control (RBAC) gán quyền cho vai trò nghiệp vụ, sau đó gán vai trò cho người dùng. Ví dụ:

- Nhân viên mua hàng: tạo yêu cầu và PO trong phạm vi được giao.
- Nhân viên kho: xác nhận nhận/xuất và kiểm kê tại kho được phân công.
- Kế toán công nợ: xem, đối chiếu và xử lý hóa đơn AP/AR.
- Người duyệt thanh toán: kiểm tra và duyệt lô theo hạn mức.
- Kiểm toán nội bộ: đọc dữ liệu và nhật ký trong phạm vi kiểm toán.

RBAC dễ quản lý hơn việc cấp từng quyền riêng lẻ cho từng người, nhưng role phải phản ánh nhiệm vụ thực tế và không được quá rộng. Một role “Finance” có thể chứa cả kế toán công nợ, kế toán tổng hợp, người lập lệnh và người duyệt thanh toán; nếu gộp tất cả, nguyên tắc phân tách nhiệm vụ sẽ bị phá vỡ.

### 2.2. ABAC — bổ sung điều kiện theo thuộc tính

Attribute-Based Access Control (ABAC) quyết định quyền dựa trên thuộc tính của người dùng, dữ liệu và ngữ cảnh:

- Người dùng thuộc pháp nhân hoặc đơn vị nào.
- Chứng từ thuộc pháp nhân, kho hoặc trung tâm chi phí nào.
- Giá trị chứng từ có vượt hạn mức phê duyệt không.
- Chứng từ ở trạng thái Draft, Pending, Approved hay Posted.
- Người dùng có phải người tạo hoặc người phụ trách không.
- Truy cập diễn ra từ thiết bị, vị trí hoặc thời điểm có được phép không.

Ví dụ: trưởng mua hàng chỉ được duyệt PO thuộc pháp nhân mình phụ trách và có giá trị trong hạn mức. Nếu PO vượt hạn mức, hệ thống chuyển lên cấp phê duyệt cao hơn. ABAC giúp bổ sung phạm vi và điều kiện mà role tĩnh không thể biểu đạt đầy đủ.

### 2.3. Kết hợp RBAC và ABAC

Một quyết định truy cập nên xét tối thiểu:

**Người dùng + Vai trò + Hành động + Đối tượng + Phạm vi tổ chức + Trạng thái + Thuộc tính nhạy cảm + Ngữ cảnh.**

Ví dụ một nhân viên có role “AP Clerk”:

- Có thể xem hóa đơn nhà cung cấp thuộc pháp nhân A.
- Có thể tạo đề nghị thanh toán cho hóa đơn còn mở.
- Không được tự duyệt lệnh thanh toán do mình lập.
- Không được sửa tài khoản ngân hàng nhà cung cấp.
- Chỉ được xuất danh sách AP đã lọc trong phạm vi được cấp.
- Không được xem dữ liệu AP của pháp nhân B nếu không có phân quyền bổ sung.

### 2.4. Quy tắc cho phép và từ chối

Thiết kế chính sách cần nêu rõ cách xử lý khi nhiều role hoặc điều kiện cùng áp dụng:

- Quyền được cấp phải có nguồn gốc, owner và phạm vi.
- Quyền từ chối đối với dữ liệu/chức năng nhạy cảm phải được thực thi nhất quán ở UI, API, báo cáo và export.
- Không mặc định rằng ẩn nút trên giao diện là đủ để bảo vệ thao tác.
- Khi thuộc tính bắt buộc để ra quyết định bị thiếu hoặc không xác định, từ chối truy cập nhạy cảm hoặc yêu cầu xác minh theo chính sách.
- Mọi quyền ngoại lệ phải có lý do, thời hạn và người phê duyệt.

Không dựa vào thứ tự hiển thị menu hoặc trạng thái giao diện để quyết định quyền. Backend/API phải kiểm tra quyền tại điểm thực hiện hành động.

## 3. Phạm vi quyền trên dữ liệu

### 3.1. Phạm vi tổ chức

Trong ERP nhiều pháp nhân, cần xác định quyền ở các cấp:

| Phạm vi | Ví dụ | Câu hỏi kiểm soát |
|---|---|---|
| Tập đoàn | Dữ liệu hợp nhất | Người dùng có nhiệm vụ xem toàn tập đoàn không? |
| Pháp nhân | TM01, TM02 | Có quyền xem và ghi sổ ở pháp nhân nào? |
| Đơn vị kinh doanh | Sales North, Procurement South | Chỉ xem dữ liệu của đơn vị nào? |
| Chi nhánh/địa điểm | Cửa hàng hoặc văn phòng | Có thể tạo giao dịch tại đâu? |
| Kho/vị trí | K01, A01, A02 | Có thể xem/di chuyển/kiểm kê tồn tại vị trí nào? |
| Phòng ban/trung tâm chi phí | HR, Finance, Cost Center 100 | Có thể xem chi phí và nhân sự của đơn vị nào? |

Không nên mặc định quyền toàn tập đoàn chỉ vì người dùng thuộc phòng ban trung tâm. Cần căn cứ vào trách nhiệm hợp nhất, kiểm soát hoặc hỗ trợ được phê duyệt.

### 3.2. Quyền theo bản ghi

Có thể áp dụng các phạm vi:

- Bản ghi do người dùng tạo.
- Bản ghi được giao phụ trách.
- Bản ghi của nhóm hoặc phòng ban.
- Bản ghi thuộc đơn vị/pháp nhân được cấp.
- Toàn bộ bản ghi trong một miền dữ liệu.

Ví dụ nhân viên bán hàng chỉ xem khách hàng và SO mình phụ trách; trưởng nhóm xem toàn bộ dữ liệu nhóm; quản lý vùng xem các chi nhánh trong vùng. Quy tắc phải xác định rõ khi nhân viên đổi nhóm hoặc nghỉ việc thì quyền đối với bản ghi cũ được chuyển cho ai.

### 3.3. Quyền theo trường dữ liệu

Không phải ai được xem một bản ghi cũng được xem mọi trường của bản ghi đó.

| Trường dữ liệu | Người có thể xem | Người có thể sửa |
|---|---|---|
| Tên và địa chỉ giao hàng | Sales, kho, chăm sóc khách hàng theo nhiệm vụ | Nhóm master data hoặc người được giao |
| Hạn mức tín dụng | Sales theo mức cần biết, Credit Control, Finance | Credit Controller/Approver theo hạn mức |
| Giá vốn và biên lợi nhuận | Finance, quản lý có thẩm quyền | Nhóm định giá/kế toán theo quy trình |
| Tài khoản ngân hàng nhà cung cấp | AP/treasury được phân công, người xác minh | Steward được ủy quyền sau xác minh |
| Lương và thông tin nhân sự | HR và người quản lý theo phạm vi | HR được ủy quyền |
| Mã số thuế và thông tin pháp lý | Finance, procurement/sales theo nhu cầu | Data steward sau khi có bằng chứng |

Có thể dùng che dữ liệu (masking), hiển thị một phần, mã hóa hoặc tách bảng dữ liệu. Việc che trên giao diện phải đi cùng kiểm soát API, báo cáo, export, log và cache để người dùng không lấy được giá trị đầy đủ qua đường khác.

### 3.4. Quyền xem khác quyền sửa và xóa

Một số nguyên tắc:

- Chứng từ đã ghi sổ thường không được sửa/xóa tùy tiện; cần bút toán hoặc chứng từ điều chỉnh.
- Master data đã được giao dịch tham chiếu thường được block/inactivate thay vì xóa vật lý.
- Người xem báo cáo không mặc nhiên được xem dữ liệu gốc hoặc tải toàn bộ bản ghi.
- Người được quyền sửa không mặc nhiên được quyền phê duyệt thay đổi của chính mình.
- Quyền xóa dữ liệu cần giới hạn, có phê duyệt, kiểm tra retention và audit trail.

## 4. Quyền trên báo cáo và dashboard

### 4.1. Báo cáo phải kế thừa phạm vi dữ liệu

Khi người dùng mở báo cáo doanh thu, tồn kho, công nợ hoặc chi phí:

- Phạm vi pháp nhân, chi nhánh, kho và trung tâm chi phí phải được áp dụng.
- Drill-down phải giữ nguyên bộ lọc và quyền trên dữ liệu chi tiết.
- Dashboard hợp nhất chỉ hiển thị cho nhóm có nhiệm vụ hợp nhất.
- Bộ lọc do người dùng tự nhập không được dùng để vượt phạm vi quyền.
- Báo cáo lưu sẵn hoặc được chia sẻ vẫn phải kiểm tra quyền của người mở.

Ví dụ trưởng kho K01 xem báo cáo tồn K01. Nếu họ sửa bộ lọc thành K02, hệ thống phải từ chối hoặc không trả dữ liệu K02; không chỉ ẩn lựa chọn K02 trên dropdown.

### 4.2. Báo cáo tổng hợp và drill-down

Một báo cáo tổng hợp có thể không chứa thông tin nhạy cảm ở cấp dòng, nhưng drill-down có thể mở tên khách hàng, giá mua, tài khoản hoặc thông tin nhân sự. Cần quyết định:

- Người dùng được xem tổng hợp tới cấp nào.
- Drill-down có cần quyền riêng hay không.
- Trường nhạy cảm có được che hoặc loại khỏi dữ liệu chi tiết không.
- Có giới hạn số dòng hoặc phạm vi thời gian không.
- Ai được lưu truy vấn, tạo dashboard hoặc chia sẻ báo cáo.

Không coi báo cáo tổng hợp là an toàn nếu người dùng có thể drill-down hoặc xuất dữ liệu chi tiết không giới hạn.

### 4.3. Báo cáo được gửi định kỳ

Với báo cáo gửi email hoặc tạo lịch tự động:

- Xác minh người nhận và quyền của họ tại thời điểm gửi.
- Kiểm tra quyền lại khi người nhận đổi vai trò hoặc nghỉ việc.
- Không dùng một tài khoản dịch vụ có quyền rộng để gửi dữ liệu tới danh sách nhận không được duyệt.
- Có ngày hết hạn, owner và lịch rà soát danh sách người nhận.
- Ưu tiên liên kết có xác thực và thời hạn thay cho tệp đính kèm chứa dữ liệu nhạy cảm.

Nếu một người dùng được chia sẻ dashboard nhưng sau đó bị thu hồi quyền dữ liệu, dashboard không được tiếp tục cung cấp dữ liệu vượt phạm vi qua cache hoặc bản sao đã lưu.

## 5. Kiểm soát xuất tệp và chia sẻ dữ liệu

### 5.1. Đánh giá rủi ro theo loại xuất

| Hình thức | Rủi ro | Kiểm soát gợi ý |
|---|---|---|
| In một chứng từ | Lộ thông tin trên giấy hoặc máy in chung | Quyền in, watermark, thu hồi bản in sai |
| Xuất báo cáo lọc | Xuất quá phạm vi hoặc quá nhiều dòng | Kế thừa row-level security, giới hạn dòng và audit |
| Xuất master data hàng loạt | Lộ danh sách khách hàng/nhà cung cấp | Quyền riêng, lý do, phê duyệt khi cần |
| Tải tệp đính kèm | Lộ hợp đồng, chứng từ hoặc dữ liệu cá nhân | Quyền theo hồ sơ và phân loại tài liệu |
| Chia sẻ liên kết | Người ngoài hoặc người đã mất quyền vẫn truy cập | Xác thực, thời hạn, phạm vi người nhận và thu hồi |
| Export tự động/API | Tạo bản sao dữ liệu liên tục ngoài ERP | Scope hẹp, service account, log và giới hạn tần suất |

### 5.2. Phân loại dữ liệu trước khi xuất

Một chính sách có thể phân loại:

- **Công khai:** có thể chia sẻ rộng theo chính sách.
- **Nội bộ:** chỉ người dùng nội bộ có nhiệm vụ.
- **Bí mật:** cần quyền cụ thể, giới hạn người nhận và lưu trữ.
- **Nhạy cảm/được bảo vệ:** dữ liệu cá nhân, lương, tài khoản ngân hàng, thông tin định danh hoặc dữ liệu thuộc yêu cầu pháp lý/hợp đồng.

Tên phân loại phải thống nhất với chính sách dữ liệu của doanh nghiệp. Không tự gắn nhãn “an toàn” chỉ vì tệp không chứa mật khẩu; dữ liệu khách hàng hoặc công nợ vẫn có thể nhạy cảm.

### 5.3. Biện pháp kiểm soát tệp

- Chỉ xuất trường cần thiết cho mục đích nghiệp vụ.
- Áp dụng bộ lọc quyền trước khi tạo tệp.
- Giới hạn số dòng, kích thước và tần suất xuất.
- Yêu cầu lý do hoặc phê duyệt cho export có rủi ro cao.
- Gắn watermark gồm người xuất, thời điểm và mã báo cáo nếu phù hợp.
- Mã hóa khi lưu/truyền; quản lý quyền truy cập thư mục đích.
- Thiết lập thời hạn lưu và tự hết hạn liên kết.
- Ghi audit log: ai xuất, dữ liệu nào, phạm vi, số dòng, mục đích và nơi lưu.
- Không ghi nội dung dữ liệu nhạy cảm đầy đủ vào log.
- Có cơ chế phát hiện tải hàng loạt bất thường và chia nhỏ export để né giới hạn.

### 5.4. Xuất tệp không được bỏ qua quyền gốc

Nếu người dùng chỉ được xem khách hàng thuộc pháp nhân A, file CSV cũng chỉ được chứa khách hàng pháp nhân A. Không nên cho phép export qua một endpoint khác với quyền rộng hơn màn hình. Các luồng export nền, báo cáo BI và API download phải sử dụng cùng chính sách quyền hoặc chính sách riêng được đánh giá và phê duyệt.

## 6. Chức năng quản trị và quyền đặc quyền

### 6.1. Chia nhỏ quyền quản trị

Thay vì một role admin toàn quyền, chia theo nhiệm vụ:

| Nhóm quyền | Phạm vi | Ví dụ |
|---|---|---|
| User administration | Tài khoản, trạng thái và nhóm người dùng | Tạo/khóa tài khoản theo yêu cầu đã duyệt |
| Role administration | Role, permission và mapping người dùng | Gán role theo ma trận đã phê duyệt |
| Workflow administration | Luồng duyệt và hạn mức | Cấu hình tuyến phê duyệt theo phiên bản |
| Master/configuration administration | Danh mục và tham số nghiệp vụ | Quản lý mã tham chiếu hoặc cấu hình có owner |
| Integration administration | Endpoint, credential, mapping và lịch đồng bộ | Quản lý kết nối với đối tác |
| Technical administration | Môi trường, job, log, backup và triển khai | Vận hành kỹ thuật theo change ticket |
| Security administration | Chính sách xác thực, session, audit và phân loại | Quản lý kiểm soát bảo mật |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng xung đột phải được đánh giá, có kiểm soát bù và phê duyệt rõ.

### 6.2. Tài khoản đặc quyền (privileged access)

Quyền đặc quyền có thể thay đổi cấu hình, dữ liệu hàng loạt hoặc kiểm soát bảo mật. Cần:

- Tài khoản quản trị riêng với tài khoản làm việc hằng ngày.
- Xác thực mạnh, ưu tiên MFA.
- Cấp quyền theo thời hạn và ticket/approval.
- Dùng PAM hoặc cơ chế tương đương để kiểm soát phiên đặc quyền nếu hệ thống hỗ trợ.
- Ghi log hoạt động quản trị và lưu tập trung.
- Cảnh báo thay đổi role, workflow, tài khoản ngân hàng, quyền export và cấu hình tích hợp.
- Rà soát quyền đặc quyền thường xuyên hơn quyền người dùng thông thường.
- Thu hồi ngay khi hết nhiệm vụ hoặc hết thời hạn.

Không dùng tài khoản quản trị chung cho nhiều người vì không thể xác định ai thực hiện thao tác.

### 6.3. Tài khoản dịch vụ và tích hợp

Tài khoản dịch vụ dùng cho API, batch, ETL, middleware, BI hoặc kết nối ngân hàng. Mỗi tài khoản nên:

- Có owner nghiệp vụ/kỹ thuật và mục đích rõ.
- Chỉ có scope, đối tượng và hành động cần thiết.
- Không dùng tài khoản nhân viên cá nhân để chạy job lâu dài.
- Có secret được lưu trong kho bí mật, luân chuyển theo chính sách.
- Có giới hạn IP/network hoặc certificate khi phù hợp.
- Có thời hạn, lịch rà soát và quy trình thu hồi.
- Ghi log theo client ID/service identity và correlation ID.

Không cấp service account quyền toàn bộ dữ liệu chỉ vì tích hợp cần đọc một vài đối tượng. Với export, xác định chính xác trường, phạm vi, tần suất và đích nhận.

### 6.4. Truy cập khẩn cấp (break-glass)

Khi hệ thống gặp sự cố nghiêm trọng, có thể cần quyền khẩn cấp:

1. Xác định tình huống và người có quyền kích hoạt.
2. Cấp quyền giới hạn trong phạm vi và thời gian cần thiết.
3. Ghi lý do, ticket, người sử dụng và người phê duyệt.
4. Ghi log đầy đủ mọi thao tác.
5. Tự động hết hạn hoặc thu hồi ngay sau khi hoàn tất.
6. Rà soát hậu kiểm độc lập và xử lý mọi thay đổi phát sinh.

Break-glass không phải cách bỏ qua quy trình phê duyệt thường ngày. Nếu cần dùng thường xuyên, phải sửa thiết kế role/workflow thay vì duy trì quyền khẩn cấp liên tục.

## 7. Phân tách nhiệm vụ (Segregation of Duties — SoD)

### 7.1. Mục đích

SoD ngăn một cá nhân tự thực hiện các bước xung đột trong cùng quy trình, đặc biệt khi hành động có thể tạo nghĩa vụ tài chính, thay đổi người nhận tiền hoặc ghi sổ. Kiểm soát không chỉ xét role; phải xét cả người tạo, người sửa, người duyệt và người thực hiện cuối.

### 7.2. Ví dụ xung đột quyền

| Công việc A | Công việc B | Rủi ro |
|---|---|---|
| Tạo nhà cung cấp | Phê duyệt nhà cung cấp | Tạo đối tượng không hợp lệ và tự kích hoạt |
| Thay đổi tài khoản ngân hàng | Duyệt thanh toán cho nhà cung cấp đó | Chuyển tiền tới tài khoản do chính mình thay đổi |
| Lập lô thanh toán | Phê duyệt cùng lô | Tự tạo và tự duyệt lệnh chi |
| Tạo PO | Duyệt PO vượt hạn mức | Tự cam kết chi vượt thẩm quyền |
| Nhập hàng/điều chỉnh tồn | Phê duyệt chênh lệch kiểm kê | Tự làm và tự xác nhận chênh lệch |
| Tạo bút toán | Ghi sổ bút toán nhạy cảm | Tự tạo và tự ghi nhận giao dịch không được kiểm tra |
| Quản trị role | Tự cấp quyền quản trị cho chính mình | Tự mở rộng quyền mà không có phê duyệt |

### 7.3. Ma trận quyền mẫu theo vai trò

| Vai trò | Xem | Tạo/sửa | Phê duyệt | Ghi sổ/thực hiện | Xuất |
|---|---|---|---|---|---|
| Buyer | PO và nhà cung cấp trong phạm vi | PR/PO theo hạn mức | Không duyệt giao dịch do mình lập | Không thanh toán | Báo cáo mua hàng được phép |
| Warehouse Clerk | Tồn và chứng từ kho được giao | GR/GI theo nhiệm vụ | Không duyệt chênh lệch của mình | Xác nhận tác vụ kho | Báo cáo kho đã lọc |
| AP Clerk | AP, hóa đơn và hồ sơ nhà cung cấp cần thiết | Nhập hóa đơn/đề nghị thanh toán | Không tự duyệt lệnh mình lập | Không tự giải phóng thanh toán | Báo cáo AP trong phạm vi |
| Payment Approver | Lô chi, hóa đơn và bằng chứng | Không sửa thông tin thụ hưởng gốc | Duyệt theo hạn mức | Gửi/giải phóng theo quy trình | Báo cáo thanh toán cần thiết |
| Sales Clerk | Khách hàng và SO được giao | Tạo/sửa SO theo trạng thái | Không tự duyệt ngoại lệ tín dụng | Không tự ghi sổ hóa đơn nhạy cảm nếu xung đột | Báo cáo bán hàng được phép |
| Finance Controller | Số dư, báo cáo và giao dịch trong phạm vi | Bút toán điều chỉnh theo quyền | Duyệt nghiệp vụ theo thẩm quyền | Kiểm soát kỳ và đối soát | Báo cáo tài chính được phép |
| Internal Auditor | Dữ liệu và audit log được giao | Không sửa dữ liệu nghiệp vụ | Không phê duyệt giao dịch | Không thực hiện giao dịch | Xuất bằng chứng theo phạm vi kiểm toán |
| System Administrator | Cấu hình kỹ thuật được giao | Tài khoản/role theo ticket | Không tự phê duyệt quyền của mình | Tác vụ kỹ thuật có kiểm soát | Log kỹ thuật theo chính sách |

Đây là ma trận mẫu, không phải cấu hình dùng ngay. Dự án cần phân tích quy trình thực tế, ngưỡng tiền, pháp nhân, quyền của người thay thế và các xung đột kết hợp giữa nhiều role.

### 7.4. Kiểm soát bù khi không thể tách hoàn toàn

Trong nhóm nhỏ, một người có thể phải kiêm nhiều nhiệm vụ. Khi không thể tách SoD:

- Ghi nhận xung đột và lý do nghiệp vụ.
- Có người độc lập kiểm tra trước/sau giao dịch.
- Giới hạn giá trị, phạm vi hoặc thời hạn.
- Bật cảnh báo cho giao dịch có rủi ro.
- Rà soát log và chứng từ theo lịch.
- Được owner/control function phê duyệt và đánh giá lại định kỳ.

Kiểm soát bù phải có bằng chứng. Ghi chú “đã được quản lý đồng ý” mà không có người, thời điểm và phạm vi cụ thể không đủ.

## 8. Vòng đời cấp và thu hồi quyền

### 8.1. Cấp quyền cho người mới (joiner)

1. HR hoặc quản lý xác nhận người dùng, đơn vị, chức danh và ngày bắt đầu.
2. Process owner chọn role chuẩn theo nhiệm vụ.
3. Data owner xác nhận phạm vi pháp nhân, kho, phòng ban hoặc dữ liệu.
4. Security/IAM kiểm tra SoD và quyền nhạy cảm.
5. Người có thẩm quyền duyệt yêu cầu.
6. IT cấp tài khoản, MFA, role và thời hạn nếu là quyền tạm.
7. Người dùng xác nhận truy cập đúng nhiệm vụ; lưu ticket và kết quả.

Không cấp quyền theo yêu cầu miệng hoặc sao chép toàn bộ quyền của một đồng nghiệp mà không đánh giá nhiệm vụ.

### 8.2. Thay đổi vai trò (mover)

Khi người dùng chuyển phòng ban, pháp nhân hoặc nhiệm vụ:

- Đánh giá role cũ và role mới.
- Thu hồi quyền cũ không còn cần thiết.
- Kiểm tra xung đột SoD do tổ hợp quyền mới.
- Cập nhật phạm vi tổ chức và dữ liệu.
- Chuyển giao bản ghi/chứng từ đang phụ trách.
- Xác nhận quyền báo cáo, export, lịch gửi và API.

Không chỉ thêm role mới mà để nguyên quyền cũ; quyền tích lũy có thể làm người dùng có phạm vi rộng hơn nhiệm vụ hiện tại.

### 8.3. Thu hồi khi nghỉ việc (leaver)

Khi nhân sự nghỉ hoặc hợp đồng kết thúc:

- Khóa tài khoản và session theo thời điểm hiệu lực.
- Thu hồi MFA/token, quyền API, thiết bị và liên kết chia sẻ.
- Dừng lịch export/báo cáo do người đó sở hữu.
- Chuyển quyền sở hữu dashboard, file, workflow và chứng từ đang chờ.
- Thu hồi quyền đặc quyền và tài khoản dịch vụ liên quan nếu có.
- Lưu audit log và hồ sơ thu hồi theo chính sách.

Việc khóa tài khoản không thay thế chuyển giao nghiệp vụ. Chứng từ đang chờ duyệt phải được chuyển cho người thay thế có thẩm quyền, không tự động phê duyệt.

### 8.4. Rà soát định kỳ (access recertification)

Owner cần rà soát:

- Người dùng còn làm công việc tương ứng không?
- Role có còn cần thiết không?
- Phạm vi pháp nhân/kho/đơn vị có đúng không?
- Có quyền export hoặc xem trường nhạy cảm không cần thiết không?
- Có tài khoản không hoạt động, tài khoản trùng hoặc tài khoản dùng chung không?
- Có SoD conflict hoặc quyền tạm đã quá hạn không?
- Tài khoản dịch vụ có còn được sử dụng và có owner không?

Tần suất nên dựa trên rủi ro. Quyền đặc quyền, thanh toán, tài khoản ngân hàng và dữ liệu cá nhân cần rà soát thường xuyên hơn quyền xem báo cáo nội bộ thông thường. Mọi quyết định giữ, sửa hoặc thu hồi phải có bằng chứng.

## 9. Audit trail và giám sát truy cập

### 9.1. Sự kiện cần ghi log

- Đăng nhập thành công/thất bại, MFA và thay đổi session.
- Cấp, sửa, thu hồi role hoặc phạm vi dữ liệu.
- Xem/tải dữ liệu nhạy cảm khi chính sách yêu cầu theo dõi.
- Export, in, chia sẻ và tạo lịch gửi báo cáo.
- Tạo/sửa/duyệt/ghi sổ/hủy chứng từ nhạy cảm.
- Thay đổi tài khoản ngân hàng, hạn mức tín dụng và thông tin pháp lý.
- Thay đổi workflow, quyền quản trị, cấu hình tích hợp và secret.
- Truy cập khẩn cấp, chạy job hàng loạt và thao tác trực tiếp dữ liệu.

### 9.2. Nội dung log tối thiểu

Một sự kiện quan trọng nên có:

- User/service identity.
- Hành động và đối tượng.
- Phạm vi pháp nhân/kho hoặc tenant.
- Thời điểm, nguồn truy cập và session/correlation ID.
- Kết quả thành công/thất bại và mã lý do.
- Giá trị trước/sau khi thay đổi nếu được phép lưu.
- Ticket, người duyệt hoặc lý do ngoại lệ.

Log phải chống sửa/xóa trái phép, có quyền truy cập riêng và thời hạn lưu theo chính sách. Không đưa mật khẩu, token, số tài khoản đầy đủ hoặc payload nhạy cảm vào log.

### 9.3. Phát hiện hành vi bất thường

Một số tín hiệu cần xem xét:

- Người dùng tải dữ liệu hàng loạt ngoài giờ hoặc tăng đột biến.
- Một tài khoản truy cập nhiều pháp nhân/kho không thuộc nhiệm vụ.
- Thay đổi tài khoản ngân hàng ngay trước lệnh thanh toán.
- Một người tự tạo và phê duyệt giao dịch.
- Tài khoản quản trị đăng nhập từ nguồn bất thường.
- Service account truy vấn hoặc export vượt tần suất thường lệ.
- Nhiều lần thử truy cập bị từ chối vào dữ liệu nhạy cảm.

Alert cần có người tiếp nhận, thời gian phản hồi và cách điều tra. Một cảnh báo không tự chứng minh hành vi sai; cần xác minh bối cảnh, ticket và log liên quan.

## 10. Triển khai phân quyền trong dự án ERP

### 10.1. Khảo sát và thiết kế

1. Thu thập sơ đồ tổ chức, quy trình, vai trò và ma trận phê duyệt.
2. Lập inventory đối tượng dữ liệu, báo cáo, export, API và chức năng quản trị.
3. Phân loại dữ liệu theo mức nhạy cảm và yêu cầu bảo vệ.
4. Phân tích SoD theo chuỗi nghiệp vụ và hạn mức.
5. Thiết kế role catalogue, phạm vi tổ chức và quyền trường dữ liệu.
6. Xác định quyền báo cáo, export, chia sẻ và tài khoản dịch vụ.
7. Owner nghiệp vụ, Finance, Security và IT cùng phê duyệt ma trận.

### 10.2. Cấu hình và kiểm thử

- Cấu hình role và permission trong môi trường kiểm thử.
- Tạo user đại diện cho từng vai trò, pháp nhân và kho.
- Kiểm tra quyền cho phép và từ chối ở UI, API, báo cáo và export.
- Kiểm thử các tổ hợp SoD, bao gồm quyền tích lũy từ nhiều role.
- Kiểm tra workflow, hạn mức, quyền khẩn cấp và quyền quản trị.
- Thử thu hồi quyền trong lúc có session hoặc lịch export đang hoạt động.
- Ghi lại expected/actual result và bằng chứng.

### 10.3. Cutover và hypercare

Trước go-live:

- Đối chiếu danh sách nhân sự với tài khoản và role được duyệt.
- Kiểm tra tài khoản admin, service account và tích hợp.
- Thu hồi user thử, role tạm và quyền mặc định không cần thiết.
- Xác nhận MFA, audit, backup cấu hình và người trực hỗ trợ.
- Test một số giao dịch đầu-cuối theo từng role.

Trong hypercare:

- Theo dõi lỗi thiếu quyền và cấp quyền dư.
- Xử lý yêu cầu khẩn cấp theo ticket.
- Rà soát export và hoạt động đặc quyền.
- Cập nhật ma trận khi quy trình thực tế thay đổi.
- Không giải quyết lỗi bằng cách cấp role toàn quyền tạm thời mà không có giới hạn và ngày thu hồi.

## 11. Bộ kiểm thử và tiêu chí nghiệm thu

### 11.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Nhân viên kho K01 xem tồn K01 | Cho phép trong phạm vi được giao |
| **AC-02** | Nhân viên K01 đổi bộ lọc sang K02 | Không trả dữ liệu K02 |
| **AC-03** | Sales xem khách hàng nhưng không có quyền xem hạn mức tín dụng | Trường hạn mức được ẩn/che ở UI, API và export |
| **AC-04** | Người dùng chỉ có quyền xem thử gọi API sửa chứng từ | Backend từ chối |
| **AC-05** | AP Clerk tạo lô rồi tự phê duyệt | Chặn do SoD |
| **AC-06** | Người duyệt xem lô trong hạn mức | Cho phép nếu đủ điều kiện |
| **AC-07** | Người duyệt phê duyệt lô vượt hạn mức | Chuyển cấp cao hơn hoặc từ chối |
| **AC-08** | Người dùng export danh sách ngoài phạm vi | Không xuất bản ghi ngoài phạm vi |
| **AC-09** | Người xem dashboard drill-down | Quyền chi tiết được kiểm tra lại |
| **AC-10** | Chia sẻ báo cáo cho người đã bị thu hồi quyền | Không cho truy cập |
| **AC-11** | User leaver còn session hoạt động | Session/token bị thu hồi theo SLA |
| **AC-12** | User chuyển pháp nhân | Thu hồi phạm vi cũ, cấp phạm vi mới sau duyệt |
| **AC-13** | Admin thay đổi role | Ghi audit, yêu cầu ticket/phê duyệt |
| **AC-14** | Break-glass được kích hoạt | Có lý do, thời hạn, log và hậu kiểm |
| **AC-15** | Service account gọi API ngoài scope | Từ chối và ghi nhận sự kiện |
| **AC-16** | Người dùng cố tải tệp nhạy cảm qua endpoint khác | Áp dụng cùng chính sách hoặc chính sách export được duyệt |
| **AC-17** | Một người có hai role tạo SoD conflict | Phát hiện tổ hợp quyền và chặn/áp dụng kiểm soát bù |
| **AC-18** | Quyền tạm hết hạn | Tự thu hồi và ghi audit |
| **AC-19** | User xem báo cáo đã lưu từ người khác | Kiểm tra quyền của người mở, không kế thừa quyền người tạo |
| **AC-20** | Thay đổi tài khoản ngân hàng nhà cung cấp | Người đề nghị không tự xác minh và tự gỡ khóa |

### 11.2. Tiêu chí nghiệm thu

Phân quyền có thể được nghiệm thu khi:

- Mỗi role có owner, mục đích, quyền, phạm vi và người phê duyệt.
- 100% vai trò trọng yếu có test dương và test âm.
- Quyền dữ liệu được áp dụng ở UI, API, báo cáo, export và tích hợp.
- Phạm vi pháp nhân/kho/đơn vị không thể bị vượt qua bằng cách sửa bộ lọc hoặc gọi endpoint khác.
- Trường nhạy cảm được che/giới hạn nhất quán trên mọi kênh.
- Các SoD conflict trọng yếu được chặn hoặc có kiểm soát bù được phê duyệt.
- Quyền admin, break-glass và service account có owner, thời hạn, log và rà soát.
- Quy trình joiner/mover/leaver hoạt động và có bằng chứng.
- Export và chia sẻ có audit, phạm vi, thời hạn và người nhận được xác minh.
- Các sự kiện đặc quyền và thay đổi quyền có thể truy vết.

### 11.3. Hồ sơ bàn giao

Nhóm triển khai nên bàn giao:

1. Role catalogue và ma trận permission.
2. Ma trận phạm vi dữ liệu theo pháp nhân, đơn vị, kho và trường.
3. SoD matrix và danh sách xung đột/kiểm soát bù.
4. Ma trận quyền báo cáo, export, chia sẻ và API.
5. Danh sách tài khoản đặc quyền và service account có owner.
6. Quy trình joiner/mover/leaver, access review và break-glass.
7. Kết quả test dương/âm, bằng chứng và defect còn mở.
8. Runbook giám sát, audit, cảnh báo và xử lý sự cố truy cập.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ cấp quyền theo menu | Người dùng có thể lấy dữ liệu qua API/report/export | Kiểm soát tại backend và từng kênh |
| Role quá rộng | Quyền vượt nhiệm vụ và tăng SoD conflict | Role theo công việc và phạm vi rõ |
| Coi xem là được xuất | Dữ liệu bị đưa ra ngoài không kiểm soát | Permission export riêng |
| Chỉ che trường trên giao diện | API hoặc file vẫn lộ giá trị đầy đủ | Kiểm tra masking ở mọi kênh |
| Chỉ xét một role | Quyền tích lũy từ nhiều role tạo xung đột | Phân tích effective access và SoD |
| Không thu hồi role cũ khi chuyển việc | Người dùng giữ quyền không còn cần thiết | Quy trình mover thu hồi rồi cấp lại |
| Dùng admin chung | Không truy được ai thực hiện thao tác | Tài khoản cá nhân và privileged access riêng |
| Tài khoản dịch vụ có quyền toàn hệ thống | Rủi ro lớn khi secret bị lộ | Scope tối thiểu, owner, rotation và audit |
| Break-glass không hết hạn | Quyền khẩn cấp trở thành quyền thường trực | Tự hết hạn và hậu kiểm |
| Không rà soát quyền định kỳ | Quyền dư tích lũy theo thời gian | Recertification theo rủi ro |

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — Quyền dữ liệu theo pháp nhân

Nhân viên kho K01 được giao quản lý kho K01 thuộc pháp nhân TM01. Người này cần xem số lượng, vị trí và trạng thái hàng, nhưng không cần xem giá vốn hoặc dữ liệu kho K02 thuộc TM02.

**Yêu cầu:** Đề xuất quyền chức năng, phạm vi dữ liệu và các kiểm thử âm.

**Tự đối chiếu:** Cấp role kho với quyền xem và xác nhận tác vụ được giao tại K01/TM01; giới hạn bản ghi theo kho/pháp nhân; che giá vốn; không cấp quyền xem K02/TM02. Test cả màn hình, API, báo cáo drill-down và export bằng cách thay bộ lọc sang K02.

### Bài 2 — SoD trong thanh toán

AP Clerk có thể tạo lô thanh toán và xem hóa đơn. Người này yêu cầu được tự duyệt lô dưới một hạn mức nhỏ để giảm thời gian xử lý.

**Yêu cầu:** Đánh giá rủi ro và đề xuất cách thiết kế.

**Tự đối chiếu:** Không để người lập tự duyệt cùng lô chỉ vì giá trị nhỏ nếu chính sách yêu cầu phân tách. Có thể phân tầng hạn mức cho một approver độc lập; nếu tổ chức quá nhỏ, thiết kế kiểm soát bù có người độc lập hậu kiểm, giới hạn và audit được phê duyệt.

### Bài 3 — Quyền báo cáo và export

Trưởng nhóm bán hàng xem được báo cáo doanh thu nhóm. Báo cáo có drill-down tới khách hàng, giá bán và hạn mức tín dụng; người dùng muốn xuất toàn bộ báo cáo cho đối tác.

**Yêu cầu:** Những quyền và kiểm soát nào cần đánh giá?

**Tự đối chiếu:** Tách quyền xem tổng hợp, drill-down, xem hạn mức, export hàng loạt và chia sẻ ngoài tổ chức. Chỉ xuất trường cần thiết, giới hạn phạm vi nhóm, yêu cầu phê duyệt nếu có dữ liệu nhạy cảm, xác minh người nhận và dùng kênh chia sẻ có thời hạn/audit. Không cho dashboard vượt quyền qua cache hoặc file tải.

### Bài 4 — Thay đổi thông tin nhà cung cấp

Một nhân viên đề nghị thay đổi tài khoản ngân hàng nhà cung cấp, đồng thời có quyền quản trị master data và quyền duyệt thanh toán.

**Yêu cầu:** Xác định xung đột và biện pháp xử lý.

**Tự đối chiếu:** Có xung đột giữa yêu cầu/thay đổi người thụ hưởng và duyệt thanh toán. Tách người đề nghị, người xác minh qua đầu mối đã đăng ký, steward cập nhật và approver độc lập. Tạm khóa thanh toán theo chính sách, ghi audit và chỉ mở sau khi xác minh/duyệt.

### Bài 5 — Rà soát quyền khi nhân sự chuyển đơn vị

Một người chuyển từ kho K01/TM01 sang kho K02/TM02 nhưng vẫn giữ role cũ, quyền export và lịch gửi báo cáo tồn kho K01.

**Yêu cầu:** Lập các bước xử lý quyền.

**Tự đối chiếu:** Thu hồi role và phạm vi K01/TM01, đánh giá SoD, cấp quyền K02/TM02 sau phê duyệt, rà soát lịch export và người nhận, chuyển quyền sở hữu báo cáo, kiểm tra session/token và lưu bằng chứng. Test rằng người dùng không còn xem hoặc tải dữ liệu K01 sau thời điểm hiệu lực.

## Ghi nhớ

Phân quyền ERP phải kiểm soát đồng thời **chức năng, dữ liệu, phạm vi tổ chức, báo cáo, xuất tệp và quản trị**. RBAC tổ chức quyền theo vai trò; ABAC bổ sung điều kiện theo người dùng, dữ liệu, trạng thái và ngữ cảnh. Quyền xem không mặc nhiên bao gồm quyền sửa, duyệt, ghi sổ hoặc export. Phải kiểm soát bản ghi và trường nhạy cảm trên UI, API, báo cáo và tích hợp; phân tách nhiệm vụ ở các bước tạo, xác minh, duyệt và thực hiện. Quyền đặc quyền, service account và break-glass cần owner, thời hạn, audit và rà soát. **Một ma trận quyền chỉ có giá trị khi được kiểm thử cả đường được phép lẫn đường bị từ chối và có thể truy vết mọi ngoại lệ.**
