# Đánh giá tác động tới công việc và phân quyền của người sử dụng

> **Chương:** Thiết kế quy trình đích  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân tích tác động của quy trình **TO-BE** tới nhiệm vụ, trách nhiệm, khối lượng công việc, kỹ năng, địa điểm và thời gian xử lý của từng nhóm người dùng ERP.
2. Xây **ma trận tác động thay đổi** dựa trên sự khác biệt AS-IS/TO-BE, bằng chứng, mức ảnh hưởng, khả năng sẵn sàng và chủ sở hữu hành động.
3. Phân biệt **vai trò công việc**, **trách nhiệm RACI**, **vai trò truy cập hệ thống (RBAC)** và **phân tách nhiệm vụ (SoD)** để không gán quyền chỉ từ chức danh.
4. Thiết kế phân quyền theo nguyên tắc tối thiểu, phạm vi pháp nhân/đơn vị/kho, trạng thái giao dịch, ngưỡng phê duyệt và ủy quyền có kiểm soát.
5. Liên kết tác động công việc và phân quyền với đào tạo, dữ liệu người dùng, SIT/UAT, cutover, hỗ trợ sau go-live và đo mức độ áp dụng.

## 2. Vì sao thiết kế TO-BE phải đánh giá con người và quyền truy cập?

Một lưu đồ quy trình đích có thể cho thấy bớt ba bước nhập liệu, có phê duyệt điện tử và đối chiếu tự động. Nhưng ERP chỉ vận hành nếu từng người **biết phải làm gì, có quyền phù hợp và không thể thực hiện hành vi vượt thẩm quyền**.

Ví dụ, AS-IS nhân viên kho nhận hàng bằng giấy, gửi bảng Excel cuối ca và kế toán ghi số nhập. TO-BE thủ kho ghi nhận nhận hàng trực tiếp tại điểm phát sinh, hệ thống chuyển dữ liệu cho kế toán, còn kế toán xử lý sai lệch đối chiếu. Khi đó:

- Công việc của kho chuyển từ **ghi giấy + bàn giao cuối ca** sang **nhập và kiểm tra dữ liệu tại thời điểm nhận**.
- Công việc kế toán chuyển từ **nhập lại số lượng** sang **soát xét ngoại lệ và đối soát**.
- IT phải bảo đảm thiết bị, mạng, tài khoản, tích hợp và xử lý trường hợp mất kết nối.
- Người quản lý kho cần duyệt điều chỉnh tồn trong phạm vi kho được giao, nhưng không được tự tạo và duyệt mọi điều chỉnh.
- Đào tạo phải được thực hiện theo vai trò và địa điểm, không thể chỉ gửi hướng dẫn chung cho toàn doanh nghiệp.

Nếu chỉ thiết kế màn hình và luồng nghiệp vụ mà bỏ qua các điểm này, tổ chức có thể có **chức năng đúng nhưng công việc bị gián đoạn**, hoặc **người dùng làm được việc bằng quyền quá rộng**, gây rủi ro kiểm soát.

## 3. Bốn lớp cần tách khi đánh giá

| Lớp | Câu hỏi phải trả lời | Đầu ra cụ thể |
|---|---|---|
| **Thay đổi công việc (work impact)** | Những bước nào mất đi, mới xuất hiện, chuyển người, đổi thời điểm hoặc đổi công cụ? | Danh sách tác động theo bước và nhóm vai trò |
| **Trách nhiệm (accountability)** | Ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần tham vấn và thông báo? | RACI, quy tắc bàn giao, SLA |
| **Quyền ERP (system access)** | Ai được xem/tạo/sửa/duyệt/hủy/xuất dữ liệu nào, ở đơn vị/kho nào và trong điều kiện nào? | Role catalog, permission matrix, data access scope |
| **Sẵn sàng thay đổi (adoption)** | Người dùng đã có năng lực, thiết bị, tài liệu và hỗ trợ để thao tác đúng chưa? | Training plan, readiness score, UAT, hypercare plan |

**Không đồng nhất các khái niệm:**

- **Chức danh** là vị trí nhân sự (ví dụ Nhân viên mua hàng).
- **Vai trò nghiệp vụ** là trách nhiệm trong một quy trình (ví dụ người tạo PO).
- **RACI** quy định phân công trách nhiệm, không tự tạo quyền trong ERP.
- **Vai trò truy cập RBAC** là tập quyền kỹ thuật trong giải pháp, có thể được nhiều chức danh sử dụng hoặc kết hợp với phạm vi dữ liệu riêng.
- **SoD** là nguyên tắc phân tách các hành động không nên được một người thực hiện cùng nhau, tùy rủi ro và chính sách.

Một nhân viên có thể kiêm hai vai trò nghiệp vụ nhưng không được có **tổ hợp quyền xung đột** trong cùng một giao dịch/pháp nhân. Ngược lại, hai người cùng chức danh có thể chỉ được truy cập các kho khác nhau.

## 4. Bắt đầu từ khác biệt AS-IS → TO-BE

### 4.1. Danh mục thay đổi theo bước quy trình

Trước khi phân quyền, cần xác nhận TO-BE đã được chủ quy trình thống nhất. Lập bảng cho từng bước:

| Mã bước | AS-IS | TO-BE | Tác động công việc | Tác động quyền |
|---|---|---|---|---|
| P2P-01 | Nhân viên gửi yêu cầu mua qua email | Người yêu cầu tạo PR có mã tham chiếu | Người yêu cầu phải chọn mã hàng, nhu cầu và bộ phận chính xác | Quyền tạo/xem PR trong phạm vi đơn vị |
| P2P-02 | Trưởng bộ phận duyệt bằng chữ ký hoặc chat | Workflow phê duyệt theo hạn mức | Duyệt tại thời điểm thông báo; theo dõi yêu cầu quá hạn | Quyền duyệt có điều kiện số tiền, cấp quản lý và ủy quyền |
| P2P-03 | Mua hàng lập PO trong file riêng | PO được tạo và phát hành trong ERP | Mua hàng phải xử lý trạng thái duyệt, thay đổi đơn và ngoại lệ | Quyền tạo/sửa PO; không tự duyệt PO của mình nếu chính sách cấm |
| P2P-04 | Kho ghi phiếu giấy, gửi kế toán cuối ca | Thủ kho ghi GR tại thời điểm nhận | Chuyển điểm nhập dữ liệu từ AP sang kho; cần thiết bị và kỹ năng tại hiện trường | Kho chỉ nhận hàng ở kho được cấp, không tự duyệt điều chỉnh tồn trọng yếu |
| P2P-05 | Kế toán nhập lại số nhận và hóa đơn | AP nhập hóa đơn, hệ thống đối chiếu với PO/GR | Giảm nhập lặp, tăng phân tích trường hợp lệch | Quyền tạo invoice, xem PO/GR cần thiết, không tự phê duyệt thanh toán |
| P2P-06 | Kế toán và thủ quỹ xử lý chi tiền bằng nhiều bước rời | Lệnh thanh toán đi qua xác nhận và duyệt riêng | Chuyển sang quản lý trạng thái, bằng chứng và xử lý lỗi | Người chuẩn bị chi tiền tách người duyệt/phát hành theo quy tắc |

Không chỉ ghi “công việc tự động hóa”. Mỗi dòng cần chỉ rõ **bước còn lại của con người**, điều kiện không bình thường, người nhận trách nhiệm mới và ảnh hưởng đến hoạt động khi mất mạng hoặc ERP ngừng dịch vụ.

### 4.2. Các dạng thay đổi có thể phát sinh

| Dạng tác động | Dấu hiệu khảo sát | Hành động cần xem xét |
|---|---|---|
| **Bước mất đi** | Ngừng nhập lại dữ liệu hoặc lưu bảng tính phụ | Xác nhận kiểm soát nào phải thay thế, xử lý file lịch sử |
| **Bước mới** | Người dùng phải phân loại mã, ghi lý do, xác nhận trạng thái | Thiết kế màn hình, đào tạo và hỗ trợ |
| **Chuyển trách nhiệm** | Kế toán không nhập GR, kho tự ghi nhận | Cập nhật RACI, mô tả việc, phân quyền và SLA |
| **Đổi thời điểm** | Nhập giao dịch trong ca thay vì cuối ngày | Thiết bị/đường truyền, giờ hỗ trợ, quy trình offline |
| **Đổi mức kiểm soát** | Duyệt điện tử, khóa kỳ, chặn giao dịch lệch | Quy tắc hạn mức, SoD, dấu vết và xử lý ngoại lệ |
| **Đổi kỹ năng** | Từ Excel sang quét mã, tra cứu trạng thái và làm việc với exception queue | Đào tạo theo tình huống, hỗ trợ tại chỗ |
| **Đổi khối lượng** | Giảm nhập lặp nhưng tăng kiểm tra mã nguồn/lỗi tích hợp | Đo effort thực tế, đánh giá phân bổ nguồn lực |
| **Đổi giao tiếp** | Các bộ phận không còn gửi email cho mỗi giao dịch | Thống nhất trạng thái hệ thống, thông báo và đường escalations |
| **Đổi quyền dữ liệu** | Người dùng nhìn thấy nhiều hoặc ít pháp nhân/kho hơn | Kiểm tra bảo mật hàng dữ liệu, xuất báo cáo, danh tính |

### 4.3. Xác nhận khác biệt bằng bằng chứng

Nguồn thu thập nên gồm walkthrough với **người thực hiện**, process owner, kiểm soát nội bộ và IT; nhật ký giao dịch; số lượng tác vụ theo ca; tài liệu quy trình; ma trận quyền AS-IS; mẫu Excel/email; dữ liệu ngoại lệ. Mỗi khác biệt được xác nhận nên có mã, nguồn, người chịu trách nhiệm và trạng thái.

Không dựa vào việc một phòng ban nói “chúng tôi không làm bước này” để kết luận bước ấy không cần. Có thể đó là kiểm soát do phòng khác thực hiện hoặc là ngoại lệ tại một địa điểm. Nếu có nhiều biến thể hợp lệ theo pháp nhân/kho/ca, cần ghi riêng điều kiện áp dụng trước khi chốt TO-BE.

## 5. Lập danh sách người dùng và phạm vi ảnh hưởng

### 5.1. Không chỉ thống kê số tài khoản

Một **user impact inventory** cần phản ánh:

- Nhóm vai trò nghiệp vụ, chức năng phải thao tác và công việc bị thay đổi.
- Đơn vị/pháp nhân, nhà máy/kho, ca làm, nhóm nhân viên thường xuyên và thời vụ.
- Số người dùng **duy nhất**, số người kiêm nhiệm, số quyền cấp đồng thời và nhu cầu tài khoản dịch vụ.
- Kỹ năng số, kinh nghiệm ERP, mức sẵn sàng, ngôn ngữ/điều kiện đào tạo và khả năng truy cập thiết bị.
- Vai trò quan trọng trong kiểm soát: người tạo, người duyệt, người đối soát, người quản lý dữ liệu chủ và quản trị viên.
- Quyền cần khi UAT, go-live, hypercare và vận hành bình thường (có thể khác nhau).

Khi thống kê, tách **số nhân viên** và **số cặp người–vai trò**: một nhân viên làm cả kế toán AP và xử lý dữ liệu chủ chỉ là **một người** nhưng có thể có **hai vai trò truy cập**. Không cộng hai vai trò thành hai người để tính chi phí đào tạo/licensing mà không có quy tắc.

### 5.2. Mẫu bảng tác động theo vai trò

| Role ID | Nhóm người dùng | Điểm thay đổi chính | Năng lực cần bổ sung | Tác động quyền |
|---|---|---|---|---|
| ROLE-REQ | Người yêu cầu mua | Tạo PR, theo dõi duyệt, sửa yêu cầu bị trả | Mã hàng, trung tâm chi phí, tài liệu đính kèm | Tạo/xem PR của đơn vị; không tự duyệt |
| ROLE-BUY | Mua hàng | Xử lý PO, đổi ngày giao, theo dõi nhận hàng | PO lifecycle, ngoại lệ PO, master data | Tạo/sửa PO theo phạm vi; không tự duyệt khi SoD cấm |
| ROLE-APR | Người phê duyệt | Duyệt theo ngưỡng và ủy quyền có hạn | Quy tắc ngân sách, thẩm quyền, log duyệt | Chỉ duyệt đối tượng/hạn mức được giao |
| ROLE-WHS | Thủ kho | Nhập GR theo kho, điều chuyển, báo cáo lệch | Thiết bị, lô/serial, nhập bù, đối soát | Quyền kho được gán; không tự duyệt điều chỉnh rủi ro |
| ROLE-AP | Kế toán phải trả | Nhập hóa đơn, xử lý matching, đối chiếu PO/GR | Trạng thái AP, thuế, lỗi đối chiếu | Tạo/sửa hóa đơn trong kỳ mở; không phê duyệt chi tiền |
| ROLE-GL | Kế toán tổng hợp/Controller | Đối chiếu, khóa kỳ, phân tích sai lệch | Báo cáo, kỳ kế toán, dấu vết điều chỉnh | Quyền kiểm soát kỳ và xem báo cáo theo phạm vi |
| ROLE-SAL | Bán hàng | Nhập và theo dõi đơn bán, phản hồi giao hàng | Trạng thái bán/giao, hạn mức khách hàng | Tạo SO theo đơn vị; không vượt hạn mức |
| ROLE-IT | Quản trị ứng dụng | Cấp quyền có phê duyệt, giám sát tích hợp | RBAC, SoD, log, xử lý sự cố | Quản trị hệ thống, không mặc nhiên được duyệt nghiệp vụ |

Danh sách trên là **mẫu vai trò**, không phải tên role có sẵn của một sản phẩm cụ thể. Phải đối chiếu khả năng mô hình quyền của ERP đã chọn và chính sách bảo mật của tổ chức.

## 6. RACI, RBAC và SoD: mối quan hệ nhưng không thay thế nhau

### 6.1. RACI làm rõ trách nhiệm

RACI gồm:

- **R — Responsible:** người thực hiện công việc.
- **A — Accountable:** người chịu trách nhiệm cuối cùng và quyết định kết quả; thường xác định **một A** rõ ràng cho một hoạt động.
- **C — Consulted:** người được tham vấn trước quyết định.
- **I — Informed:** người được thông báo.

Một ma trận RACI minh họa P2P:

| Hoạt động | Người đề nghị | Mua hàng | Quản lý duyệt | Kho | AP | Controller |
|---|---|---|---|---|---|---|
| Tạo PR | **R** | C | **A** | I | I | I |
| Lập PO | C | **R** | **A** | I | I | I |
| Xác nhận nhận hàng | I | C | I | **R/A** | C | I |
| Ghi nhận hóa đơn và xử lý lệch | I | C | C | C | **R** | **A** |
| Đối soát AP–GL cuối kỳ | I | I | I | C | **R** | **A** |

Trong ví dụ, người quản lý chịu trách nhiệm với quy trình **không nhất thiết là người trực tiếp bấm nút duyệt tất cả PR/PO**. Thẩm quyền cụ thể phụ thuộc hạn mức, pháp nhân, chính sách, ủy quyền và workflow. RACI giúp định nghĩa trách nhiệm; permission matrix mới giúp triển khai quyền kỹ thuật.

### 6.2. RBAC mô tả quyền trong ERP

RBAC (Role-Based Access Control) gắn **người dùng → role → quyền**. Mô hình ERP thực tế có thể kết hợp với điều kiện dữ liệu (pháp nhân/kho/bộ phận), loại giao dịch, trạng thái, giá trị và quan hệ người tạo. Vì vậy “có role AP” **chưa đủ** để cho phép xem mọi pháp nhân hoặc sửa chứng từ đã khóa.

Ví dụ một quyền kỹ thuật phải được định nghĩa rõ:

~~~text
Role: ROLE-WHS-RECEIVER
Action: Create / View goods receipt
Data scope: Kho WH-HN trong pháp nhân C01
Conditions: PO hợp lệ; kỳ kho mở; không cho nhận vượt quy tắc được duyệt
Audit: lưu actor, thời điểm, PO/GR tham chiếu, số lượng và các lần sửa/hủy
Exclusions: không phê duyệt điều chỉnh tồn vượt ngưỡng; không sửa GL
~~~

**Nguyên tắc tối thiểu (least privilege):** chỉ cấp quyền cần thiết để làm nhiệm vụ được duyệt. **Deny by default:** những quyền không được phê duyệt không mặc nhiên khả dụng. Không dùng tài khoản quản trị chung để giải quyết mọi thiếu quyền, vì có thể làm mất dấu vết và phá vỡ SoD.

### 6.3. SoD hạn chế các cặp quyền xung đột

Một số tổ hợp điển hình cần xem xét:

| Xung đột | Nguy cơ | Phương án kiểm soát |
|---|---|---|
| Tạo PO và tự duyệt PO thuộc phạm vi cấm tự duyệt | Mua hàng ngoài thẩm quyền | Workflow kiểm tra người tạo/người duyệt, hạn mức, log |
| Tạo/sửa nhà cung cấp và tự phê duyệt thay đổi tài khoản ngân hàng | Chuyển tiền sai đối tượng | Duyệt độc lập thay đổi dữ liệu nhạy cảm, xác minh nguồn |
| Nhập hóa đơn và tự phê duyệt thanh toán | Thanh toán trái phép hoặc hóa đơn không đúng | Tách tạo hóa đơn, chuẩn bị chi và chấp thuận/giải ngân |
| Tạo điều chỉnh tồn và tự phê duyệt điều chỉnh lớn | Che giấu hao hụt | Quy định ngưỡng, duyệt bởi người khác, chứng từ kiểm kê |
| Cấp quyền và tự phê duyệt/cấp quyền quản trị cho chính mình | Leo thang đặc quyền không giám sát | Phê duyệt quyền độc lập, JML, giám sát tài khoản đặc quyền |
| Ghi bút toán và tự phê duyệt điều chỉnh trọng yếu sau khóa kỳ | Báo cáo sai hoặc sửa sổ trái phép | Khóa kỳ, quyền mở kỳ riêng, soát xét và log |

SoD có thể là **tĩnh** (không cho một người giữ hai role xung đột) hoặc **động/theo giao dịch** (có thể giữ hai vai trò nhưng không được tự duyệt giao dịch mình tạo). Chọn cách áp dụng phù hợp rủi ro và khả năng sản phẩm ERP. Với đơn vị ít người, có thể cần **kiểm soát bù trừ** như duyệt độc lập cấp cao, báo cáo hậu kiểm hoặc giới hạn giao dịch; sự chấp nhận phải được phê duyệt và theo dõi, không âm thầm bỏ SoD.

## 7. Ma trận quyền mẫu cho TO-BE

### 7.1. Ma trận hành động

Quy ước: **C** = tạo; **R** = xem; **U** = sửa trong trạng thái được phép; **A** = duyệt theo chính sách; **M** = quản trị cấu hình/quyền; dấu **—** = không cấp trong mẫu. Đây là **mẫu phân tích**, không phải cấu hình thật của một ERP.

| Vai trò | PR tạo/xem | PO tạo/sửa | PO duyệt | GR nhập | AP nhập hóa đơn | Duyệt chi tiền | Quản trị role |
|---|---|---|---|---|---|---|---|
| ROLE-REQ | C/R | — | — | — | — | — | — |
| ROLE-BUY | R | C/R/U | — | R theo nhu cầu | — | — | — |
| ROLE-APR | R | R | A | — | — | — | — |
| ROLE-WHS | R hạn chế | R | — | C/R/U* | — | — | — |
| ROLE-AP | R | R | — | R | C/R/U* | — | — |
| ROLE-GL | R theo quyền | R theo quyền | — | R | R theo quyền | A** | — |
| ROLE-SAL | — | — | — | R theo phạm vi cần thiết | — | — | — |
| ROLE-IT | — | — | — | — | — | — | M*** |

*U chỉ khi trạng thái nghiệp vụ cho phép sửa và có dấu vết; không cho sửa giao dịch đã khóa hay đã hạch toán nếu chưa qua quy trình điều chỉnh.  
**Việc ROLE-GL được duyệt chi tiền ở đây chỉ là **giả định phân công cho ví dụ**; doanh nghiệp thực tế có thể cần Treasury/Finance Approver riêng, nhiều cấp phê duyệt và cơ chế phát hành ngân hàng độc lập.  
***Quản trị role chỉ khi có **yêu cầu cấp quyền được phê duyệt độc lập**; quản trị viên không tự phê duyệt quyền nhạy cảm của chính mình.*

Ma trận hành động cần đi kèm bảng quyền **theo đối tượng dữ liệu**; nếu không, người dùng chỉ có quyền “xem PO” có thể nhìn thấy PO của mọi pháp nhân hoặc mọi kho.

### 7.2. Phạm vi dữ liệu và điều kiện

| Trường kiểm soát | Ví dụ cần thiết kế | Trường hợp kiểm thử |
|---|---|---|
| **Pháp nhân** | Người dùng C01 chỉ tạo/xem giao dịch của C01 trừ khi có quyền liên pháp nhân | Tài khoản C01 thử truy cập PO của C02 |
| **Kho/địa điểm** | ROLE-WHS ở WH-HN chỉ nhập GR của WH-HN | Tạo GR vào kho khác bằng API hoặc UI |
| **Bộ phận/trung tâm chi phí** | Manager chỉ phê duyệt PR thuộc phạm vi được giao | PR từ bộ phận khác gửi nhầm approver |
| **Hạn mức** | Dưới, bằng và trên ngưỡng cần cấp duyệt khác nhau | Kiểm thử sát biên: mức tối đa và thêm 1 đơn vị tiền |
| **Người tạo/người duyệt** | Không tự duyệt giao dịch bị chính sách cấm | Người tạo đăng nhập bằng role approver |
| **Trạng thái/kỳ** | Chỉ sửa chứng từ draft; khóa sau ghi sổ/kết thúc kỳ | API và UI sửa hóa đơn đã ghi/kỳ khóa |
| **Trường nhạy cảm** | Tài khoản ngân hàng NCC cần quy trình duyệt độc lập | Người tạo NCC thử sửa tài khoản nhận tiền |
| **Báo cáo/xuất dữ liệu** | Chỉ truy vấn và xuất dữ liệu trong phạm vi được giao | Chạy báo cáo tổng hợp, xuất CSV ngoài phạm vi |
| **Thời gian hiệu lực** | Quyền ủy quyền từ ngày–đến ngày, tự hết hạn | Duyệt trước/sau thời gian ủy quyền |

**Chú ý:** Quyền trên màn hình không đủ. Phải kiểm tra cùng kiểm soát ở báo cáo, upload dữ liệu, API, mobile, batch job và tài khoản tích hợp nếu những kênh này nằm trong kiến trúc được chọn.

## 8. Đánh giá mức độ tác động và ưu tiên hành động

### 8.1. Ma trận đánh giá tác động

Một **change impact assessment** nên lập theo từng nhóm vai trò, quy trình và địa điểm. Tối thiểu ghi:

| Trường | Ý nghĩa |
|---|---|
| Impact ID | Mã phát hiện, ví dụ IMP-P2P-WHS-01 |
| Nhóm vai trò/pháp nhân/kho | Ai và phạm vi nào bị ảnh hưởng |
| Bước AS-IS / bước TO-BE | Sự khác biệt phải được chủ quy trình xác nhận |
| Kiểu tác động | Nhiệm vụ, trách nhiệm, khối lượng, thời điểm, dữ liệu, quyền, kỹ năng |
| Mức tác động | Tần suất, số người, mức độ quan trọng và hậu quả nếu làm sai |
| Mức sẵn sàng | Thiết bị, năng lực, quy trình, mức chấp nhận và hỗ trợ |
| Rủi ro chuyển đổi | Điều gì có thể gián đoạn go-live hoặc làm yếu kiểm soát |
| Hành động | Cấu hình, chính sách, phân quyền, đào tạo, thiết bị, hỗ trợ |
| Owner / due date | Người chịu trách nhiệm, hạn hoàn thành và bằng chứng đóng |
| Liên kết yêu cầu | REQ, Role ID, SoD ID, kịch bản UAT, cutover/hypercare ticket |

Mức ưu tiên không nhất thiết tỷ lệ thuận số người bị ảnh hưởng: một nhóm chỉ có hai người nhưng sở hữu quyền phát hành thanh toán có thể cần kiểm tra kỹ hơn nhóm hàng chục người chủ yếu tra cứu dữ liệu.

### 8.2. Mô hình điểm đơn giản cho workshop

Để sắp xếp ưu tiên đào tạo và hỗ trợ, có thể sử dụng:

\[
\mathrm{Priority}=\mathrm{Impact}\times(6-\mathrm{Readiness})
\]

Trong đó:

- **Impact** từ 1 đến 5: 1 = thay đổi nhỏ, ít rủi ro; 5 = thay đổi công việc sâu, tần suất lớn hoặc kiểm soát trọng yếu.
- **Readiness** từ 1 đến 5: 1 = chưa sẵn sàng; 5 = đã được trang bị, đào tạo và có năng lực kiểm thử.
- **Priority** từ 1 đến 25; trong **bài minh họa**, 1–8 là mức theo dõi, 9–14 là mức cần hành động, 15–25 là mức cần tập trung trước go-live.

Đây là **thang tham khảo nội bộ cho bài tập**, không phải chuẩn bắt buộc hay thước đo xác suất rủi ro. Điểm phải được thống nhất định nghĩa giữa các nhóm và **không được dùng điểm thấp để bỏ qua vi phạm SoD, bảo mật hoặc tuân thủ bắt buộc**. Một người có thể rất sẵn sàng thao tác nhưng vẫn được giao tổ hợp quyền nguy hiểm.

### 8.3. Kết quả đánh giá phải dẫn tới quyết định

| Tình huống | Quyết định cần ghi |
|---|---|
| Công việc mới nhưng người dùng đã thành thạo | Cập nhật tài liệu, xác nhận role và kiểm thử |
| Tác động cao, thiếu thiết bị hoặc truy cập tại kho | Hoàn tất hạ tầng/thiết bị và diễn tập tại hiện trường |
| Quyền cần thiết nhưng xung đột SoD | Tách nhiệm vụ hoặc quy trình kiểm soát bù trừ được phê duyệt |
| Vai trò chưa có người chịu trách nhiệm | Chỉ định process owner, sửa RACI và mô hình vận hành |
| Khối lượng xử lý chuyển từ AP sang kho | Đánh giá năng lực ca, thời gian thao tác, đào tạo và KPI |
| Công việc không thuộc đợt triển khai | Ghi deferred/out-of-scope và cách xử lý tạm có kiểm soát |

Không chốt “đào tạo là đủ” cho vấn đề thực chất là **thiếu role, thiếu thiết bị, luật phân quyền sai hoặc dữ liệu chủ chưa sạch**.

## 9. Ví dụ đầy đủ: phân tích tác động tại doanh nghiệp giả định

> **Tình huống minh họa:** Công ty Minh Phát triển khai ERP giai đoạn 1 cho một pháp nhân, ba địa điểm: **trụ sở Hà Nội (45 người dùng)**, **kho Bắc Ninh (35)** và **nhà máy Hải Phòng (40)**. Có **120 người dùng duy nhất** trong phạm vi đánh giá. Quy trình đợt 1 gồm P2P, quản lý kho, tài chính và một phần giao dịch/tra cứu bán hàng liên quan. Số liệu chỉ dùng để học phương pháp, không phải định biên hoặc chi phí thực tế.

### 9.1. Cơ cấu người dùng theo vai trò nghiệp vụ chính

Mỗi nhân viên trong bảng được xếp **một vai trò chính** để cộng số người; các vai trò kiêm nhiệm cần kiểm tra thêm khi cấp quyền.

| Nhóm vai trò chính | Người dùng | Impact (1–5) | Readiness (1–5) | Priority |
|---|---:|---:|---:|---:|
| Người yêu cầu mua (ROLE-REQ) | 42 | 3 | 4 | **6** |
| Mua hàng (ROLE-BUY) | 12 | 4 | 3 | **12** |
| Quản lý duyệt (ROLE-APR) | 10 | 4 | 2 | **16** |
| Kho (ROLE-WHS) | 24 | 5 | 2 | **20** |
| Kế toán AP (ROLE-AP) | 12 | 5 | 3 | **15** |
| Kế toán tổng hợp/Controller (ROLE-GL) | 8 | 4 | 4 | **8** |
| Bán hàng và tra cứu giao hàng (ROLE-SAL) | 8 | 3 | 4 | **6** |
| IT/quản trị ERP (ROLE-IT) | 4 | 4 | 3 | **12** |
| **Tổng nhân viên duy nhất** | **120** | | | |

**Đối soát số người:** 42 + 12 + 10 + 24 + 12 + 8 + 8 + 4 = **120**; theo địa điểm 45 + 35 + 40 = **120**. Hai bảng là **hai góc nhìn của cùng quần thể**, không cộng thành 240. Số người kiêm nhiệm và số quyền thực cấp phải được kiểm tra ngoài bảng phân loại vai trò chính này.

**Đối soát điểm:**

- ROLE-WHS: 5 × (6 − 2) = **20**.
- ROLE-APR: 4 × (6 − 2) = **16**.
- ROLE-AP: 5 × (6 − 3) = **15**.
- ROLE-BUY: 4 × (6 − 3) = **12**.

Các nhóm **Kho, quản lý duyệt và AP** được ưu tiên diễn tập theo tình huống vì tác động cao hoặc mức sẵn sàng còn thấp; không có nghĩa nhóm IT và quyền quản trị được miễn kiểm soát rủi ro vì điểm 12.

### 9.2. Ba thay đổi trọng yếu trong tình huống

| Tác động | AS-IS | TO-BE | Rủi ro nếu chưa sẵn sàng | Hành động |
|---|---|---|---|---|
| **Kho ghi GR trực tiếp** | Ghi giấy, gửi cho AP cuối ca | Quét/nhập GR tại điểm nhận, đồng bộ giao dịch | Thiếu thiết bị/mạng, nhập sai kho, AP thiếu dữ liệu | Trang bị, đào tạo theo ca, thử offline/fallback |
| **Duyệt mua theo workflow** | Trưởng bộ phận ký/nhắn đồng ý | Approver được phân quyền, có hạn mức và log | Không có người ủy quyền, chậm PO, tự duyệt | Ma trận hạn mức, delegate, UAT âm tính |
| **AP xử lý ngoại lệ thay vì nhập lại** | AP nhập số nhận và hóa đơn, so Excel | AP nhập hóa đơn và theo dõi matching exceptions | Không đọc được GR/PO, xử lý sai lệch không có quyền | Quyền xem liên quan, exception queue, UAT lệch giá |

### 9.3. Định lượng tác động thời gian, không thổi phồng lợi ích

Giả định mỗi tháng có **800 phiếu nhận hàng** cần ghi nhận. AS-IS, việc ghi/chuyển/nhập lại tốn bình quân **8 phút/phiếu**. Sau khi thực hiện TO-BE, giả định còn **3 phút/phiếu** cho quét/kiểm tra và thao tác xử lý bình thường.

\[
\mathrm{Giờ\ AS\!-\!IS}=800\times8/60\approx106{,}67\ \mathrm{giờ/tháng}
\]

\[
\mathrm{Giờ\ TO\!-\!BE}=800\times3/60=40\ \mathrm{giờ/tháng}
\]

\[
\mathrm{Thời\ gian\ giảm}=800\times(8-3)/60
=66{,}67\ \mathrm{giờ/tháng}
\]

Như vậy mô hình giả định giảm khoảng **66 giờ 40 phút mỗi tháng**, chưa kể việc xử lý ngoại lệ phát sinh, hỗ trợ và giám sát tích hợp. Đây là **giờ xử lý công việc giảm dự kiến**, không tự động là **tiền tiết kiệm**: nếu nhân viên vẫn hưởng lương như cũ, có thể là thời gian giải phóng để kiểm kê, kiểm soát chất lượng hoặc xử lý đơn nhiều hơn. Chỉ ghi lợi ích tiền vào business case khi có cơ sở giảm làm thêm, thuê ngoài hay tránh tuyển thêm, và không cộng trùng với lợi ích khác.

**Vấn đề quan trọng hơn phép trừ:** một phần công việc chuyển từ AP sang kho. Cần đo riêng **thời gian của từng nhóm**, ca/địa điểm và số giao dịch ngoại lệ, bởi tổng thời gian giảm không đồng nghĩa nhóm kho bớt tải. Tác động sắp xếp công việc phải được quản lý theo **năng lực vận hành từng ca**, không chỉ lợi ích toàn doanh nghiệp.

### 9.4. Danh mục hành động ưu tiên

| ID | Nhóm/địa điểm | Hành động bắt buộc trước go-live | Chủ sở hữu | Bằng chứng đóng |
|---|---|---|---|---|
| IMP-WHS-01 | Kho Bắc Ninh và bộ phận kho liên quan | Kiểm thử thiết bị/đường truyền, GR theo kho, nhận từng phần và quy trình mất mạng | Trưởng kho + IT | UAT tại kho, danh sách thiết bị, biên bản diễn tập |
| IMP-APR-02 | Người duyệt ở ba địa điểm | Chốt hạn mức, người thay thế, quy tắc không tự duyệt và thời gian ủy quyền | Procurement owner + Kiểm soát nội bộ | Approval matrix ký duyệt, UAT role |
| IMP-AP-03 | AP/trụ sở | Thiết kế màn hình ngoại lệ, quyền xem PO/GR và xử lý lệch hóa đơn | AP lead + Finance | SIT P2P và UAT invoice lệch |
| IMP-IT-04 | Quản trị ERP | Quy trình yêu cầu/cấp/thu hồi quyền, audit log, tài khoản đặc quyền | IT security lead | Role catalog, JML test, biên bản SoD review |
| IMP-REQ-05 | Người yêu cầu mua | Huấn luyện chọn mã hàng/chi phí và sửa PR bị từ chối | Purchasing key user | Kết quả thực hành theo role và FAQ |

Danh mục này phải có **hạn hoàn thành thực tế**, người thay thế khi owner vắng và trạng thái mở/đóng. Không mặc định số lượng người dùng ở địa điểm nào cũng có cấu hình mạng/thiết bị hoặc ca làm giống nhau.

## 10. Thiết kế quyền từ bản mô tả vai trò đến cấu hình ERP

### 10.1. Các bước thiết kế permission matrix

1. **Liệt kê tác vụ nghiệp vụ:** xem, tạo, sửa, gửi duyệt, duyệt, từ chối, hủy, ghi sổ, mở kỳ, xuất dữ liệu, quản trị.
2. **Gắn tác vụ với chủ sở hữu:** dùng RACI và quy trình TO-BE đã được xác nhận.
3. **Xác định tập quyền tối thiểu:** role theo chức năng, không cấp mọi quyền của phân hệ chỉ để người dùng mở được một báo cáo.
4. **Áp phạm vi dữ liệu:** pháp nhân, đơn vị, kho, trung tâm chi phí, người dùng sở hữu giao dịch.
5. **Thêm điều kiện:** trạng thái, hạn mức, ngưỡng, tự duyệt, ủy quyền, kỳ đang mở.
6. **Chạy kiểm tra SoD:** static và dynamic; ghi các tổ hợp cần ngăn hoặc có bù trừ được phê duyệt.
7. **Kiểm chứng kênh khác:** API, import, mobile, report, batch job và service account nếu nằm trong phạm vi.
8. **Bàn giao cấu hình và kiểm thử:** role ID, version, owner, use case, bằng chứng PASS/FAIL và quyền được cấp sau UAT.

Không nên thiết kế hàng trăm vai trò quá chi tiết khi có thể tái sử dụng một role cùng **data security scope** để quản lý các kho khác nhau. Ngược lại, một vai trò chung quá rộng cho mọi phòng ban có thể làm mất kiểm soát. Cân bằng số role, dễ quản trị, phân tách trách nhiệm và sự khác biệt nghiệp vụ thật.

### 10.2. Quản lý vòng đời cấp quyền (joiner–mover–leaver)

| Tình huống | Nguyên tắc | Bằng chứng cần giữ |
|---|---|---|
| **Nhân viên mới** | Quản lý đề nghị, role/data scope được phê duyệt trước khi cấp | Ticket, role bundle, approver, ngày bắt đầu |
| **Chuyển bộ phận/kho** | Thu hồi quyền cũ không còn cần trước/đồng thời cấp quyền mới; kiểm tra SoD sau chuyển | Before/after access, kết quả SoD |
| **Nghỉ việc/hết hợp đồng** | Thu hồi tài khoản và truy cập liên quan theo chính sách, kể cả API/token riêng | Ngày thực hiện, trạng thái khóa, danh sách quyền |
| **Ủy quyền tạm thời** | Có phạm vi, thời hạn và người phê duyệt; tự hết hạn | Người ủy quyền, người nhận, lý do, log duyệt |
| **Cấp quyền khẩn cấp (break-glass)** | Chỉ khi cần, phê duyệt và giám sát nâng cao, có thời hạn, hậu kiểm độc lập | Ticket sự cố, phiên truy cập, hành động, soát xét |
| **Tài khoản kỹ thuật** | Quyền tối thiểu theo giao diện, vòng đời secret, không dùng làm tài khoản cá nhân | System owner, scope, rotation, access log |

Role assignment và access review cần có **người phê duyệt khác người thực hiện cấp quyền**, đặc biệt với quyền tài chính, sửa dữ liệu chủ và quản trị. Cần rà soát định kỳ các tài khoản không dùng, quyền tạm hết hạn, nhân viên đổi vị trí và phân quyền theo kho/pháp nhân.

### 10.3. Kiểm soát quyền không chỉ là menu

Một người dùng có thể không thấy nút “Duyệt” nhưng vẫn gửi được yêu cầu qua API; có thể không được mở chứng từ C02 trong màn hình nhưng báo cáo tổng hợp vẫn lọc ra dữ liệu C02. Vì vậy role design phải bao phủ **UI, API, tích hợp, truy vấn, tải lên, tải xuống, báo cáo và quyền quản trị nền tảng** theo khả năng của hệ thống đã chọn.

Cần phân biệt:

- **Authentication:** xác minh người dùng là ai (SSO, MFA hoặc cơ chế danh tính phù hợp).
- **Authorization:** xác định được làm gì trên đối tượng/phạm vi nào.
- **Audit:** lưu đủ bằng chứng ai đã làm gì, khi nào, với giao dịch/dữ liệu nào, kết quả ra sao.

MFA hoặc SSO mạnh **không thay thế** kiểm soát quyền; audit log tốt **không thay thế** việc chặn giao dịch không hợp lệ.

## 11. Liên kết phân quyền với dữ liệu, tích hợp và kiểm thử

### 11.1. Bảng kiểm tra quyền SIT/UAT

Những bài thử dưới đây cần thực hiện bằng **tài khoản role thực** được cấp trên môi trường thử, không chỉ bằng admin.

| Test ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| **UAT-SEC-01** | ROLE-REQ tạo PR đúng đơn vị | Tạo được, xem đúng dữ liệu cần thiết, có audit |
| **UAT-SEC-02** | Người tạo PR thử tự duyệt khi chính sách cấm | Bị chặn dù người đó có menu duyệt khác |
| **UAT-SEC-03** | ROLE-BUY tạo PO vượt ngưỡng và thử phát hành trước duyệt | Không phát hành trái quy tắc, thông báo rõ trạng thái |
| **UAT-SEC-04** | ROLE-APR trong hạn mức và ngoài hạn mức | Duyệt được giao dịch hợp lệ; bị từ chối ngoài quyền |
| **UAT-SEC-05** | Ủy quyền duyệt trong hạn và sau thời hạn | Hợp lệ khi còn hạn; tự hết hiệu lực sau hạn |
| **UAT-SEC-06** | ROLE-WHS của WH-HN thử nhập GR vào WH-BD | Bị chặn ở UI và những kênh tích hợp/import được dùng |
| **UAT-SEC-07** | ROLE-WHS tạo điều chỉnh tồn rồi tự duyệt khi bị cấm | Không được phê duyệt chính chứng từ của mình |
| **UAT-SEC-08** | ROLE-AP nhập hóa đơn lệch giá, thử duyệt chi tiền | Quy trình ngoại lệ đúng; không có quyền phê duyệt chi |
| **UAT-SEC-09** | ROLE-AP sửa invoice đã ghi sổ hoặc trong kỳ khóa | Bị chặn hoặc yêu cầu quy trình đảo/điều chỉnh hợp lệ |
| **UAT-SEC-10** | User C01 xem báo cáo hoặc xuất dữ liệu của C02 | Không lộ dữ liệu ngoài phạm vi được phê duyệt |
| **UAT-SEC-11** | IT cấp role nhạy cảm cho chính tài khoản không có phê duyệt | Cơ chế cấp quyền ngăn hoặc tạo cảnh báo và yêu cầu phê duyệt/hậu kiểm theo chính sách |
| **UAT-SEC-12** | Nhân viên chuyển kho: thu hồi WH-HN, cấp WH-BD | Không còn quyền cũ; quyền mới đúng ngày và dữ liệu kho |
| **SIT-INT-13** | Tài khoản tích hợp gửi dữ liệu hoặc retry sau timeout | Chỉ có quyền nghiệp vụ cần thiết; log đủ; không tạo giao dịch trùng |
| **UAT-SEC-14** | Người dùng chạy báo cáo, API/query và export theo quyền | Kết quả và file xuất chỉ gồm dữ liệu được phép |

**Tiêu chí PASS không chỉ là một thông báo lỗi.** Cần chứng minh hệ thống **không thay đổi trạng thái/dữ liệu trái phép**, không ghi chứng từ sai, không trả về dữ liệu nhạy cảm và có log sự kiện phù hợp. Với yêu cầu phê duyệt, test **cùng người ở nhiều vai trò**, sát ngưỡng tiền, quyền tạm và các bước đảo/hủy.

### 11.2. Phân biệt SIT và UAT trong đánh giá quyền

- **SIT** kiểm tra các hệ thống/phân hệ phối hợp đúng: ví dụ kho nhận GR, tài chính nhận thông điệp, quyền tài khoản tích hợp chỉ đủ ghi dữ liệu được phép; retry không sinh hai chứng từ; sự kiện lỗi có thể đối soát.
- **UAT** kiểm tra người dùng theo vai trò thực hoàn thành nghiệp vụ với điều kiện bình thường/ngoại lệ; không được tự duyệt, không xem sai pháp nhân/kho và có bước xử lý khi thiếu quyền.
- **Kiểm thử bảo mật/SoD chuyên sâu** có thể cần nhóm kiểm soát và an toàn thông tin độc lập; kết quả phải được liên kết với UAT để không sót rủi ro do thiết kế workflow.

Không chỉ kiểm thử **được phép làm gì** mà phải thử **không được phép làm gì**, cả theo UI lẫn các đường nhập/xuất dữ liệu khác được triển khai.

### 11.3. Tác động tới di chuyển dữ liệu và cutover

Khi chuyển dữ liệu từ hệ thống cũ sang ERP mới, cần xác định:

1. Danh tính nhân viên, đơn vị, kho, người quản lý, trạng thái nhân sự nào là **nguồn chuẩn**.
2. Danh sách người dùng đang còn hiệu lực; tài khoản chung/không sử dụng/tài khoản dịch vụ phải xử lý thế nào.
3. Chứng từ mở được chuyển sang trạng thái nào và **ai có quyền tiếp tục xử lý** sau cutover.
4. Lịch sử phê duyệt/audit nào cần chuyển hoặc lưu tra cứu; quy định không tự gán người duyệt mới vào giao dịch cũ nếu thiếu bằng chứng.
5. Những vai trò/ủy quyền tạm có cần tồn tại qua mốc cutover và cách tự hết hạn.
6. Các quyền dành cho đội dữ liệu/cutover có **thời hạn riêng** và phương án thu hồi sau nạp.

Tại go-live, **không dùng tài khoản admin chung để nhập bù mọi giao dịch** nếu mất khả năng xác định người thao tác và phê duyệt. Với quyền khẩn cấp, phải có phê duyệt và ghi log hậu kiểm. Danh sách tài khoản đã cấp phải được đối chiếu với người dùng cần sử dụng, role đã duyệt và phạm vi dữ liệu trước khi mở hệ thống.

## 12. Quản lý thay đổi công việc và mức sẵn sàng vận hành

### 12.1. Đào tạo theo vai trò và tình huống

| Nhóm người dùng | Nội dung đào tạo trọng tâm | Bài thực hành bắt buộc |
|---|---|---|
| Người yêu cầu mua | Tạo PR, chọn mã hàng/bộ phận, bổ sung hồ sơ, theo dõi từ chối | PR đúng/sai mã, PR bị trả, sửa và gửi lại |
| Mua hàng | Lập/điều chỉnh PO, duyệt, trạng thái đơn, giao từng phần | Tạo PO, xử lý thay giá và PO nhận thiếu |
| Approver | Hạn mức, ủy quyền, lý do từ chối, SoD | Duyệt đúng/ngăn tự duyệt, ủy quyền hết hạn |
| Kho | Quét/nhập GR, kho/vị trí, điều chuyển, kiểm kê, mất kết nối | Nhận 2 đợt, sai kho, xử lý offline/fallback và nhập bù |
| AP | Nhập hóa đơn, matching, sai khác, khóa kỳ | Hóa đơn khớp/lệch, xử lý trước và sau khóa |
| Controller | Đối soát, báo cáo, kỳ kế toán, điều chỉnh | So chứng từ–GL, phân quyền mở/khóa kỳ |
| Bán hàng | Đơn hàng, trạng thái giao, tồn và quyền truy cập dữ liệu khách hàng | Tra cứu theo đơn vị, cập nhật trạng thái được phép |
| IT | Quản trị người dùng, JML, SoD, audit, tích hợp | Cấp/thu hồi quyền, role conflict, retry và hỗ trợ lỗi |

Đào tạo nên dùng **tài khoản và dữ liệu mô phỏng đúng quyền được cấp**, có bài thực hành thao tác, phản hồi và **đánh giá năng lực hoàn thành công việc**, không chỉ đo tỷ lệ tham dự.

### 12.2. Kế hoạch hỗ trợ và truyền thông

- **Trước UAT:** giải thích thay đổi trách nhiệm, người nhận việc mới, chính sách và tiêu chí nghiệm thu.
- **Trước go-live:** công bố danh sách vai trò, quyền, người duyệt, kênh hỗ trợ, giờ trực và phương án xử lý sự cố.
- **Ngày cutover:** có key user theo địa điểm/ca, thông báo trạng thái hệ thống, quy trình xử lý giao dịch treo hoặc nhập bù.
- **Hypercare:** phân loại ticket **không biết thao tác**, **thiếu quyền chính đáng**, **quyền quá rộng**, **cấu hình lỗi**, **dữ liệu sai** và **tích hợp lỗi**; mỗi loại có owner khác nhau.
- **Sau ổn định:** cập nhật mô tả công việc, quy trình chính thức, role catalog, đào tạo người mới và cơ chế rà soát quyền định kỳ.

Người quản lý phải truyền đạt **vì sao trách nhiệm thay đổi**, chứ không chỉ gửi danh sách màn hình mới. Ví dụ chuyển thao tác nhập hàng từ kế toán sang kho là thay đổi trách nhiệm đầu nguồn dữ liệu; phải bảo đảm kho có thời gian, thiết bị và hỗ trợ, đồng thời kế toán không còn tự ý chỉnh số lượng đã xác nhận.

### 12.3. KPI đo mức áp dụng và tác động thực tế

| KPI | Cách đo | Cảnh báo diễn giải |
|---|---|---|
| **Độ sẵn sàng đào tạo** | Người hoàn thành bài thực hành đạt / tổng người thuộc role cần đào tạo | Đạt bài thực hành chưa bảo đảm hiệu quả sau go-live |
| **Tỷ lệ dùng quy trình chính thức** | Giao dịch đi qua ERP đúng luồng / tổng giao dịch thuộc phạm vi | Cần xác định quần thể, không bỏ qua giao dịch ngoài ERP |
| **Số ticket quyền hợp lệ** | Ticket thiếu quyền sau khi so với role đã duyệt | Không tự cấp quyền rộng để giảm ticket |
| **Số xung đột SoD mở** | Xung đột chưa giải quyết, chia mức nghiêm trọng | Không coi có hậu kiểm là xóa hết rủi ro |
| **Tỷ lệ giao dịch bị trả/sửa** | Case rework / case đủ điều kiện | Có thể tăng tạm thời khi kiểm soát mới phát hiện lỗi cũ |
| **Thời gian xử lý GR/PR/AP** | Theo case và theo nhóm vai trò/ca/địa điểm | Phân biệt thời gian trôi qua với giờ làm |
| **Khối lượng ngoại lệ** | Giao dịch vào hàng đợi lỗi/duyệt ngoại lệ | Lưu nguyên nhân và tỷ lệ giải quyết đúng hạn |
| **Rà soát quyền** | Người dùng/role được chủ quản xác nhận theo kỳ | Kiểm tra quyền tồn tại thực sự, không chỉ ký danh sách |

Trong 3/6/12 tháng sau go-live, nên so số đo thực với baseline AS-IS và điều chỉnh theo sản lượng, mùa vụ, số người dùng mới, thay đổi chính sách. **Tác động tới con người không kết thúc khi hệ thống được nghiệm thu kỹ thuật.**

## 13. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Thiết kế TO-BE xong mới nghĩ tới vai trò | Không ai nhận trách nhiệm bước mới | Lập user impact và RACI đồng thời với lưu đồ |
| Dùng chức danh để cấp toàn bộ quyền phân hệ | Quyền quá rộng, lộ dữ liệu hoặc xung đột SoD | Role catalog theo tác vụ, dữ liệu, điều kiện |
| Chỉ cấp quyền theo màn hình | API, import, báo cáo vẫn có thể vượt quyền | Kiểm thử mọi kênh nằm trong phạm vi |
| Giảm số bước bằng cách bỏ kiểm soát thủ công | Không còn phê duyệt/đối chiếu tương đương | Xác định mục đích kiểm soát trước khi tự động hóa |
| Coi RACI là hệ thống quyền | Chức danh A bị hiểu nhầm luôn có quyền duyệt | Thiết kế riêng permission và policy approval |
| Một nhân viên có nhiều role bị tính thành nhiều người | Dự toán đào tạo, tải công việc hoặc license sai | Đếm user duy nhất, lưu cặp user–role riêng |
| Chỉ UAT trường hợp người có quyền | Lỗi tự duyệt, vượt kho/pháp nhân không được phát hiện | Test âm tính, role xung đột, biên hạn mức |
| Quyền tạm được cấp nhưng không hết hạn | Đặc quyền tồn tại sau cutover hoặc thay vị trí | JML, expiry, access review, hậu kiểm |
| “Đào tạo xong” chỉ đo dự lớp | Người dùng không biết xử lý ngoại lệ | Bài thực hành, key user, hỗ trợ tại hiện trường |
| Quyền quá chặt nhưng không có đường xử lý ngoại lệ | Giao dịch quan trọng bị đình trệ | Workflow ủy quyền, escalation và break-glass có kiểm soát |
| Tổng giờ tiết kiệm được xem ngay là tiền tiết kiệm | Business case phóng đại lợi ích | Xác minh giảm chi thực tế, tránh đếm trùng |
| Không tính quyền cho chứng từ mở khi cutover | Người dùng không tiếp tục xử lý giao dịch | Chốt owner, trạng thái và quyền truy cập sau chuyển đổi |

## 14. Bài tập thực hành

### Đề bài

Dựa trên tình huống **Công ty Minh Phát**:

1. Hãy tính tổng số người dùng duy nhất từ tám nhóm vai trò. Vì sao không cộng thêm ba số người theo địa điểm?
2. Tính **Priority** của ROLE-WHS, ROLE-APR và ROLE-AP theo công thức ở mục 8. Nhóm nào nên được ưu tiên đào tạo/diễn tập trước?
3. Với 800 phiếu nhận mỗi tháng và thời gian AS-IS/TO-BE lần lượt 8 và 3 phút, tính thời gian giảm dự kiến theo tháng. Có được nhân ngay với lương để ghi tiết kiệm tiền mặt không?
4. Một thủ kho ở WH-HN được cấp ROLE-WHS và ROLE-APR. Người này tạo điều chỉnh tồn kho rồi tự duyệt trong cùng một giao dịch. Hãy xác định **ít nhất hai rủi ro**, **hai biện pháp kiểm soát** và **một bài UAT âm tính**.
5. Một kế toán AP cần xem PO/GR để đối chiếu nhưng không được phép nhập GR hoặc duyệt chi tiền. Hãy viết quyền tối thiểu phù hợp và trường hợp thử quyền.
6. Nhân viên được chuyển từ kho WH-HN sang WH-BD đúng ngày go-live. Hãy nêu các việc cần hoàn thành trong JML/cutover.

### Gợi ý tự đối chiếu

1. 42 + 12 + 10 + 24 + 12 + 8 + 8 + 4 = **120 người**. Ba địa điểm 45 + 35 + 40 cũng là **120 người**, là một cách phân nhóm cùng quần thể; không cộng lần hai.
2. ROLE-WHS = **5 × (6 − 2) = 20**; ROLE-APR = **4 × (6 − 2) = 16**; ROLE-AP = **5 × (6 − 3) = 15**. Cả ba đáng ưu tiên; cần xét thêm SoD/tuân thủ dù điểm khác nhau.
3. (800 × 5) / 60 = **66,67 giờ/tháng**, tương đương **66 giờ 40 phút**. Chỉ xem là lợi ích tiền khi thực sự giảm chi, tránh tuyển/thuê ngoài hoặc chi làm thêm; cần trừ thời gian xử lý ngoại lệ và tránh ghi trùng.
4. Rủi ro **che giấu hao hụt** và **thiếu phê duyệt độc lập**. Kiểm soát: **chặn tự duyệt theo giao dịch**, giới hạn quyền duyệt theo ngưỡng và có soát xét độc lập; kiểm thử thủ kho tạo điều chỉnh rồi đăng nhập bằng role duyệt, **phải bị chặn** nếu chính sách yêu cầu tách người.
5. ROLE-AP có quyền **xem PO/GR thuộc phạm vi cần đối soát**, **tạo/sửa invoice trong trạng thái được phép**, không có quyền nhập GR và không được duyệt chi tiền. UAT: xem PO/GR liên quan thành công; thử tạo GR hoặc duyệt chi **bị từ chối**; kiểm tra log.
6. Xác nhận quyết định điều chuyển và ngày hiệu lực, **thu hồi scope WH-HN**, cấp scope WH-BD, kiểm tra SoD/role kiêm nhiệm, đối chiếu tài khoản và log, thử giao dịch ở hai kho; không giữ quyền cũ chỉ vì cần hỗ trợ ngắn hạn nếu không có phê duyệt riêng.

## 15. Checklist kết thúc thiết kế tác động công việc và phân quyền

- [ ] Đã chốt lưu đồ TO-BE, đường đi chuẩn, ngoại lệ, trách nhiệm và điểm chuyển giao liên phòng ban.
- [ ] Mỗi bước thay đổi có so sánh AS-IS/TO-BE, bằng chứng, owner và phạm vi người dùng/địa điểm.
- [ ] User inventory đếm **người dùng duy nhất** và lưu riêng quyền/role kiêm nhiệm.
- [ ] Có change impact matrix cho công việc, thời gian, kỹ năng, thiết bị, dữ liệu và mức sẵn sàng.
- [ ] Tác động tới nhóm nhận trách nhiệm mới có kế hoạch nguồn lực theo ca/kho/đơn vị.
- [ ] RACI và danh sách vai trò nghiệp vụ được process owner phê duyệt.
- [ ] Role catalog gắn từng quyền với hành động, dữ liệu, pháp nhân/kho, trạng thái và hạn mức.
- [ ] Các xung đột SoD được xử lý hoặc có kiểm soát bù trừ được phê duyệt và giám sát.
- [ ] Ủy quyền, quyền tạm, tài khoản dịch vụ, JML, cấp quyền khẩn cấp và review có quy trình rõ.
- [ ] Có test dương tính **và âm tính** trên UI, API/báo cáo/import nếu thuộc phạm vi.
- [ ] Chứng từ mở và lịch sử kiểm soát sau di chuyển có người chịu trách nhiệm và quyền phù hợp.
- [ ] Training theo role có bài thực hành và kết quả đánh giá năng lực, không chỉ thống kê dự lớp.
- [ ] Cutover/hypercare có hỗ trợ theo địa điểm/ca và đường xử lý ticket thiếu quyền, SoD, dữ liệu, tích hợp.
- [ ] Có KPI theo dõi áp dụng và giá trị công việc trong các kỳ sau go-live.

**Điểm cốt lõi:** Đánh giá tác động của TO-BE đối với người sử dụng không dừng ở danh sách người cần học phần mềm. Phải chứng minh được **ai làm công việc nào, trách nhiệm và khối lượng thay đổi ra sao, có quyền gì trên dữ liệu nào, bị chặn hành vi nào và được hỗ trợ thế nào khi vận hành**. Khi RACI, RBAC, SoD, đào tạo và SIT/UAT được thiết kế đồng bộ, ERP mới có cơ sở để vận hành xuyên suốt, an toàn và có thể nghiệm thu.
