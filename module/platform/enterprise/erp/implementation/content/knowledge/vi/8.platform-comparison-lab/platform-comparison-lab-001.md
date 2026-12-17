# Chọn phiên bản, edition và phạm vi thử nghiệm Odoo hoặc ERPNext để ghi rõ điều kiện so sánh

## 1. Mục tiêu của bài lab

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp cần chọn giải pháp ERP để tiếp tục khảo sát chênh lệch (*fit–gap*), lập kế hoạch tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Một bài thử nghiệm (*proof of concept – PoC*) chỉ có giá trị ra quyết định khi người khác biết chính xác **đã thử sản phẩm nào, ở phiên bản và edition nào, với quyền sử dụng, cấu hình, dữ liệu và quy trình nào**.

Ví dụ, nhận định “Odoo đáp ứng chức năng X, ERPNext không đáp ứng” không đủ để phê duyệt lựa chọn. Kết quả có thể thay đổi nếu hai bên dùng bản phát hành khác nhau, phạm vi quyền khác nhau, một bên đã cài tiện ích mở rộng còn bên kia dùng bản mặc định, hoặc nhóm thử nghiệm chỉ kiểm tra màn hình mà không ghi nhận kết quả hạch toán và dữ liệu. Tương tự, một tính năng có trong tài liệu nhà cung cấp chưa chắc đã được kích hoạt hoặc sử dụng hợp lệ trong môi trường được báo giá.

Sau bài học, người học có thể:

1. Phân biệt **sản phẩm, phiên bản, edition, gói dịch vụ, mô hình triển khai và thành phần mở rộng**, xác nhận chúng từ bằng chứng thực tế.
2. Chọn cấu hình thử nghiệm Odoo hoặc ERPNext phù hợp mục tiêu ERP và có thể tái lập được.
3. Khóa một **phạm vi nghiệp vụ chung**, dữ liệu mẫu, quyền, môi trường và tiêu chí chấp nhận cho hai phương án.
4. Thực hiện kịch bản có đầu vào, bước chạy, kết quả kỳ vọng và bằng chứng; phân loại **đạt, đạt có điều kiện, chưa đạt, chưa thử** mà không suy đoán.
5. Lập báo cáo so sánh ghi rõ giới hạn của bài lab, khoảng trống cần xác minh và công việc phải chuyển vào kế hoạch triển khai ERP.

**Sản phẩm bàn giao của lab** là một hồ sơ có thể truy vết và chạy lại: bản khai cấu hình thử nghiệm, danh sách kịch bản chung, dữ liệu đầu vào, kết quả, bằng chứng, chi phí để đạt cấu hình tương đương và quyết định kiến trúc tạm thời. Lab không thay thế UAT đầy đủ, kiểm toán bảo mật, thử tải ở quy mô thật hay nghiệm thu triển khai chính thức.

## 2. Định nghĩa chính xác cấu hình nào đang được so sánh

### 2.1. Sáu lớp thông tin không được đánh đồng

| Khái niệm | Nội dung cần xác định | Sai sót nếu bỏ qua |
|---|---|---|
| **Sản phẩm** | Odoo hay ERPNext, cùng những ứng dụng/thành phần tạo nên giải pháp chạy được. | So sánh nhầm tên thương hiệu với năng lực của môi trường đang thử. |
| **Phiên bản (*version/release*)** | Phiên bản phát hành, bản vá, mã build/commit hoặc định danh triển khai thực tế nếu có. | Tài liệu của bản mới được dùng để đánh giá bản cũ hoặc ngược lại. |
| **Edition** | Biến thể phân phối/quyền chức năng của sản phẩm, nếu có; phải xác nhận trên hệ thống. | Kết luận tính năng của edition này áp dụng cho edition khác. |
| **Gói quyền và dịch vụ** | Số và loại người dùng, ứng dụng được cấp quyền, mức hỗ trợ, giới hạn API/dung lượng theo hợp đồng. | Thử tính năng có sẵn trong demo nhưng không nằm trong gói được báo giá. |
| **Mô hình triển khai** | Dịch vụ do nhà cung cấp quản lý, nền tảng lưu trữ trung gian, hay tự vận hành; vùng dữ liệu, sao lưu, khả năng cấu hình và truy cập kỹ thuật. | Đánh giá một giải pháp tự cài đặt rồi áp kết luận cho gói SaaS có ràng buộc khác. |
| **Tùy biến và tiện ích bổ sung** | Ứng dụng lõi, module/add-on chính thức, app bên thứ ba, mã tùy biến, dịch vụ tích hợp và phiên bản của từng thành phần. | Ghi công năng của tiện ích bên ngoài thành tính năng tiêu chuẩn, quên phí bảo trì hoặc rủi ro cập nhật. |

Đối với **Odoo**, cần ghi cụ thể lựa chọn **Community hay Enterprise** nếu phạm vi và phương án sử dụng cho phép, cùng mô hình triển khai và các ứng dụng đã cài. Việc một ứng dụng hoặc tiện ích xuất hiện trong bản trình diễn không chứng minh rằng nó được cung cấp ở edition/gói đang định mua. Danh mục ứng dụng, quyền sử dụng và phương án triển khai phải được kiểm tra theo tài liệu phát hành và điều khoản của **đúng phiên bản**.

Đối với **ERPNext**, cần ghi phiên bản **ứng dụng ERPNext**, phiên bản của **Frappe Framework**, các Frappe app bổ sung và cách triển khai/quản lý dịch vụ. Không mặc định ERPNext có hai edition tên Community/Enterprise tương ứng Odoo. Nếu nhà cung cấp chào một gói “Enterprise” hoặc tên thương mại khác, phải ghi đó là **tên gói/hỗ trợ theo hợp đồng của bên chào**, đồng thời xác minh nó thay đổi những quyền, thành phần hoặc cam kết dịch vụ nào.

Giữa cả hai giải pháp, **edition không đồng nghĩa phiên bản**, và **mô hình lưu trữ không đồng nghĩa phạm vi quyền**. Một ứng dụng lõi giống nhau có thể cho trải nghiệm khác khi phân quyền, cấu hình kế toán, tiện ích địa phương hóa hoặc kết nối bên ngoài khác nhau.

### 2.2. Không chốt phiên bản theo trí nhớ hoặc theo chữ “mới nhất”

Trước khi dựng lab, người phụ trách kỹ thuật cần kiểm tra **nguồn chính thức đang áp dụng tại ngày thử nghiệm**: trang phát hành, hướng dẫn cài đặt, tài liệu hỗ trợ, danh mục tính năng theo edition/gói, ma trận tương thích các app và điều khoản giấy phép. Sau đó ghi **mã phiên bản/commit thực tế từ chính môi trường chạy**. Các con số cụ thể có thể thay đổi theo thời gian; vì vậy mẫu trong bài dùng chỗ điền, không ấn định “phiên bản mới nhất” thay người học.

Khi chọn bản để thử, cần xác minh:

- Đó là bản **phát hành có thể vận hành** theo chính sách của nhà cung cấp, được hỗ trợ trong giai đoạn doanh nghiệp dự kiến sử dụng hay không.
- Edition và gói quyền có được phép sử dụng cho **phân hệ, người dùng và số pháp nhân/kho** của lab hay không.
- Phiên bản của module/app phụ thuộc và tiện ích địa phương hóa có **tương thích**, được duy trì, có bản quyền sử dụng phù hợp không.
- Công cụ sao lưu, xuất dữ liệu, giao diện API, cấu hình phân quyền và khả năng giám sát có sẵn trong **mô hình triển khai dự kiến mua** không.
- Nếu bản thử tự nâng cấp theo chính sách nền tảng lưu trữ, có thể ghi **thời điểm chạy, phiên bản quan sát được trước/sau, lịch thay đổi và bản xuất cấu hình** để tránh kết quả mất khả năng tái lập không.

Không nên lấy bản phát triển chưa ổn định để đại diện cho phương án production nếu chưa có lý do và rủi ro được phê duyệt. Nếu doanh nghiệp bắt buộc dùng bản phát hành khác sau thời gian thử, cần lập **kiểm tra hồi quy** cho các kịch bản trọng yếu trước khi kế thừa kết luận từ bản cũ.

## 3. Bước 1 – Chọn ứng viên thử nghiệm và lập bản khai cấu hình

### 3.1. Quy tắc chọn ứng viên

Mỗi ứng viên phải là **một cấu hình cụ thể có thể triển khai và mua/duy trì được**, chẳng hạn Odoo ở một edition và mô hình triển khai xác định, hoặc ERPNext với bộ phiên bản tương thích và lựa chọn vận hành cụ thể. Nếu muốn so cả Odoo Community và Enterprise, hãy xem chúng là **hai cấu hình ứng viên riêng**, có hai bản khai và hai bộ kết quả. Không gộp điểm một tính năng từ Community với một tính năng chỉ có trong Enterprise thành một ứng viên ảo.

Một lab không bắt buộc phải cài cả Odoo lẫn ERPNext nếu nhiệm vụ chỉ là kiểm chứng một ứng viên trước khi quyết định. Khi làm **so sánh đối chứng**, cần chạy cùng bộ kịch bản trên từng ứng viên, ghi rõ phần nào chưa thể dựng tương đương và vì sao.

### 3.2. Mẫu bản khai cấu hình (*lab manifest*)

Điền các trường dưới đây bằng dữ liệu có kiểm chứng từ **môi trường thật**. Giá trị đặt trong dấu `<...>` là vị trí chờ điền, **không phải mã phiên bản hoặc thông số đã được xác nhận**.

```yaml
lab_id: ERP-COMP-001
baseline_id: ERP-BL-001
assessment_date: "<YYYY-MM-DD>"
candidate_id: "<OD-01 hoặc EN-01>"
product: "<Odoo hoặc ERPNext>"
product_release: "<phiên bản chính/phụ/bản vá thực tế>"
build_or_commit: "<mã build/commit nếu có; nếu không có ghi cách xác nhận>"
edition: "<Community/Enterprise nếu là Odoo; không áp nhãn Odoo cho ERPNext>"
service_plan: "<gói quyền/dịch vụ và tài liệu xác nhận>"
deployment: "<managed/SaaS/PaaS/self-hosted, tên nhà vận hành>"
hosting_region: "<vị trí lưu dữ liệu được xác nhận>"
framework_version: "<Frappe Framework nếu dùng ERPNext; n/a nếu không áp dụng>"
installed_apps:
  - "<tên module hoặc app, phiên bản, nhà cung cấp và nguồn cài đặt>"
localization: "<quốc gia, kế toán/thuế/đơn vị tiền, gói cài đặt và phiên bản>"
environment: "<lab/UAT; số instance, vùng, dung lượng, backup>"
database_snapshot: "<mã snapshot hoặc mốc tạo dữ liệu mẫu>"
users_and_roles: "<mã ma trận vai trò/phiên bản>"
integrations: "<kết nối mô phỏng hay kết nối thật được phép thử>"
config_change_log: "<đường dẫn/mã hồ sơ thay đổi của chính bài lab>"
evidence_owner: "<người thực hiện và người xác nhận>"
```

Đây là **mẫu nội dung để lưu trong hồ sơ dự án**, không yêu cầu tạo tệp ngoài Markdown/YAML bài học. Khi triển khai thực tế có thể dùng cấu trúc khác nhưng phải bảo toàn khả năng truy vết.

Các trường `installed_apps` và `config_change_log` đặc biệt quan trọng: cùng phiên bản sản phẩm nhưng một bên bật chức năng, cài thêm tiện ích hoặc sửa quy tắc duyệt thì kết quả không còn phản ánh cùng cấu hình. Cần ghi thay đổi trước khi chạy lại kịch bản và gắn mỗi kết quả với một mã bản khai cụ thể.

### 3.3. Xác minh edition và quyền thay vì suy từ giao diện

Một trình tự kiểm tra thực tế:

1. Lấy bằng chứng bản phát hành/build từ giao diện thông tin hệ thống hoặc lệnh/endpoint được tài liệu chính thức hỗ trợ, với quyền được phép.
2. Đối chiếu giấy phép, thông tin gói và danh sách phân hệ có quyền sử dụng với **báo giá của đúng ứng viên**.
3. Liệt kê tiện ích chính thức và tiện ích bên thứ ba đang cài, nguồn cung cấp, phiên bản, giấy phép và đơn vị bảo trì.
4. Ghi những tính năng chỉ có trong demo hoặc môi trường khác thành **chưa xác minh**, chưa coi là chức năng sẽ có trong production.
5. Từ chối kết luận “đạt chuẩn” đối với tính năng chỉ chạy nhờ bản dùng thử khi chưa có điều khoản cấp quyền và chi phí để sử dụng hợp lệ.

Một kỹ năng có thể có theo tài liệu nhưng lỗi ở cấu hình đang chạy vẫn là **kết quả của lab hiện tại**. Khi sửa hoặc nâng bản, phải chạy lại kịch bản và lưu kết quả mới, không xóa lịch sử đánh giá ban đầu.

## 4. Bước 2 – Khóa phạm vi nghiệp vụ giống nhau cho mọi ứng viên

### 4.1. Chọn phạm vi vừa đủ để kiểm chứng quyết định ERP

Lab nên chọn một lát cắt đủ đi hết quy trình liên phòng ban và dữ liệu, thay vì chỉ bấm thử từng màn hình. Ví dụ doanh nghiệp phân phối lựa chọn ERP cho tài chính, mua hàng, bán hàng và kho; phạm vi lab gồm:

| Mã | Quy trình/thành phần | Điểm bắt buộc kiểm chứng | Giới hạn chủ động của lab |
|---|---|---|---|
| `SC-01` | Mua hàng đến ghi nhận phải trả (*procure-to-pay*) | Đặt mua, nhận hàng, ghi nhận đơn giá, công nợ và liên kết chứng từ. | Không thử toàn bộ mua hàng nhập khẩu và thanh toán ngân hàng thực. |
| `SC-02` | Bán hàng đến ghi nhận phải thu (*order-to-cash*) | Đơn bán, xuất kho, hóa đơn, công nợ và xử lý trạng thái. | Không thử mọi cổng thanh toán/marketplace. |
| `SC-03` | Quản lý tồn theo kho và lô | Tồn đầu kỳ, nhập theo lô, xuất đúng lô, chuyển kho và đối soát tồn chi tiết. | Không đánh giá tự động hóa thiết bị kho nếu không thuộc mục tiêu. |
| `SC-04` | Sổ cái và đối chiếu số dư | Dấu vết giao dịch, báo cáo công nợ/sổ cái theo cấu hình kế toán đã thống nhất. | Không kết luận tuân thủ kế toán quốc gia chỉ từ dữ liệu giả lập. |
| `SC-05` | Phân quyền và phê duyệt | Người tạo không thể tự phê duyệt giao dịch vượt quyền theo chính sách mẫu. | Không thay thế đánh giá SoD và an ninh toàn hệ thống. |
| `SC-06` | Di chuyển dữ liệu mẫu | Nạp dữ liệu chủ, số dư/tồn ban đầu, khóa liên kết và đối soát trước–sau. | Chưa đo năng lực di chuyển dữ liệu sản xuất đầy đủ. |
| `SC-07` | Tích hợp ngoài hệ thống | Trao đổi một đơn hàng từ hệ thống mô phỏng, xác nhận mã và xử lý gửi lặp. | Không kết luận sẵn sàng của tất cả kết nối thực tế. |
| `SC-08` | Vận hành và thoát dữ liệu | Ghi nhật ký lỗi, truy vết, sao lưu/khôi phục theo phạm vi cho phép, xuất dữ liệu kiểm chứng. | Không coi một lần export thành bằng chứng hoàn chỉnh của kế hoạch exit. |

Khi chốt phạm vi, ghi rõ **mục tiêu kinh doanh, mức ưu tiên, kết quả kỳ vọng và bộ phận nhận xét**. Các yêu cầu pháp lý địa phương, hóa đơn điện tử, ngân hàng, phân nhiệm và báo cáo quản trị cần được chuyển thành kịch bản riêng nếu là điều kiện bắt buộc, không kết luận “đáp ứng” chỉ vì một hình thức mẫu đã chạy.

### 4.2. Cổng điều kiện bắt buộc trước khi so điểm

Một số nhu cầu có thể là điều kiện **đạt/không đạt** thay vì bù trừ bằng điểm. Ví dụ:

- Có phương án được chứng minh để kiểm soát **mã lô và tồn theo lô**, nếu nghiệp vụ bắt buộc truy xuất nguồn gốc.
- Có khả năng **phân quyền và truy vết phê duyệt** theo chính sách kiểm soát nội bộ, kể cả người dùng không được tự duyệt giao dịch của mình.
- Có phương thức **trích xuất dữ liệu và giữ chứng từ** đáp ứng phạm vi cần lưu, cùng quyền sử dụng và chi phí được làm rõ.
- Có cách xử lý **đơn hàng/chứng từ và số dư chính xác**, đối soát được với nguồn và hiểu rõ thời điểm chốt dữ liệu.
- Có khả năng triển khai trong phạm vi quyền, hạ tầng và cam kết hỗ trợ thực tế của doanh nghiệp.

Nếu chưa chứng minh được một điều kiện bắt buộc, ghi **chưa đủ bằng chứng / chưa vượt cổng**. Không cho điểm cao ở giao diện hoặc giá để che điểm không đạt ở điều kiện có thể gây thất bại go-live.

## 5. Bước 3 – Tạo bộ dữ liệu và kịch bản đầu vào giống nhau

### 5.1. Bộ dữ liệu ví dụ cho lab

Một bộ dữ liệu nhỏ nhưng khép kín giúp người học tự tính kết quả. Giả sử **một pháp nhân**, hai kho `K1` và `K2`, tiền tệ **VND**, múi giờ `Asia/Ho_Chi_Minh`, hai mã hàng và hai đối tác:

| Đối tượng | Mã | Thuộc tính dùng trong lab |
|---|---|---|
| Khách hàng | `KH-01` | Khách hàng bán chịu; điều khoản và mã thuế chỉ dùng dữ liệu mẫu. |
| Nhà cung cấp | `NCC-01` | Cung cấp hàng `SP-LO`; thanh toán sau, theo quy trình mua hàng. |
| Sản phẩm theo lô | `SP-LO` | Đơn vị tính: cái; theo dõi lô; giá nhập mẫu 100.000 VND/cái; giá bán mẫu 150.000 VND/cái. |
| Sản phẩm thông thường | `SP-NO` | Đơn vị tính: cái; giá vốn tồn đầu kỳ mẫu 50.000 VND/cái. |
| Kho | `K1`, `K2` | Hai vị trí quản lý tồn độc lập trong cùng pháp nhân. |

Tồn mở đầu lab được nạp như sau; chưa có giao dịch mua/bán ở kỳ thử:

| Kho | Sản phẩm | Lô | Số lượng đầu kỳ | Giá vốn đơn vị mẫu |
|---|---|---|---:|---:|
| K1 | `SP-LO` | `LO-A` | 40 | 100.000 VND |
| K1 | `SP-LO` | `LO-B` | 30 | 100.000 VND |
| K2 | `SP-NO` | Không quản lý lô | 60 | 50.000 VND |

**Quy tắc kiểm thử:** các giá trị số lượng được tính theo đơn vị *cái*; các phép tính giá trị sau đây dùng giá chưa thuế để kiểm tra nghiệp vụ cơ bản. Thuế, tài khoản kế toán, định khoản tự động, phương pháp giá vốn, kỳ hạch toán và thuật toán phân bổ lô là **cấu hình phải ghi rõ**, không tự coi tất cả sản phẩm hoặc bản cài mặc định có cùng cách xử lý. Nếu một môi trường chưa có tính năng theo lô hoặc kho theo cấu hình dự kiến, ghi khoảng trống và phương án bổ sung trước khi chạy.

Đối với ứng viên Odoo hay ERPNext, **mã định danh trong hai môi trường phải giữ cùng ý nghĩa nghiệp vụ** dù tên trường hoặc mã nội bộ của phần mềm có thể khác. Mỗi bên cần có bảng ánh xạ trường nguồn/đích đã duyệt để chứng minh không đánh tráo đối tượng khi đối soát.

### 5.2. Các giao dịch cố định phải thực hiện

| Mã test | Hành động | Dữ kiện đầu vào | Kết quả kỳ vọng có thể đối soát |
|---|---|---|---|
| `TC-P01` | Tạo đơn mua, nhận hàng và ghi nhận nghĩa vụ phải trả | Mua 20 `SP-LO`, giá 100.000 VND/cái, nhập kho K1 theo lô mới `LO-C`. | Nhập thêm 20 cái vào K1/`LO-C`; giá trị mua mẫu trước thuế **2.000.000 VND**; chứng từ mua–nhận–phải trả liên kết đúng. |
| `TC-S01` | Tạo đơn bán, xuất hàng và ghi nhận phải thu | Bán 15 `SP-LO` lô `LO-A` từ K1 cho `KH-01`, giá bán 150.000 VND/cái. | Xuất đúng 15 cái `LO-A`; giá trị bán mẫu trước thuế **2.250.000 VND**; chứng từ bán–xuất–phải thu liên kết đúng. |
| `TC-W01` | Chuyển kho nội bộ | Chuyển 10 `SP-NO` từ K2 sang K1. | K2 giảm 10 và K1 tăng 10 cái `SP-NO`; tổng toàn pháp nhân không đổi. |
| `TC-A01` | Kiểm soát phân quyền | Người tạo đơn cố tự duyệt giao dịch thuộc diện cần phê duyệt độc lập. | Hệ thống ngăn/định tuyến theo quy tắc được chốt; có dấu vết người và thời điểm. |
| `TC-E01` | Kiểm thử ngoại lệ dữ liệu lô | Tạo một giao dịch xuất `SP-LO` nhưng bỏ mã lô khi quy trình bắt buộc lô. | Không cho hoàn tất trái quy tắc; thông báo kiểm tra hoặc quy trình sửa đúng được ghi nhận. |
| `TC-I01` | Kiểm thử tích hợp và chống trùng | Hệ thống mô phỏng gửi cùng một `sourceOrderId` hai lần theo cùng hợp đồng giao tiếp. | Không tạo hai đơn nghiệp vụ do gửi lặp; có tham chiếu kết quả và cơ chế kiểm tra/truy vết. |

Không phải mọi bản cài sẵn có màn hình hoặc API với cùng tên. Người thử được phép **cấu hình luồng phù hợp nhưng không thay đổi đầu vào hay kết quả nghiệp vụ cần đo**. Nếu tính năng chỉ đạt nhờ add-on, script hoặc phần sửa mã, ghi rõ loại giải pháp, thời gian xây dựng, chi phí và rủi ro bảo trì. Nếu không thể thử do giới hạn của môi trường demo, đánh dấu **chưa thử**; không diễn giải là “không có tính năng” hoặc “đã đạt”.

### 5.3. Kiểm tra số lượng tồn sau khi chạy tuần tự

Với thứ tự `TC-P01` → `TC-S01` → `TC-W01`, không có giao dịch khác xen vào, tồn cuối kỳ kỳ vọng:

| Kho | Sản phẩm | Lô | Tồn đầu kỳ | Nhập | Xuất | Tồn cuối kỳ |
|---|---|---|---:|---:|---:|---:|
| K1 | `SP-LO` | `LO-A` | 40 | 0 | 15 | **25** |
| K1 | `SP-LO` | `LO-B` | 30 | 0 | 0 | **30** |
| K1 | `SP-LO` | `LO-C` | 0 | 20 | 0 | **20** |
| K1 | `SP-NO` | Không quản lý lô | 0 | 10 | 0 | **10** |
| K2 | `SP-NO` | Không quản lý lô | 60 | 0 | 10 | **50** |

Tổng `SP-LO` toàn pháp nhân = `25 + 30 + 20 = 75` cái; tổng `SP-NO` = `10 + 50 = 60` cái. Nếu **tổng `SP-LO` bằng 75 nhưng `LO-A` còn 40 và `LO-B` chỉ 15**, nghiệp vụ vẫn sai vì đã xuất nhầm lô. Đối soát theo lô, kho và sản phẩm quan trọng hơn việc chỉ khớp tổng trên dashboard.

Số tiền mẫu 2.000.000 và 2.250.000 VND là **giá trị giao dịch trước thuế**, không phải khẳng định về số dư phải trả/phải thu đã bao gồm thuế. Muốn so sánh định khoản hay công nợ, phải dùng chung bảng thuế, sơ đồ tài khoản và quy tắc ghi nhận đã được chuyên gia kế toán phê duyệt. Không suy kết luận tuân thủ pháp lý chỉ từ hai con số.

### 5.4. Dữ liệu lặp lại và phiên chạy độc lập

Mỗi ứng viên bắt đầu từ **cùng trạng thái dữ liệu chuẩn**. Nếu ứng viên A chạy ba lần còn B chạy một lần, số chứng từ và tồn kho có thể khác dù chức năng giống nhau. Dùng bản snapshot/cơ chế nạp lại được hỗ trợ, hoặc lập script làm sạch dữ liệu **trong môi trường lab được phép**, rồi kiểm tra số lượng và tổng đầu kỳ trước mỗi lần chạy.

Không dùng dữ liệu cá nhân hoặc chứng từ sản xuất thực mà chưa có phê duyệt và cơ chế bảo vệ. Kịch bản mẫu có thể sử dụng mã giả; nếu bắt buộc kiểm thử trường hợp thực tế, ẩn danh hoặc giả danh theo yêu cầu bảo mật và giữ quan hệ dữ liệu đủ để kiểm tra.

## 6. Bước 4 – Chuẩn hóa môi trường và nguồn lực thử nghiệm

Một so sánh công bằng cần kiểm soát **các biến đầu vào có ảnh hưởng đến kết quả**, đồng thời ghi nhận các khác biệt tự nhiên của từng phương án. Không cần ép hai sản phẩm thành cùng công nghệ hạ tầng, nhưng không được so thời gian phản hồi của một bản demo ít tài nguyên với một hệ thống chuyên dụng rồi kết luận về năng lực sản phẩm.

| Điều kiện | Cách thống nhất hoặc ghi nhận | Chứng cứ |
|---|---|---|
| Quy mô nghiệp vụ | Cùng pháp nhân, kho, SKU, số lượng, người dùng và quy trình trong baseline. | Tệp dữ liệu mẫu và bản khai cấu hình. |
| Thiết bị và mạng truy cập | Ghi máy trạm, trình duyệt, kết nối, vị trí truy cập và thời gian đo. | Nhật ký thử nghiệm và màn hình đo khi cần. |
| Phân bổ hạ tầng | Ghi vCPU/RAM/dung lượng hoặc gói dịch vụ được cấp; phân biệt dedicated/shared. | Thông số môi trường, hợp đồng hoặc bản khai hosting. |
| Phiên bản và cập nhật | Khóa bản phát hành/commit hoặc ghi lịch thay đổi của SaaS. | Thông tin hệ thống trước/sau từng đợt test. |
| Người dùng và quyền | Áp dụng cùng tình huống phân nhiệm và quyền theo vai trò, ghi khác biệt bắt buộc. | Ma trận quyền được duyệt; kết quả thử đăng nhập và thao tác. |
| Tích hợp | Cùng thông điệp và quy tắc gửi lặp, môi trường mô phỏng được quản lý. | Payload đã ẩn thông tin, log gửi/nhận và bảng ánh xạ. |
| Kế toán và địa phương hóa | Cùng quy tắc nghiệp vụ cần kiểm; ghi chính xác gói địa phương hóa, thuế, UoM và tài khoản. | Tài liệu cấu hình và xác nhận chủ quy trình. |
| Người hướng dẫn/triển khai | Ghi kinh nghiệm, tổng giờ cấu hình và việc thuê chuyên gia cho từng ứng viên. | Nhật ký công việc, phần tùy biến và tổng ngày công. |

Nếu Odoo chạy trên mô hình quản lý bởi nhà cung cấp và ERPNext chạy trên máy chủ tự vận hành, cả hai vẫn có thể là ứng viên hợp lệ. Nhưng phải ghi **trách nhiệm vận hành, sao lưu, nâng cấp, hỗ trợ và chi phí**; kết quả chỉ phản ánh chính hai phương án triển khai đó. Muốn kết luận về hiệu năng ở quy mô lớn cần thử tải độc lập với khối lượng, công suất, mục tiêu và cách đo đã được chấp thuận.

## 7. Bước 5 – Thực thi test case theo cùng một quy trình ghi nhận

### 7.1. Mẫu một phiếu thử nghiệm

Mỗi ca kiểm thử có đủ thông tin để người khác có thể chạy lại:

| Trường | Nội dung cần điền |
|---|---|
| Test ID / phiên bản | `TC-P01 / v1.0`, mã phiên bản yêu cầu và ngày chạy. |
| Ứng viên / bản khai | `OD-01` hoặc `EN-01`, mã manifest cụ thể; release, edition, tiện ích đi kèm. |
| Điều kiện đầu vào | Dữ liệu đã được nạp, quyền vai trò, trạng thái đơn và cấu hình kế toán. |
| Thao tác | Các bước theo luồng mua → nhận → ghi nhận phải trả. |
| Kết quả kỳ vọng | 20 `SP-LO` thuộc `LO-C` nhập K1; giá trị mua chưa thuế 2.000.000 VND; chứng từ liên kết. |
| Kết quả thực tế | Số chứng từ, tồn theo lô, trạng thái, thông báo lỗi và các bút toán được kiểm tra. |
| Phân loại | Đạt / đạt có điều kiện / chưa đạt / chưa thử / không áp dụng có lý do duyệt. |
| Cách đạt | Chức năng gốc, cấu hình, tiện ích, tùy biến hoặc thao tác ngoài hệ thống. |
| Bằng chứng | Ảnh màn hình, số chứng từ giả lập, xuất báo cáo, log, tệp đối soát và người xác nhận. |
| Lỗi/phụ thuộc | Issue ID, tác động nghiệp vụ, điều kiện để thử lại, thời hạn/chủ xử lý. |

Ảnh màn hình giao diện là bằng chứng hữu ích nhưng **không thay thế đối soát dữ liệu**. Khi thử kho phải có tồn theo lô; khi thử kế toán phải có báo cáo/tài khoản liên quan; khi thử phân quyền phải chứng minh người dùng được phép và người dùng không được phép có kết quả khác nhau; khi thử tích hợp phải có dấu vết thông điệp nguồn và chứng từ đích.

### 7.2. Phân biệt kết quả chức năng và cách đạt kết quả

Ví dụ, một bản demo “tạo được phiếu xuất theo lô” có thể thuộc một trong các tình huống:

1. Tính năng đã có theo **cấu hình lõi/edition được báo giá**, người dùng thực hiện đúng vai trò.
2. Cần bật một tùy chọn và thay đổi quy trình với chi phí cấu hình; vẫn phù hợp phạm vi.
3. Cần **add-on** chính thức hoặc bên thứ ba, có phí, điều kiện tương thích và nhà bảo trì riêng.
4. Cần viết mã riêng hoặc thay đổi tích hợp ngoài hệ thống; có chi phí triển khai, kiểm thử hồi quy và bảo trì.
5. Chưa chứng minh được trên cấu hình dự kiến; chỉ có lời trình bày hoặc ảnh từ bản khác.

Các trường hợp trên không thể được trình cùng một nhãn “đạt tiêu chuẩn” nếu mục đích là so sánh **chi phí và rủi ro để vận hành thực tế**. Hãy lưu cả hai thông tin: **mức đáp ứng nghiệp vụ** và **cơ chế cần có để đạt**.

### 7.3. Cách ghi status không gây hiểu nhầm

| Status | Điều kiện được dùng | Hành động tiếp theo |
|---|---|---|
| **Đạt** | Chạy trên cấu hình đã khai báo, đầu vào đúng, đầu ra và kiểm soát được chủ nghiệp vụ xác nhận. | Lưu bằng chứng, ghi điều kiện và phiên bản; kiểm tra hồi quy nếu thay cấu hình. |
| **Đạt có điều kiện** | Chạy được nhưng phải bổ sung cấu hình, add-on, quyền, dữ liệu hoặc thay đổi quy trình chưa nghiệm thu đầy đủ. | Nêu đúng điều kiện, chi phí, chủ phụ trách và ca cần chạy lại. |
| **Chưa đạt** | Đã chạy đúng điều kiện nhưng đầu ra sai, thiếu kiểm soát hoặc lỗi không khắc phục trong phạm vi lab. | Mở issue, xác định tác động, phương án và kiểm thử lại khi đã sửa. |
| **Chưa thử** | Chưa có môi trường, quyền, dữ liệu hoặc thời gian; chưa thu được bằng chứng đủ. | Đưa vào danh sách cần xác minh, không tự chấm là đạt hay thất bại. |
| **Không áp dụng** | Hội đồng đã duyệt loại khỏi phạm vi đánh giá chung. | Lưu lý do, tránh dùng để che điều kiện bắt buộc. |

Nếu nhà cung cấp chứng minh chức năng bằng slide, ghi **“tài liệu giới thiệu, chưa thử”**. Nếu bản triển khai của nhà cung cấp được nâng cấp giữa hai lần kiểm, ghi hai phiên bản và kết quả tương ứng thay vì cập nhật âm thầm kết quả cũ.

## 8. Bước 6 – So sánh theo tiêu chí chung và ghi khác biệt công bằng

### 8.1. Ma trận đối chứng chức năng

Mỗi tiêu chí cần có trọng số hoặc mức quan trọng thống nhất **trước khi xem kết quả từng nhà cung cấp**. Bảng dưới là mẫu để ghi thực nghiệm, không phải nhận định sẵn về khả năng thực tế của Odoo hay ERPNext:

| Test ID | Điều kiện chấp nhận | Odoo – cấu hình `OD-01` | ERPNext – cấu hình `EN-01` | Bằng chứng cần lưu |
|---|---|---|---|---|
| `TC-P01` | Mua 20, nhập đúng `LO-C`, theo dõi chứng từ và giá trị mua. | *Chờ chạy* | *Chờ chạy* | Đơn mua, phiếu nhập, báo cáo phải trả. |
| `TC-S01` | Xuất đúng 15 cái `LO-A`, giá bán chưa thuế 2.250.000 VND. | *Chờ chạy* | *Chờ chạy* | Đơn bán, phiếu xuất, báo cáo phải thu. |
| `TC-W01` | Chuyển 10 `SP-NO`, không thay đổi tổng tồn hai kho. | *Chờ chạy* | *Chờ chạy* | Báo cáo tồn hai kho trước–sau. |
| `TC-A01` | Người không có quyền không thể tự phê duyệt vượt quy tắc. | *Chờ chạy* | *Chờ chạy* | Kết quả hai tài khoản vai trò và lịch sử duyệt. |
| `TC-E01` | Không cho hoàn tất xuất hàng thiếu lô bắt buộc. | *Chờ chạy* | *Chờ chạy* | Thông báo xác thực và trạng thái chứng từ. |
| `TC-I01` | Gửi lặp cùng định danh nguồn không tạo trùng đơn. | *Chờ chạy* | *Chờ chạy* | Log payload, khóa idempotency và chứng từ đích. |

Các cột “chờ chạy” có chủ ý: bài học **không tự tuyên bố** sản phẩm nào đạt hay không đạt nếu chưa có bản cài, cấu hình và kết quả thực nghiệm. Khi triển khai bài lab, điền trạng thái và dẫn chứng cho mỗi bên. Mọi đánh giá về tính năng theo edition hoặc gói triển khai phải dựa trên môi trường và tài liệu của đúng phiên bản.

### 8.2. Đối chứng chi phí và điều kiện triển khai

| Nhóm | Cần so sánh trong cùng phạm vi | Không được bỏ quên |
|---|---|---|
| Quyền và giấy phép | Số người dùng theo vai trò, số đơn vị, phạm vi ứng dụng và điều kiện gói/edition. | Phí phát sinh khi thêm người/pháp nhân và quyền truy cập của tài khoản dịch vụ. |
| Triển khai và cấu hình | Số ngày công để đạt cùng kịch bản; đào tạo, tài liệu, fit–gap, cấu hình kế toán. | Công tùy biến, add-on, tái kiểm thử và duy trì nâng cấp. |
| Tích hợp | API, luồng dữ liệu, chống gửi lặp, giám sát lỗi và hỗ trợ nhà cung cấp. | Phí công cụ kết nối, môi trường tích hợp, công chỉnh sửa khi API thay đổi. |
| Di chuyển | Đối tượng dữ liệu, trích xuất, làm sạch, nạp thử, đối soát, diễn tập cutover. | Công nội bộ của chủ dữ liệu, phí export từ hệ thống cũ, lưu trữ lịch sử. |
| Hạ tầng và môi trường | Production, UAT, đào tạo, sao lưu/khôi phục, lưu trữ, tải kỳ cao điểm. | Chi phí theo kỳ, vùng dữ liệu, năng lực vận hành và giới hạn môi trường dùng thử. |
| Hỗ trợ và thoát hệ thống | Hypercare, hỗ trợ BAU, bảo hành, nâng cấp, truy xuất dữ liệu khi kết thúc. | Mức SLA, giờ hỗ trợ, khả năng chuyển nhà cung cấp và phí xuất dữ liệu. |

Nếu phương án tự vận hành ERPNext không có phí thuê bao phần mềm theo một cách tính nào đó, vẫn phải tính **hạ tầng, cập nhật, giám sát, sao lưu, nhân sự, bảo mật và hỗ trợ**. Nếu phương án Odoo được chào qua đối tác với dịch vụ quản lý, phải xác định phí gì đã bao gồm để tránh cộng trùng. Cả hai đều cần tính TCO theo cùng số năm và khối lượng; không so một demo miễn phí với một hợp đồng sản xuất đầy đủ.

### 8.3. Mẫu chấm điểm sau cổng bắt buộc

Một cách đánh giá dùng trọng số, **chỉ áp dụng cho ứng viên đã vượt các cổng bắt buộc**:

| Tiêu chí | Trọng số minh họa | Cần có bằng chứng |
|---|---:|---|
| Đáp ứng quy trình nghiệp vụ | 30% | Các kịch bản `SC-01`–`SC-04`, xử lý ngoại lệ và xác nhận chủ quy trình. |
| Dữ liệu và tích hợp | 20% | Nạp/đối soát, giữ khóa, API và chống trùng, khả năng xuất dữ liệu. |
| Phân quyền và truy vết | 15% | Các kịch bản chặn thao tác sai quyền và nhật ký kiểm soát. |
| Vận hành, nâng cấp và hỗ trợ | 15% | Backup, khôi phục, tương thích app, SLA, cam kết hỗ trợ theo cấu hình. |
| Tổng chi phí để đạt trạng thái đích | 20% | Giá chuẩn hóa theo số người, hạ tầng, dịch vụ, add-on và vận hành cùng kỳ. |
| **Tổng** | **100%** | |

Với mỗi tiêu chí, nhóm dự án có thể dùng thang 1–5 với mô tả được thống nhất trước. Ví dụ 1 = chưa đáp ứng đáng kể, 3 = đáp ứng có công việc hoặc rủi ro cần xử lý, 5 = đáp ứng được chứng minh trong phạm vi; phân biệt rõ **“chưa thử” với điểm 1**. Điểm tổng chỉ có ý nghĩa khi dữ liệu đủ và hai ứng viên được chấm trên cùng quy tắc. Một ứng viên không vượt điều kiện bắt buộc không thể được “cứu” bằng điểm giá thấp.

## 9. Bước 7 – Lưu bằng chứng và kiểm soát thay đổi giữa các lần thử

Một phòng lab ERP có thể được cấu hình nhiều lần trong vài tuần. Nếu không có quản lý phiên bản kết quả, nhóm dự án sẽ không biết screenshot hoặc nhận xét nào tương ứng với bản cấu hình nào.

### 9.1. Cấu trúc hồ sơ đánh giá nên có

- **Manifest cho từng ứng viên:** bản phát hành/build, edition/gói, hạ tầng, ứng dụng, bản vá, quyền, cấu hình, mốc thời gian.
- **Baseline nghiệp vụ:** yêu cầu, bộ dữ liệu, test case và phiên bản quy tắc đối soát.
- **Nhật ký thao tác:** ngày chạy, người thực hiện, tài khoản vai trò, bước đã làm, cấu hình thay đổi, thời lượng và sự cố.
- **Bằng chứng đầu ra:** ảnh, báo cáo, log API, dữ liệu xuất và bảng đối soát phù hợp chính sách bảo mật.
- **Sổ vấn đề:** mã lỗi, mức ảnh hưởng, nguyên nhân, phương án khắc phục, thời hạn và người chịu trách nhiệm.
- **Bảng chi phí bổ sung:** từng add-on/tùy biến/khả năng vận hành cần có để đạt cùng baseline.
- **Biên bản quyết định:** điều kiện đạt, giới hạn, ngoại lệ và phần phải kiểm thử lại trong dự án triển khai.

Một mã tên chứng cứ có thể dùng thống nhất: `ERP-COMP-001_OD-01_TC-S01_R01_20261215`, trong đó `R01` là lượt chạy thứ nhất. Các thông tin nhận diện và dữ liệu nhạy cảm phải được bảo vệ; không đưa thông tin đăng nhập, token hoặc tệp thực chứa dữ liệu cá nhân vào ảnh công khai.

### 9.2. Phiếu thay đổi mẫu

| Trường | Ví dụ |
|---|---|
| Change ID | `CHG-LAB-006` |
| Ứng viên / ngày | `OD-01` / ngày thực hiện |
| Trước thay đổi | Một quy tắc phân quyền theo manifest v1 |
| Thay đổi | Bổ sung cấu hình yêu cầu người phê duyệt khác người tạo |
| Lý do | `TC-A01` chưa đáp ứng điều kiện chấp nhận |
| Ảnh hưởng | Cần chạy lại `TC-A01` và kiểm tra các luồng duyệt liên quan |
| Chi phí/điều kiện | Công cấu hình, vai trò, phạm vi quyền và cam kết ở edition hiện tại |
| Bằng chứng sau thay đổi | Manifest v2, kết quả `TC-A01` lượt 2 và log duyệt |

Không sửa kết quả lượt chạy thứ nhất thành “đạt” nếu thực tế nó chưa đạt; lưu phiên bản mới và liên kết lịch sử. Khi có chênh lệch giữa hai ứng viên, hãy ghi loại chênh lệch: **thiếu chức năng lõi, cần cấu hình, cần add-on, cần tích hợp, hạn chế quyền/gói, lỗi môi trường hoặc chưa có bằng chứng**. Cách phân loại này trực tiếp hỗ trợ ước lượng chi phí và fit–gap.

## 10. Cách ra quyết định phiên bản và phạm vi sau lab

### 10.1. Ba kết luận có thể có

1. **Chấp nhận ứng viên cho giai đoạn đánh giá/triển khai kế tiếp:** đã vượt các điều kiện bắt buộc trong lab; còn phải UAT đầy đủ, kiểm thử tải, rà soát bảo mật và chốt hợp đồng theo phạm vi dự án.
2. **Chấp nhận có điều kiện:** còn một số vấn đề có kế hoạch đóng rõ ràng, chi phí và thời hạn được phê duyệt; chỉ chuyển bước sau khi chạy lại các kịch bản liên quan.
3. **Chưa đủ căn cứ:** thiếu quyền thử, chưa xác minh tính năng theo edition, môi trường không đại diện, kết quả không đối soát được hoặc thiếu báo giá hỗ trợ/tùy biến; phải mở yêu cầu làm rõ trước khi chốt.

Kết luận “ứng viên phù hợp” phải kèm **mã cấu hình đã thử**. Chỉ dùng tên Odoo hoặc ERPNext mà không có edition, phiên bản và mô hình vận hành là chưa đủ cho hồ sơ lựa chọn.

### 10.2. Bàn giao kết quả lab sang triển khai ERP

| Kết quả lab | Công việc triển khai tiếp theo |
|---|---|
| Manifest và quyền sử dụng | Chốt bản phát hành triển khai, điều khoản license, cấu hình hạ tầng và trách nhiệm cập nhật. |
| Fit–gap và giải pháp bổ sung | Ước lượng cấu hình/tùy biến, kiểm thử hồi quy, kế hoạch chuyển giao và quản lý phiên bản. |
| Quy trình liên phòng ban | Định nghĩa UAT, ma trận người dùng–vai trò, kiểm soát phê duyệt và tiêu chí nghiệm thu. |
| Kết quả dữ liệu | Lập danh mục dữ liệu, ánh xạ, làm sạch, nạp thử, đối soát theo khóa và quản lý ngoại lệ. |
| Kết quả tích hợp | Thiết kế hợp đồng giao tiếp, chống trùng, lỗi/đồng bộ lại, an ninh dịch vụ và giám sát. |
| Kết quả vận hành | Chốt backup, RPO/RTO theo yêu cầu, hypercare, SLA/OLA, đầu mối hỗ trợ và điều kiện chuyển BAU. |
| Kết quả tài chính | Chuyển chi phí bổ sung, đào tạo, hạ tầng, hỗ trợ, rời hệ thống cũ và khả năng thoát ERP tương lai vào TCO. |

Nếu giải pháp được chọn khác phiên bản đã thử hoặc chuyển mô hình triển khai từ tự vận hành sang dịch vụ quản lý, nhóm dự án phải **đánh giá tác động và chạy lại kịch bản chịu ảnh hưởng**. Không mặc định kết quả PoC tự chuyển sang bản phát hành hoặc gói khác.

## 11. Những lỗi thường gặp khi so sánh Odoo và ERPNext

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Ghi “Odoo” mà không nêu Community/Enterprise, phiên bản và gói dịch vụ. | Áp chức năng demo sang edition không có quyền hoặc không được báo giá. | Khóa manifest và xác minh quyền bằng tài liệu/hợp đồng. |
| Gọi ERPNext là edition “Community” theo mẫu của Odoo mà chưa xác minh. | Tạo cấu trúc so sánh sai về sản phẩm và gói dịch vụ. | Ghi release ERPNext/Frappe, app bổ sung, mô hình triển khai và hỗ trợ thực tế. |
| Dùng bản phát triển của một ứng viên, bản được hỗ trợ của ứng viên kia. | Đánh giá sai mức ổn định, công sức bảo trì và khả năng production. | Chọn bản phù hợp mục tiêu và nêu rõ khác biệt được chấp nhận. |
| Một bên có add-on, bên kia dùng lõi mặc định nhưng ghi cùng phạm vi. | Kết luận thiên lệch về chức năng và chi phí. | Chấm công năng cùng yêu cầu, ghi rõ cách đạt và khoản bổ sung. |
| Người dùng, kho, quyền hoặc dữ liệu khác nhau giữa hai bên. | Không đối chiếu được tồn kho, đơn hàng, phân nhiệm và hiệu năng. | Chốt baseline và kiểm tra snapshot trước mỗi lượt chạy. |
| Chỉ xem demo trên màn hình. | Không phát hiện sai định khoản, chênh tồn theo lô hoặc giao dịch tích hợp bị nhân bản. | Kiểm tra báo cáo nguồn–đích, khóa, log và kết quả nghiệp vụ. |
| Bỏ qua tài liệu phát hành và khả năng cập nhật. | Tiện ích không tương thích sau nâng cấp, chi phí duy trì tăng. | Khóa phiên bản, khảo sát hỗ trợ và chạy thử hồi quy. |
| Tính bản tự lưu trữ là “miễn phí hoàn toàn”. | Bỏ quên hạ tầng, vận hành, bảo mật, backup và hỗ trợ. | So sánh TCO cùng kỳ và cùng mức dịch vụ. |
| Gán “không đạt” cho hạng mục chưa được phép thử. | Loại nhầm ứng viên hoặc đưa kết luận thiếu bằng chứng. | Dùng trạng thái chưa thử, ghi nguyên nhân và chủ xác minh. |
| Kết luận từ lab nhỏ là sẵn sàng go-live. | Bỏ qua tải thực, dữ liệu lịch sử, tích hợp thật và người dùng nhiều ca. | Chuyển rủi ro vào kế hoạch UAT, rehearsal, cutover và hypercare. |

## 12. Bài tập áp dụng: chọn cấu hình lab và xác định điều kiện so sánh

Một doanh nghiệp phân phối cần thử ERP cho **một pháp nhân, hai kho**, theo dõi lô bắt buộc, giao dịch mua/bán và phê duyệt độc lập. Doanh nghiệp dự định triển khai chính thức trong thời gian tới và cần biết chi phí để đạt cấu hình ổn định. Nhóm kỹ thuật có hai môi trường trình diễn:

**Ứng viên O:** màn hình giới thiệu ghi “Odoo Enterprise”, nhưng biên bản không ghi phiên bản, gói quyền, mô hình triển khai hoặc danh sách app. Nhân viên demo đã bật một tiện ích kho của bên thứ ba. Chưa có xác nhận tiện ích có trong báo giá.

**Ứng viên E:** giới thiệu “ERPNext” và có mã phiên bản ứng dụng trên giao diện, nhưng chưa ghi phiên bản Frappe Framework và app bổ sung. Demo chạy tự vận hành, trong khi đề xuất thương mại lại là dịch vụ do bên khác quản lý. Chưa có bằng chứng về sao lưu/khôi phục và điều khoản xuất dữ liệu.

Nhóm bán hàng thực hiện thử nghiệm: O có thể tạo đơn bán và xuất hàng theo lô sau khi bật tiện ích; E mới được thử tạo đơn bán, chưa chạy xuất kho theo lô. Người quản lý đề xuất ghi “O đạt, E không đạt” và chọn O vì chi phí trong trang đầu báo giá thấp hơn.

**Yêu cầu:**

1. Liệt kê thông tin phải bổ sung vào manifest của O và E trước khi chốt kết luận.
2. Chỉ ra ít nhất bốn biến phải khóa để chạy so sánh công bằng.
3. Đề xuất trạng thái phù hợp cho `TC-S01` và `TC-E01` của từng ứng viên dựa trên bằng chứng đã nêu, không suy đoán tính năng chưa chạy.
4. Nêu các chi phí/điều kiện cần đưa vào bảng TCO để không bỏ qua tiện ích, hạ tầng và vận hành.
5. Viết một quyết định tạm thời có điều kiện để trình hội đồng dự án.

### Hướng tự đối chiếu

| Nội dung | Đánh giá hợp lý |
|---|---|
| Manifest của O | Cần mã release/build, edition và quyền thực tế, gói dịch vụ, loại lưu trữ, danh sách app, nguồn/phiên bản/giấy phép/chi phí tiện ích kho, cấu hình kế toán/phân quyền. |
| Manifest của E | Cần release ERPNext và Frappe, app/phiên bản, khác biệt self-host với dịch vụ định mua, gói hỗ trợ, thông số môi trường, sao lưu/khôi phục và điều kiện xuất dữ liệu. |
| Biến đầu vào chung | Cùng pháp nhân, kho, SKU/lô, đơn vị, tồn đầu kỳ, vai trò/duyệt, kịch bản bán–xuất, phiên dữ liệu và điều kiện đối soát. |
| `TC-S01` của O | Có **bằng chứng một phần** về chức năng xuất hàng, nhưng mới biết dùng tiện ích chưa định giá; ghi **đạt có điều kiện** nếu kết quả chi tiết và quyền sử dụng được xác minh, còn thiếu thì **chưa đủ bằng chứng/chưa thử đầy đủ**. |
| `TC-S01` của E | **Chưa thử đầy đủ** vì chưa thực hiện xuất kho theo lô; không thể ghi “không đạt”. |
| `TC-E01` của cả hai | **Chưa thử** vì không có bằng chứng kiểm tra ngăn xuất thiếu lô bắt buộc. |
| TCO và điều kiện | Tính license/gói, tiện ích, cấu hình, hạ tầng, backup, quản trị, hỗ trợ, tích hợp và chi phí nâng cấp/thoát dữ liệu trên cùng thời gian phân tích. |

Một quyết định mẫu: **“Chưa chốt chọn O hoặc E. Yêu cầu khóa cấu hình triển khai thực tế của cả hai, báo giá đầy đủ để đạt cùng baseline, chạy `TC-S01`, `TC-E01` và các cổng bắt buộc theo cùng bộ dữ liệu, đối soát bằng chứng và lập biên bản kết quả. Chỉ đưa phương án qua vòng đánh giá cuối khi các điểm chặn đã được xác minh hoặc có quyết định chấp nhận rủi ro đúng thẩm quyền.”**

## 13. Checklist hoàn tất lab và đối chứng

- [ ] Đã ghi đúng **phiên bản/build/commit, edition hoặc mô hình quyền của từng sản phẩm**, Frappe version nếu dùng ERPNext, cùng ngày xác minh chưa?
- [ ] Đã ghi gói dịch vụ, mô hình triển khai, cấu hình hosting, phiên bản app/add-on, tiện ích địa phương hóa và nguồn giấy phép chưa?
- [ ] Đã lấy bằng chứng từ chính môi trường thử và đối chiếu tài liệu phát hành, tương thích và quyền sử dụng của cấu hình dự kiến chưa?
- [ ] Đã xác định cùng yêu cầu nghiệp vụ, cổng bắt buộc, vai trò, dữ liệu, đơn vị tiền, múi giờ, kho và điều kiện kế toán chưa?
- [ ] Đã có bảng số liệu đầu vào và kết quả kỳ vọng đủ để đối soát theo kho, lô, chứng từ và trạng thái chưa?
- [ ] Đã chạy theo cùng trình tự, từ snapshot giống nhau, ghi đầy đủ điều kiện, thay đổi cấu hình và bằng chứng từng test case chưa?
- [ ] Đã phân biệt chức năng lõi, cấu hình, tiện ích trả phí, tùy biến và phần chưa thử hoặc chưa xác minh chưa?
- [ ] Đã kiểm tra phân quyền, truy vết, di chuyển dữ liệu, API gửi lặp, môi trường, backup và xuất dữ liệu trong phạm vi đã chốt chưa?
- [ ] Đã ghi thời gian/công sức thực tế để đạt từng chức năng và chuẩn hóa TCO/hỗ trợ cùng kỳ chưa?
- [ ] Đã xác định vấn đề chặn, điều kiện cần kiểm thử lại, người xử lý, thời hạn và thẩm quyền phê duyệt chưa?
- [ ] Đã bàn giao kết quả cho nhóm fit–gap, tích hợp, dữ liệu, UAT, cutover và hỗ trợ sau triển khai chưa?

**Kết quả cần đạt:** mỗi kết luận về Odoo hoặc ERPNext phải gắn với **một phiên bản, một edition hoặc gói quyền xác định, một mô hình triển khai, một cấu hình tiện ích, một bộ dữ liệu và một tập test case có bằng chứng**. Chỉ khi ghi rõ các điều kiện này, nhóm lựa chọn giải pháp mới so sánh được công năng, công sức bổ sung, rủi ro chuyển đổi và tổng chi phí trên cơ sở công bằng, có khả năng tái kiểm chứng trước khi triển khai ERP.
