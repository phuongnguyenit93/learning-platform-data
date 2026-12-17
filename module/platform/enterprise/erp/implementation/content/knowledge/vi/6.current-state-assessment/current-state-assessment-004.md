# Lập bản đồ hệ thống, tệp ngoài ERP và điểm nhập liệu lặp

## 1. Mục tiêu của hoạt động khảo sát

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp cần biết công việc đang thực sự diễn ra ở đâu trước khi chọn phương án tích hợp, thiết kế quy trình tương lai, phân quyền, di chuyển dữ liệu và kiểm thử liên phòng ban. Một sơ đồ chỉ liệt kê tên các phần mềm thường bỏ sót các tệp Excel, biểu mẫu, email và thao tác nhập lại dữ liệu đang duy trì hoạt động hằng ngày.

**Lập bản đồ hiện trạng (as-is mapping)** là hoạt động ghi nhận có kiểm chứng:

- Hệ thống, ứng dụng, cơ sở dữ liệu và tệp đang tham gia từng quy trình.
- Ai tạo, đọc, sửa, duyệt, chuyển hoặc đối soát dữ liệu; vào thời điểm nào.
- Dữ liệu đi từ nguồn nào đến đích nào, bằng giao diện tự động hay thao tác thủ công.
- Thông tin nào được nhập hoặc biến đổi nhiều lần, vì sao và gây hậu quả gì.
- Bằng chứng nào cho thấy sơ đồ phản ánh vận hành thực tế, kể cả tình huống ngoại lệ.

Kết quả mong đợi là **bản đồ hệ thống và luồng dữ liệu có thể truy vết**, **danh mục tệp ngoài ERP**, **danh sách điểm nhập liệu lặp** và **các vấn đề cần xác minh**. Chúng phục vụ quyết định fit–gap, ưu tiên tích hợp, lựa chọn dữ liệu di chuyển và xác định các kịch bản SIT/UAT; đây chưa phải bản thiết kế hệ thống tương lai.

### Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **System/application inventory** | Danh sách các ứng dụng, phiên bản, chủ sở hữu và vai trò trong nghiệp vụ | ERP cũ, POS, WMS, CRM, hệ thống ngân hàng, BI |
| **Tệp ngoài ERP** | Tệp hoặc biểu mẫu chứa/điều khiển thông tin nghiệp vụ nhưng không nằm trong kho dữ liệu có kiểm soát của ERP | Excel lập đơn, bảng giá, CSV nhập liệu, file đối soát |
| **Shadow IT / shadow process** | Công cụ hoặc quy trình thực tế đang được sử dụng ngoài cơ chế quản trị chính thức | Nhóm tự duy trì bảng mã hàng riêng để chạy công việc |
| **Data flow** | Cách dữ liệu di chuyển hoặc được biến đổi giữa người, ứng dụng và tệp | POS xuất CSV, nhân viên sửa Excel rồi nhập kế toán |
| **Điểm nhập liệu lặp** | Một thông tin nghiệp vụ được ghi lại bằng thao tác nhập tay ở hơn một điểm | Nhập số đơn trong CRM rồi gõ lại vào hệ thống kho |
| **Đối soát** | Kiểm tra tính đầy đủ/đúng đắn giữa các nguồn | So tổng nhập–xuất tồn giữa WMS và sổ kế toán |
| **Nguồn dữ liệu có thẩm quyền** | Nơi được tổ chức công nhận làm căn cứ cho dữ liệu hoặc thuộc tính cụ thể | Mã khách hàng do CRM quản lý; bút toán do hệ thống kế toán kiểm soát |

Không phải mọi bản sao dữ liệu là sai: sao chép tự động cho báo cáo, lưu trữ dự phòng hoặc tích hợp có kiểm soát có thể cần thiết. Cũng không nên loại bỏ kiểm tra độc lập chỉ vì thấy thao tác giống nhau. Mục tiêu là nhận diện **nhập lại không tạo giá trị, gây trễ hoặc tăng rủi ro**, đồng thời giữ các bước phê duyệt và đối soát cần thiết.

## 2. Xác định phạm vi và đơn vị khảo sát

Trước khi phỏng vấn, cần thống nhất phạm vi theo **pháp nhân, đơn vị, địa điểm/kho, quy trình, loại giao dịch, kỳ dữ liệu, hệ thống và nhóm người dùng**. Phạm vi quá rộng dễ khiến nhóm dự án chỉ tạo danh sách chung chung; quá hẹp dễ bỏ sót điểm giao giữa các phòng ban.

Những luồng ERP thường cần ưu tiên:

1. **Bán hàng đến thu tiền (order-to-cash):** báo giá, nhận đơn, giữ tồn, xuất kho, giao hàng, hóa đơn, công nợ, thu tiền và hoàn trả.
2. **Mua hàng đến thanh toán (procure-to-pay):** yêu cầu mua, duyệt, đặt hàng, nhận hàng, hóa đơn nhà cung cấp, đối chiếu và thanh toán.
3. **Kho đến kế toán:** nhập–xuất–chuyển, kiểm kê, định giá, tính giá vốn và đối soát số dư.
4. **Kế toán đến báo cáo:** bút toán nguồn, sổ cái, khóa sổ, báo cáo tài chính và báo cáo quản trị.
5. **Dữ liệu chủ và kiểm soát:** tạo/sửa mã hàng, khách hàng, nhà cung cấp, đơn vị tính, tài khoản; phân quyền và phê duyệt ngoại lệ.

Với mỗi luồng cần có một điểm bắt đầu và kết thúc cụ thể. Ví dụ: “Từ khi khách xác nhận đơn đến khi hóa đơn được ghi vào công nợ”, thay vì “khảo sát bộ phận bán hàng”.

**Đơn vị quan sát** nên là giao dịch và bước xử lý có mã hoặc dấu thời gian. Phỏng vấn ai đã thao tác, xem một giao dịch đi qua những ứng dụng/tệp nào và kiểm tra bản ghi thực tế. Một phòng ban có thể nêu quy trình theo tài liệu, trong khi giao dịch thật lại đi qua bảng tính riêng.

## 3. Thu thập thông tin có căn cứ

### 3.1. Những bên cần tham gia

| Nhóm | Kiến thức cần lấy | Ví dụ câu hỏi |
|---|---|---|
| Chủ quy trình bán hàng, mua hàng, kho, kế toán | Quy tắc, ngoại lệ, chỉ tiêu, điểm phê duyệt | “Ai chịu trách nhiệm nếu trạng thái đơn ở hai hệ thống khác nhau?” |
| Người trực tiếp thao tác | Bước nhập tay, file dùng hằng ngày, cách sửa lỗi | “Hãy cho xem đơn gần nhất bị nhập lại hoặc trả về.” |
| CNTT/kiến trúc/tích hợp | Ứng dụng, API, job, môi trường, log, phụ thuộc | “Luồng này chạy theo lịch hay theo sự kiện? Lỗi được cảnh báo cho ai?” |
| Chủ dữ liệu và BI/báo cáo | Nguồn chính, quy tắc hợp nhất, chất lượng dữ liệu | “Chỉ số tồn bán được lấy từ đâu, tại thời điểm nào?” |
| Bảo mật/kiểm soát nội bộ | Quyền truy cập, dữ liệu nhạy cảm, trách nhiệm kiểm tra | “Ai có thể đổi file đầu vào trước khi nhập?” |
| Nhà cung cấp/đối tác vận hành hệ thống cũ | Điểm giao diện, bảng dữ liệu, giới hạn trích xuất | “Có thể lấy lịch sử và dữ liệu còn mở theo định dạng nào?” |

Không để một bộ phận độc quyền xác định luồng xuyên phòng ban. Điểm bàn giao phải được **cả bên gửi và bên nhận** xác nhận.

### 3.2. Bốn nguồn bằng chứng nên kết hợp

- **Quan sát trực tiếp:** đi theo một giao dịch mẫu, ghi màn hình/hệ thống/tệp và thời điểm, nhưng tránh thu thập dữ liệu cá nhân không cần thiết.
- **Nhật ký và dữ liệu:** log API, lịch job, dấu thời gian thao tác, lịch sửa tệp, số đơn bị chỉnh và mẫu chênh lệch.
- **Tài liệu hiện hành:** SOP, biểu mẫu, hướng dẫn làm việc, ma trận quyền, sơ đồ tích hợp, hợp đồng dữ liệu.
- **Phỏng vấn nhiều vai trò:** người tạo, người duyệt, người nhận, người đối soát và người xử lý sự cố.

Một câu trả lời “hệ thống tự đồng bộ” chưa đủ. Phải xác nhận đồng bộ theo lịch hay ngay sau sự kiện, chiều dữ liệu, trường được truyền, số lần thử lại, cơ chế phát hiện lỗi và bước con người phải thực hiện khi đồng bộ thất bại.

### 3.3. Ghi rõ trạng thái xác minh

Mỗi thông tin có thể mang nhãn:

- **Đã xác minh:** có giao dịch/log/tệp mẫu và ít nhất người sở hữu luồng xác nhận.
- **Có bằng chứng một phần:** quan sát được một số bước nhưng thiếu dữ liệu hoặc chưa có xác nhận từ bên nhận.
- **Giả định cần kiểm tra:** mới là lời kể hoặc suy luận.
- **Không áp dụng trong phạm vi:** có căn cứ rõ vì sao loại trừ.

Không biến một lời kể thành dữ kiện đo lường. Nếu thiếu log, ghi “chưa có baseline tin cậy” cùng đầu việc bổ sung thu thập.

## 4. Lập danh mục hệ thống và ứng dụng hiện trạng

**System inventory** phải mô tả chức năng và ranh giới của từng hệ thống, thay vì chỉ liệt kê tên sản phẩm. Cần tạo một bản ghi cho mỗi ứng dụng hoặc thành phần có vòng đời quản trị riêng.

### Mẫu danh mục

| Trường | Ý nghĩa |
|---|---|
| System ID, tên, phiên bản | Định danh ổn định; nhận biết thành phần cũ/mới hoặc phiên bản khác nhau |
| Đơn vị sử dụng và chủ nghiệp vụ | Ai dùng, ai chịu trách nhiệm kết quả dữ liệu |
| Chủ kỹ thuật và đơn vị vận hành | Ai có quyền thay đổi, truy cập log, xử lý sự cố |
| Chức năng và quy trình | Những bước nào trong luồng nghiệp vụ được xử lý |
| Loại dữ liệu lưu và nguồn có thẩm quyền | Khách hàng, hàng hóa, giá, tồn, đơn, công nợ; nguồn nào được tin cậy |
| Môi trường, hạ tầng và nhà cung cấp | SaaS/on-premise, production/test, vùng vận hành nếu liên quan |
| Tích hợp vào/ra | Giao diện, file, API, lịch, hệ thống gửi/nhận, số lượng giao dịch |
| Phương thức truy cập và vai trò | Tài khoản cá nhân, quyền quản trị, quyền xuất/sửa |
| Cơ chế sao lưu, lưu vết và hỗ trợ | Backup, audit log, giám sát, đầu mối khôi phục |
| Tình trạng vòng đời | Đang vận hành, thay thế, duy trì song song, chuẩn bị ngừng |
| Mức độ quan trọng và bằng chứng | Nếu gián đoạn gây hậu quả gì; nguồn xác minh bản ghi |

Ví dụ minh họa cho doanh nghiệp phân phối:

| ID | Hệ thống | Vai trò chính | Nhận/gửi dữ liệu | Chủ nghiệp vụ |
|---|---|---|---|---|
| SYS-01 | CRM/ứng dụng nhận đơn | Lưu khách hàng tiềm năng, đơn bán | Nhận đơn từ kênh bán; xuất đơn sang bảng điều phối | Bán hàng |
| SYS-02 | WMS | Xác nhận tồn vị trí, phiếu xuất, kiểm kê | Nhận danh sách đơn; xuất kết quả xuất kho | Quản lý kho |
| SYS-03 | Phần mềm kế toán cũ | Hóa đơn, sổ cái, công nợ | Nhận chứng từ từ tệp; cung cấp báo cáo | Kế toán trưởng |
| SYS-04 | BI | Báo cáo vận hành | Đọc bảng CSV/tệp tổng hợp | Trưởng phân tích dữ liệu |
| SYS-05 | Kho tệp dùng chung | Lưu file Excel điều phối, đối soát và bảng giá | Người dùng tạo/sửa/xuất tệp | Từng chủ quy trình |

SYS-05 là một nơi lưu tệp chứ không thay thế việc liệt kê **từng tệp/bộ tệp nghiệp vụ quan trọng** ở danh mục riêng. Một hệ thống có thể vừa là đích ghi dữ liệu, vừa là nguồn phát sự kiện; cần ghi rõ từng luồng.

## 5. Không bỏ sót các tệp ngoài ERP

Những tệp đáng khảo sát thường nằm ở máy người dùng, thư mục chia sẻ, email đính kèm, nền tảng cộng tác, kho lưu trữ đám mây hoặc trong lịch chạy tự động. Có thể gồm Excel nhiều sheet và công thức, CSV nhập liệu, template tải lên ứng dụng, Access, bản xuất từ POS/WMS, bảng đối soát ngân hàng và tệp phục vụ báo cáo.

### 5.1. Phân loại theo vai trò nghiệp vụ

| Loại tệp | Công dụng | Rủi ro thường gặp |
|---|---|---|
| **Nhập liệu nguồn** | Nhập đơn, giá, mã hàng, đề nghị mua | Thiếu xác thực trường, bản ghi trùng, sửa không có log |
| **Tệp trung chuyển/import** | Chuyển CSV giữa hai hệ thống | Sai mapping, chậm cập nhật, nhập trùng, không phát hiện dòng lỗi |
| **Tệp tính toán** | Phân bổ chi phí, chiết khấu, định mức | Công thức bị thay, thiếu kiểm thử, phụ thuộc một người |
| **Tệp phê duyệt** | Ghi điều kiện, ký duyệt thủ công | Khó xác định bản mới nhất và quyền phê duyệt thật |
| **Tệp đối soát** | So dữ liệu nguồn–đích, ghi sai lệch | Báo cáo đối soát bị sửa, chênh lệch không được đóng |
| **Tệp báo cáo** | Tổng hợp KPI, dashboard đầu vào | Mỗi phòng tính khác nhau, dữ liệu chậm |
| **Tệp sao lưu/ngoại lệ** | Khôi phục hoặc xử lý giao dịch đặc biệt | Dữ liệu nhạy cảm tồn lưu quá lâu, không có chủ sở hữu |

Tệp có macro/script, công thức ẩn, truy vấn Power Query hoặc liên kết ngoài phải được đánh dấu riêng. Một file nhìn như bảng báo cáo có thể thực tế đang **tạo dữ liệu quyết định giá, số lượng xuất hoặc bút toán**.

### 5.2. Mẫu đăng ký tệp ngoài ERP

| Trường | Cần ghi |
|---|---|
| File ID và tên mẫu | Ví dụ FILE-07: DonBan_DieuPhoi.xlsx |
| Vị trí lưu | Thư mục/không gian công việc được phép mô tả; không ghi đường dẫn chứa bí mật nếu không cần |
| Chủ nghiệp vụ, người sửa và người duyệt | Trách nhiệm khi tệp sai hoặc mất |
| Nguồn dữ liệu và nơi nhận | Xuất từ CRM, sửa trong Excel, nhập vào WMS |
| Cấu trúc quan trọng | Tên sheet, cột khóa, mã chứng từ, đơn vị tính, công thức, macro |
| Lịch sử và tần suất | Tạo mỗi ngày/tuần, giờ chốt, cách đặt phiên bản |
| Sản lượng | Dòng/tệp, số tệp/ngày, số người sửa |
| Kiểm soát và quyền | Ai được chỉnh, có kiểm tra dữ liệu, nhật ký và quy tắc phê duyệt không |
| Phụ thuộc liên quan | Job, macro, hệ thống nhập, báo cáo, bước bàn giao |
| Bằng chứng và mức tin cậy | Tệp mẫu đã khử dữ liệu nhạy cảm, log, người xác nhận |
| Xử lý dự kiến | Giữ có kiểm soát, thay bằng ERP, tích hợp, lưu trữ hoặc cần khảo sát thêm |

**Ví dụ:** File FILE-07 được tạo hai lần/ngày bằng cách xuất danh sách đơn từ CRM. Nhân viên bổ sung mã kho và chỉnh định dạng rồi nhập vào WMS. Khi cần sửa đơn, họ mở lại tệp cũ để thay đổi. Đây là một **khâu biến đổi dữ liệu và có thể là điểm nhập liệu lặp**, không nên kết luận chỉ vì thấy tệp tồn tại rằng phải xóa ngay tệp đó.

### 5.3. Cách tìm các tệp “ẩn” trong quy trình thực

Hỏi người dùng ba tình huống cụ thể:

1. Khi hệ thống báo cáo không khớp, mọi người mở tệp nào để kiểm tra “con số đúng”?
2. Khi một đơn phải xử lý gấp hoặc hệ thống chính lỗi, họ dùng mẫu/tệp nào để công việc tiếp tục?
3. Nếu người phụ trách nghỉ một tuần, có bước nào dừng lại vì chỉ họ biết công thức, mật khẩu tệp hoặc macro không?

Cần kiểm tra **bản tệp đang sử dụng thực tế**, không chỉ mẫu tệp trong SOP. Các trường hợp ngoại lệ có thể dùng phiên bản khác, sheet ẩn hoặc bước nhập thủ công bổ sung.

## 6. Vẽ bản đồ hệ thống và luồng dữ liệu nhiều lớp

Một bản đồ hiện trạng hữu ích thường gồm ba lớp bổ sung:

1. **Bản đồ ngữ cảnh hệ thống:** những hệ thống/tệp nào tồn tại và kết nối theo chiều nào.
2. **Sơ đồ quy trình có vai trò (swimlane):** ai thực hiện từng bước, phê duyệt, nhập lại và xử lý ngoại lệ.
3. **Ma trận giao diện/luồng dữ liệu:** mô tả kỹ thuật và kiểm soát tại từng điểm chuyển dữ liệu.

Chỉ dùng một hình tổng quan thường không thể hiện đủ các chi tiết như lịch cập nhật, số liệu đối soát, bản ghi bị từ chối hoặc bước nhập lại.

### 6.1. Bản đồ ngữ cảnh as-is

~~~mermaid
flowchart LR
    KH[Khách hàng / kênh bán] --> CRM[CRM - nhận đơn]
    CRM -->|Xuất CSV 2 lần/ngày| EXCEL[Excel điều phối đơn]
    EXCEL -->|Nhân viên nhập/import| WMS[WMS - kho]
    WMS -->|Báo cáo xuất kho| FILE2[Excel đối soát xuất kho]
    CRM -->|Báo cáo đơn| FILE2
    FILE2 -->|Kế toán nhập chứng từ| ACC[Phần mềm kế toán cũ]
    ACC -->|Xuất số liệu| BI[BI / báo cáo]
~~~

Sơ đồ trên là **ví dụ giả định**, không phải kiến trúc ERP khuyến nghị. Khi khảo sát thật, cần phân biệt:

- **Đường truyền tự động** (API, message queue, ETL, job) với **xuất/nhập file** và **gõ tay**.
- **Dữ liệu được sao chép** với **dữ liệu được biến đổi hoặc xác nhận**.
- **Luồng chính** với **luồng ngoại lệ**, chẳng hạn trả hàng hoặc sửa đơn sau khi kho đã xuất.
- **Chiều dữ liệu** và **thời điểm** cập nhật; hai mũi tên ngược chiều không đảm bảo có đồng bộ hai chiều đáng tin cậy.

### 6.2. Lập bảng giao dịch theo bước và vai trò

| Bước | Vai trò | Thao tác và hệ thống/tệp | Đầu vào → đầu ra | Vấn đề cần kiểm tra |
|---|---|---|---|---|
| 1 | Bán hàng | Xác nhận đơn trong CRM | Đơn đã xác nhận | Thông tin tồn có phải tồn bán được không? |
| 2 | Điều phối | Xuất CSV, sửa Excel | CRM → FILE-07 | Có sửa mã/đơn vị tính, bản nào là bản mới? |
| 3 | Kho | Nhập tệp vào WMS | FILE-07 → lệnh soạn hàng | Có dòng lỗi, đơn trùng hoặc thiếu không? |
| 4 | Kho | Xác nhận xuất hàng | WMS → kết quả xuất | Có gửi trạng thái về CRM không? |
| 5 | Kế toán | Nhập chứng từ từ báo cáo | FILE-09 → phần mềm kế toán | Cùng số tiền/đơn có phải nhập lại không? |
| 6 | Kiểm soát | Đối chiếu các nguồn | CRM/WMS/kế toán → file đối soát | Chênh lệch được phân loại và đóng thế nào? |

Một điểm nhập liệu lặp có thể xuất hiện ở **bước 3** nếu nhân viên thực sự gõ lại từng dòng thay vì import có kiểm soát, hoặc ở **bước 5** khi kế toán phải nhập lại số đơn, khách hàng và giá trị vốn đã có ở bước 1. Cần quan sát thực tế trước khi gắn nhãn.

### 6.3. Ma trận luồng dữ liệu (interface matrix)

| Flow ID | Nguồn → đích | Đối tượng dữ liệu | Cách chuyển | Tần suất/độ trễ | Kiểm soát hiện tại | Chủ xử lý lỗi |
|---|---|---|---|---|---|---|
| IF-01 | CRM → Excel | Đơn đã xác nhận | Xuất CSV và copy thủ công | 09:00, 15:00 | Đếm số dòng bằng tay | Điều phối bán hàng |
| IF-02 | Excel → WMS | Lệnh soạn hàng | Import có chỉnh file | Sau mỗi lần xuất CSV | Thông báo dòng bị từ chối | Quản lý kho |
| IF-03 | WMS → file đối soát | Phiếu xuất | Xuất XLSX | Cuối ngày | So tổng số phiếu | Kho + kế toán |
| IF-04 | File đối soát → kế toán | Hóa đơn/bút toán | Nhập tay | Ngày làm việc kế tiếp | Kiểm tra mẫu chứng từ | Kế toán trưởng |

Các dòng này là ví dụ. Trong dự án thật, bổ sung **định danh giao dịch, định dạng/schema, trường khóa, đơn vị tính, điều kiện nghiệp vụ, cơ chế retry, xử lý trùng, lịch giám sát, số liệu đối soát, quyền truy cập và tài liệu kỹ thuật**.

## 7. Xác định điểm nhập liệu lặp một cách chính xác

Nhập liệu lặp xảy ra khi **cùng một sự kiện hoặc thuộc tính nghiệp vụ** phải được người dùng nhập tay lại ở hệ thống/tệp khác, thay vì được chuyển giao hoặc sử dụng lại từ nguồn có kiểm soát.

### Các dạng phổ biến

| Dạng | Ví dụ | Rủi ro |
|---|---|---|
| Gõ lại toàn bộ chứng từ | Tạo đơn ở CRM, gõ lại đơn trong WMS | Sai mã, thiếu dòng, chậm xử lý |
| Gõ lại một số trường | Nhập lại khách hàng, kho hoặc mã thuế trên file kế toán | Khác biệt dữ liệu chủ, khó đối soát |
| Copy/paste có biến đổi | Copy đơn vào Excel, sửa mã hàng để import | Sai mapping, thiếu kiểm soát công thức |
| Duy trì song song danh mục | Mã hàng trong ERP cũ, WMS và bảng Excel riêng | Một mã có nhiều tên, đơn vị tính hoặc trạng thái |
| Nhập lại sau lỗi tích hợp | API thất bại, nhân viên nhập chứng từ bằng tay | Ghi trùng nếu API tự chạy lại |
| Nhập lại báo cáo | Tải nhiều báo cáo rồi tự tổng hợp số liệu quản trị | Trễ thông tin, công thức thiếu nhất quán |

**Cần phân biệt với các bước có mục đích khác nhau:**

- Người quản lý **duyệt** đơn đã nhập không phải “nhập lại” nếu chỉ xác nhận hoặc bổ sung quyết định được phân quyền.
- Nhân viên **đối soát** số liệu giữa hai hệ thống là kiểm soát cần thiết, dù có thể tự động hóa bước đối chiếu.
- Ghi nhận một **sự kiện mới** (ví dụ hàng thực xuất khác đơn đặt) không phải nhập trùng nếu đó là dữ kiện nghiệp vụ khác và được liên kết đúng.
- Tạo bản sao **đọc để báo cáo** từ hệ thống nguồn không phải nhập tay lặp, nhưng vẫn có rủi ro dữ liệu trễ và sai định nghĩa.

### 7.1. Cách xác minh một điểm nhập liệu lặp

Với mỗi nghi vấn, làm lần lượt:

1. Chọn một giao dịch mẫu, ghi mã chứng từ và phiên bản dữ liệu đã được phép sử dụng.
2. Xác định những trường cụ thể được nhập lại: số đơn, mã khách, dòng hàng, số lượng, giá, thuế, kho.
3. Quan sát thao tác thực sự: gõ lại, copy/paste, sửa file, nhập từ tệp hay dữ liệu tự sinh?
4. Ghi thời điểm và lý do: hệ thống không kết nối, dữ liệu nguồn chưa đủ, quy định xác nhận, xử lý ngoại lệ?
5. So sánh giá trị giữa các nơi; tìm sai lệch, thời gian trễ và cơ chế sửa khi dữ liệu thay đổi.
6. Xác định chủ dữ liệu và chủ bước nhập; đề xuất hướng xử lý **chưa vội chọn công cụ**.

Mẫu ghi vấn đề:

| Trường | Giá trị giả định |
|---|---|
| Issue ID | DUP-03 |
| Giao dịch/thuộc tính | Đơn bán: số đơn, mã khách, dòng hàng, số lượng |
| Nơi tạo dữ liệu | CRM, khi nhân viên bán hàng xác nhận đơn |
| Điểm nhập lại | Excel điều phối và màn hình WMS đối với đơn import lỗi |
| Tần suất | Khoảng 40% trong mẫu khảo sát (cần xác nhận lại bằng log) |
| Thời gian làm lại | Trung bình 75 giây/đơn theo mẫu đo |
| Nguyên nhân nghi vấn | Thiếu trường quy đổi mã hàng khi import; cần kiểm tra mapping |
| Hệ quả | Chậm xử lý và nguy cơ chênh số lượng/khách hàng |
| Chủ xác nhận | Trưởng điều phối, quản lý kho và CNTT tích hợp |
| Bằng chứng | Mã giao dịch mẫu, log nhập file, quan sát thời gian |
| Trạng thái | Giả thuyết đã có bằng chứng một phần; chờ xác minh nguyên nhân |

### 7.2. Đo khối lượng và thời gian thao tác lặp

Mục tiêu không phải phóng đại lợi ích tự động hóa, mà là lập **baseline minh bạch**:

**Số giao dịch nhập lại = Tổng giao dịch hợp lệ × Tỷ lệ phải nhập lại.**

**Thời gian nhập lại = Số giao dịch nhập lại × Thời gian nhập lại trung bình.**

**Tỷ lệ sai sót = Số giao dịch sai theo định nghĩa đã thống nhất / Tổng giao dịch cùng phạm vi × 100%.**

Ví dụ giả định cho **một tuần**:

- Tổng số đơn hợp lệ: **1.200 đơn**.
- Có **40% đơn** phải nhập lại một số trường, tức **480 đơn**.
- Mỗi lần nhập lại mất trung bình **75 giây** (chỉ tính thao tác nhập).
- Có **36 đơn** phát sinh sai sót cần sửa, mỗi lần sửa tốn trung bình **6 phút** (thời gian sửa tách khỏi thời gian nhập).

Tính toán:

- Thời gian nhập lại: 480 × 75 = **36.000 giây = 600 phút = 10 giờ/tuần**.
- Tỷ lệ đơn lỗi: 36 / 1.200 × 100% = **3%**.
- Thời gian sửa lỗi: 36 × 6 = **216 phút = 3 giờ 36 phút/tuần**.
- Tổng thời gian của **hai nhóm công việc đo riêng**: **13 giờ 36 phút/tuần**.

Đây là **khối lượng công việc hiện tại theo giả định**, không phải số giờ chắc chắn tiết kiệm được khi triển khai ERP. Cần loại trừ các khoảng thời gian đếm trùng; kiểm tra liệu sai sót có thực sự do nhập lại hay từ nguyên nhân khác; tính thêm chi phí tích hợp, đào tạo, giám sát lỗi và xử lý ngoại lệ trước khi lập business case.

Với các thao tác không đồng đều, nên đo mẫu có đủ ca bình thường, trường hợp lỗi và mùa cao điểm; lưu trung vị hoặc P90 bên cạnh trung bình để không bỏ sót các giao dịch quá chậm.

## 8. Xác định nguồn dữ liệu có thẩm quyền và vòng đời thông tin

Nếu không có nguyên tắc sở hữu dữ liệu, việc kết nối ERP với các hệ thống khác chỉ có thể **đồng bộ lỗi nhanh hơn**. Cần lập ma trận dữ liệu theo từng đối tượng hoặc **từng thuộc tính**; một đối tượng có thể có nhiều hệ thống có thẩm quyền tùy giai đoạn.

| Đối tượng/thuộc tính | Nơi tạo hoặc phê duyệt | Nguồn có thẩm quyền theo giả định | Hệ thống nhận | Kiểm soát cần có |
|---|---|---|---|---|
| Hồ sơ liên hệ khách hàng | Bán hàng | CRM | ERP, BI | Mã khách duy nhất, quyền sửa thông tin nhạy cảm |
| Điều kiện thanh toán của khách | Tài chính xét duyệt | ERP/kế toán | CRM | Quy tắc đồng bộ, lịch sử phê duyệt |
| Mã hàng và đơn vị tính chuẩn | Chủ dữ liệu hàng hóa | Danh mục chuẩn do doanh nghiệp quản lý | CRM, WMS, ERP | Phát hiện trùng mã, quy đổi UoM, trạng thái hiệu lực |
| Số lượng thực xuất | Kho xác nhận | WMS | ERP, CRM | Mã phiếu, thời gian, chống trùng, đối soát |
| Bút toán kế toán chính thức | Kế toán | Hệ thống sổ cái | ERP module khác, BI | Kỳ kế toán, chứng từ nguồn, quyền duyệt |
| Trạng thái giao hàng đối tác vận chuyển | Đối tác cập nhật | Hệ thống vận chuyển theo thỏa thuận | CRM/ERP | Dấu thời gian và quy tắc xử lý thiếu sự kiện |

Bảng là **minh họa cách phân quyền dữ liệu**, không áp đặt rằng CRM hoặc WMS luôn là nguồn chính trong mọi mô hình ERP.

Nên xác định:

- **Khóa nghiệp vụ** và **khóa hệ thống**: số đơn, mã hàng, ID khách, ID phiếu; quy tắc ánh xạ và không tái sử dụng sai.
- **Thời điểm hiệu lực**: giá mới áp dụng từ khi nào; thay đổi mã hoặc thuế có được ghi đè lịch sử không?
- **Quy tắc tạo–sửa–ngừng dùng** dữ liệu chủ và việc lan truyền thay đổi.
- **Xử lý xung đột**: nếu hai nguồn cùng sửa một trường, ai có quyền thắng và ai phê duyệt?
- **Cách phát hiện/khắc phục sai lệch**: báo cáo đối soát, người nhận cảnh báo và thời hạn xử lý.
- **Quyền truy cập và lưu trữ**: ai xem/sửa/xuất dữ liệu, vòng đời lưu tệp, bảo vệ bản sao.

### Theo vết một trường dữ liệu quan trọng

Ví dụ trường **mã hàng**: người quản lý danh mục tạo mã chuẩn → CRM dùng để bán → Excel điều phối ánh xạ mã → WMS dùng để chọn vị trí hàng → phiếu xuất ghi vào phần mềm kế toán. Nếu Excel dùng mã khác, số lượng có thể vẫn khớp tổng nhưng **giá vốn hoặc tồn theo SKU** bị sai.

Do đó cần theo vết **cùng mã định danh và đơn vị tính trên tất cả điểm bàn giao**, không chỉ vẽ đường nối ứng dụng.

## 9. Phân tích nguyên nhân gốc của việc nhập lại

Mỗi điểm nhập lại cần phân biệt **triệu chứng – nguyên nhân giả thuyết – bằng chứng – giải pháp khả thi**. Không mặc định nguyên nhân luôn là “ERP cũ”.

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách xác minh | Hướng xử lý xem xét |
|---|---|---|---|
| CRM và kho có cùng đơn nhưng nhập lại | Không có giao diện; hoặc giao diện thiếu trường bắt buộc | Xem API spec, file mapping, log lỗi | Tích hợp hoặc sửa quy trình nhập |
| Kế toán gõ lại số chứng từ từ báo cáo | Giao dịch kho không tạo chứng từ kế toán theo chính sách | Theo vết một nghiệp vụ, kiểm tra chính sách hạch toán | Thiết kế quy tắc ghi nhận phù hợp và kiểm soát |
| Nhân viên dùng Excel đổi mã hàng | Danh mục nguồn không chuẩn hoặc đơn vị tính không thống nhất | So mẫu mã, quy tắc quy đổi, giao dịch lỗi | Làm sạch dữ liệu chủ và thống nhất chủ sở hữu |
| Mỗi phòng có một bảng doanh thu | Định nghĩa KPI/kỳ số liệu khác nhau | Đối chiếu công thức, dữ liệu nguồn, thời điểm chốt | Từ điển KPI, báo cáo chuẩn, truy vết dữ liệu |
| Nhập tay sau lỗi API | Không rõ trạng thái giao dịch và cơ chế retry | Kiểm tra log, mã idempotency, xử lý timeout | Giám sát, hàng đợi, gửi lại an toàn, hướng dẫn ngoại lệ |
| Người quản lý yêu cầu ký trên Excel | Luồng phê duyệt chưa có hoặc chưa đáp ứng yêu cầu kiểm soát | Xem chính sách và mẫu phê duyệt | Thiết kế workflow, quyền, audit trail |

Đề xuất chỉ nên đưa vào danh sách yêu cầu khi đã làm rõ **bằng chứng, tần suất, ảnh hưởng và chủ nghiệp vụ**. Một số bước nhập tay có thể được thay bằng cấu hình ERP, một số cần middleware hoặc API; một số thực chất cần **chuẩn hóa dữ liệu, quy trình hoặc phân quyền**, không cần xây chức năng mới.

## 10. Ưu tiên vấn đề và xác định phạm vi xử lý

Không phải tất cả tệp và điểm nhập liệu lặp cần thay ngay ở giai đoạn đầu. Đánh giá từng trường hợp theo:

1. **Ảnh hưởng nghiệp vụ:** công việc bị chậm, chi phí xử lý, trải nghiệm khách hàng, chất lượng quyết định.
2. **Rủi ro dữ liệu và kiểm soát:** sai số dư, sai tồn, quyền duyệt, dữ liệu cá nhân hoặc giao dịch trọng yếu.
3. **Tần suất và độ lan rộng:** bao nhiêu giao dịch/địa điểm/người dùng bị ảnh hưởng.
4. **Tính phụ thuộc:** cổng go-live, tích hợp bắt buộc, migration, đối soát, báo cáo quản trị.
5. **Khả năng xử lý và chi phí:** làm sạch dữ liệu, thay đổi quy trình, cấu hình ERP, tích hợp hoặc hỗ trợ tạm thời.

Mẫu sổ đăng ký vấn đề:

| ID | Quan sát | Ảnh hưởng | Bằng chứng | Chủ sở hữu | Mức ưu tiên | Hành động tiếp theo |
|---|---|---|---|---|---|---|
| DUP-03 | Nhập lại đơn CRM vào WMS khi import lỗi | Tốn giờ, rủi ro đơn thiếu/trùng | Quan sát và log mẫu, chưa đủ baseline | Trưởng điều phối | Cao, cần đo bổ sung | Phân tích mapping và lỗi nhập |
| FILE-11 | File Excel tính giá vốn ngoài hệ thống kế toán | Có thể lệch giá trị sổ | Công thức chưa xác minh | Kế toán trưởng | Rất cao | Kiểm tra công thức, đối chiếu sổ |
| REP-02 | Hai báo cáo doanh số dùng kỳ chốt khác nhau | KPI khó so sánh | Hai báo cáo tháng gần nhất | Chủ báo cáo | Trung bình | Thống nhất định nghĩa và lịch chốt |
| FILE-19 | File nháp trình bày kết quả họp | Ít ảnh hưởng giao dịch lõi | Không tạo dữ liệu nguồn | Chủ dự án | Thấp | Giữ theo quản trị tài liệu |

Đừng đánh dấu một vấn đề là “đã giải quyết” chỉ vì đã đăng ký yêu cầu tích hợp. Cần có **tiêu chí kiểm chứng kết quả sau triển khai**, ví dụ tỉ lệ đơn nhập lại giảm, dòng dữ liệu lỗi được giám sát, sai lệch tồn được đối soát.

### Giữ bước kiểm soát nhưng giảm thao tác dư thừa

Một quy trình có hai người rà soát thanh toán có thể là yêu cầu phân tách nhiệm vụ. Thiết kế mới nên giữ quyền duyệt độc lập và nhật ký, đồng thời cho phép cả hai sử dụng **cùng hồ sơ giao dịch đã được nhập một lần**. Xóa bỏ kiểm soát để giảm số lần nhấn phím là đánh đổi sai.

## 11. Tình huống minh họa: bản đồ hiện trạng luồng đơn–kho–kế toán

**Bối cảnh giả định:** một doanh nghiệp có hai kho, xử lý 1.200 đơn bán mỗi tuần. Bán hàng dùng CRM; kho dùng WMS; kế toán dùng phần mềm riêng; điều phối và kế toán duy trì hai bảng tính Excel.

Quan sát sáu giao dịch mẫu cho thấy:

1. Sales xác nhận đơn trong CRM, bao gồm mã khách, sản phẩm, số lượng và ngày giao.
2. Điều phối xuất đơn sang CSV hai lần/ngày, thêm mã kho thủ công trong **FILE-07**.
3. Kho import file vào WMS. Một số dòng lỗi mã hàng phải gõ lại vào màn hình WMS.
4. Sau khi xuất kho, WMS gửi báo cáo XLSX cuối ngày; sales không luôn nhận được trạng thái xuất ngay.
5. Kế toán đọc file xuất và gõ lại số chứng từ/giá trị vào phần mềm kế toán.
6. Cuối tháng, một người hợp nhất hai file để đối soát với sổ, gửi báo cáo chênh lệch qua email.

**Bằng chứng cần thu:** một bản ghi CRM và WMS cùng mã đơn, log import thành công/thất bại, lịch xuất CSV, phiên bản file điều phối, báo cáo xuất kho, hóa đơn/bút toán, kết quả đối soát cuối ngày và một ca đổi hoặc hủy đơn sau xác nhận.

### 11.1. Kết quả inventory rút gọn

| ID | Thành phần | Chức năng | Người chịu trách nhiệm | Điểm cần xác minh |
|---|---|---|---|---|
| SYS-01 | CRM | Đơn bán và thông tin khách | Trưởng bán hàng | Trạng thái đã xuất, chuẩn mã khách |
| FILE-07 | Excel điều phối | Sửa mã kho, chuẩn bị import | Trưởng điều phối | Phiên bản, công thức, quyền sửa, lỗi dòng |
| SYS-02 | WMS | Lệnh soạn và thực xuất | Quản lý kho | Đồng bộ kết quả xuất, trùng đơn khi retry |
| FILE-09 | Excel chứng từ xuất | Trung chuyển số liệu sang kế toán | Kế toán trưởng | Nguồn tiền/thuế, kết quả đối soát |
| SYS-03 | Kế toán | Bút toán và công nợ | Kế toán trưởng | Nhập trùng, kỳ chốt, dấu vết chứng từ |

### 11.2. Các quyết định khảo sát chưa được nhầm với thiết kế

| Quan sát | Giả thuyết cần kiểm tra | Quyết định sau khảo sát |
|---|---|---|
| 40% đơn cần nhập lại một số trường | Dữ liệu mã hàng không tương thích khi import | Kiểm tra log mapping, nguyên tắc mã và quy trình xử lý dòng lỗi |
| Trạng thái xuất kho về CRM chậm | Chỉ có file cuối ngày, không có phản hồi theo sự kiện | Xác định thời gian phản hồi nghiệp vụ cần thiết và khả năng tích hợp |
| Kế toán nhập lại từ FILE-09 | Chưa có luồng chứng từ tích hợp và thiếu quy tắc ghi sổ | Thống nhất cấu trúc chứng từ và kiểm soát kế toán trước khi chọn giao diện |
| Excel có phiên bản khác nhau | Chưa có quy trình quản lý bản và khóa dữ liệu | Xác định chủ dữ liệu, mẫu chuẩn và quyền sửa |

Ví dụ phép đo ở mục 7 cho ra **10 giờ nhập lại + 3 giờ 36 phút sửa lỗi mỗi tuần** theo số liệu giả định. Để chuyển thành mục tiêu dự án, cần xác định lỗi nào xuất phát từ việc nhập tay, chi phí sửa thực tế, nguồn dữ liệu baseline và cách đo lại sau go-live. Mục tiêu có thể là “giảm tỷ lệ đơn phải nhập lại vì lỗi import từ 40% xuống ≤ 5% trong 60 ngày vận hành ổn định”, nhưng giá trị 5% là **ngưỡng ví dụ phải được chủ quy trình xem xét**, không là yêu cầu phổ quát.

### 11.3. Chuyển phát hiện thành yêu cầu triển khai có thể kiểm thử

| Từ hiện trạng | Yêu cầu gợi ý cần xác nhận | Bằng chứng triển khai về sau |
|---|---|---|
| FILE-07 thêm mã kho thủ công | Quy tắc chọn kho/kiểm tra mã được thống nhất và thực thi nhất quán | Kịch bản UAT đơn nhiều kho và trường hợp thiếu tồn |
| WMS nhập lại dòng lỗi | Khi lỗi tích hợp, phải phát hiện, có mã lỗi, chủ xử lý và cơ chế retry an toàn | SIT ngắt kết nối, gửi lại, kiểm tra không ghi trùng |
| FILE-09 làm nguồn nhập kế toán | Chứng từ xuất/hóa đơn liên kết đúng giao dịch và được đối soát trước ghi sổ | SIT/UAT bán–kho–kế toán và báo cáo đối soát |
| File nhiều phiên bản | Có định danh, nguồn chuẩn, kiểm soát thay đổi và quyền sửa | Thử phân quyền, kiểm tra log và quản lý dữ liệu chủ |
| Báo cáo cuối tháng khó khớp | Thống nhất KPI, kỳ chốt và nguồn số liệu | Đối chiếu báo cáo trước–sau cùng định nghĩa |

Từ bảng trên có thể thiết kế danh sách fit–gap, giao diện, quy tắc migration và chiến lược kiểm thử; tuy nhiên cần **chủ nghiệp vụ và CNTT cùng xác nhận** phương án vì có thể tồn tại lựa chọn thay đổi quy trình trước khi bổ sung tích hợp.

## 12. Từ bản đồ as-is đến kế hoạch triển khai ERP

Kết quả khảo sát phải chuyển được sang các đầu việc thực tế:

| Hạng mục triển khai | Dữ kiện cần lấy từ bản đồ as-is |
|---|---|
| **Lựa chọn giải pháp/fit–gap** | Quy trình, ngoại lệ, yêu cầu vận hành và chức năng đang phụ thuộc file ngoài hệ thống |
| **Thiết kế tích hợp** | Mỗi flow ID, nguồn–đích, schema, khóa, tần suất, khối lượng, lỗi và chủ xử lý |
| **Thiết kế phân quyền** | Ai tạo/sửa/duyệt; tài khoản dùng chung; người có thể sửa file đầu vào; các kiểm soát độc lập |
| **Quản trị dữ liệu chủ** | Nơi tạo mã, quy tắc chuẩn hóa, mã trùng, đơn vị tính, chủ sở hữu và phạm vi dùng chung |
| **Migration** | Nguồn dữ liệu, tệp cần trích, lịch sử/số dư/đơn mở, quan hệ dữ liệu và yêu cầu đối soát |
| **SIT/UAT** | Luồng đầu–cuối, điểm bàn giao, bước thủ công, lỗi/retry, ngoại lệ và kết quả mong đợi |
| **Cutover** | Điểm khóa dữ liệu, ngừng hệ thống cũ, xuất cuối kỳ, tải chênh, đối soát, phương án quay lui |
| **Hypercare/vận hành** | Các lỗi thường gặp, báo cáo sai lệch, đầu mối, hành động khi file/import/API thất bại |

### 12.1. Tách “sẽ thay đổi” khỏi “đang xảy ra”

Sơ đồ as-is phải mô tả **thực tế đã xác minh**. Sơ đồ to-be mô tả **phương án được đề xuất/phê duyệt**. Không vẽ API chưa tồn tại lên bản đồ hiện trạng rồi khiến nhóm dự án hiểu sai rằng một hệ thống đã tự động kết nối.

Với từng thành phần as-is, nhóm có thể ghi hướng xử lý tương lai:

- **Giữ và tích hợp:** ứng dụng chuyên biệt như POS hoặc hệ thống vận chuyển vẫn cần dùng, giao tiếp bằng giao diện được quản lý.
- **Chuyển vào ERP:** tính năng có thể chuyển sang quy trình chuẩn ERP sau khi fit–gap xác nhận.
- **Giữ tạm có kiểm soát:** file phục vụ ngoại lệ trong giai đoạn chuyển tiếp, có chủ và hạn loại bỏ/xem xét lại.
- **Ngừng sử dụng:** tệp/hệ thống không còn mục đích, nhưng phải lưu trữ dữ liệu cần giữ và hoàn tất đối soát.
- **Chưa quyết định:** thiếu bằng chứng về rủi ro, chi phí hoặc khả năng hệ thống mới.

Mọi hướng xử lý phải gắn với **điều kiện quyết định** và chủ sở hữu, không tự xóa file hoặc ứng dụng khi chưa đánh giá nghĩa vụ lưu trữ, nhu cầu truy xuất lịch sử và quy trình ngoại lệ.

### 12.2. Sơ đồ truy vết tài liệu

~~~text
ASIS-FLOW-01: Đơn bán CRM -> điều phối -> WMS -> kế toán
  SYS-01, SYS-02, SYS-03: Danh mục hệ thống
  FILE-07, FILE-09: Danh mục file ngoài ERP
  IF-01 ... IF-04: Ma trận chuyển dữ liệu
  DUP-03: Nhập lại do lỗi import
  DATA-05: Quy tắc ánh xạ mã hàng và đơn vị tính
    -> GAP-12: Chưa có cơ chế truyền và đối soát đơn tự động
       -> REQ-18: Chuyển đơn có trạng thái và xử lý lỗi/retry
          -> SIT-21: Mất kết nối, gửi lại không tạo trùng
          -> UAT-14: Bán hàng và kho xử lý đơn lỗi, hoàn trả
          -> CUT-08: Đối soát đơn mở và giao dịch cuối kỳ
~~~

Các mã là minh họa. Dự án thật cần dùng bộ mã thống nhất để một yêu cầu hoặc kịch bản kiểm thử luôn truy ngược được **vấn đề hiện trạng và bằng chứng gốc**.

## 13. Xác nhận bản đồ với các phòng ban

Sau khi tạo bản nháp, tổ chức một **walkthrough trên giao dịch thật**:

1. Chọn ca bình thường, ca sửa/hủy đơn, ca lỗi import hoặc chênh dữ liệu có đại diện.
2. Mời bên tạo, bên nhận, chủ dữ liệu, CNTT và kiểm soát liên quan.
3. Đi theo từng bước theo thời gian, từ bản ghi ban đầu đến ghi sổ/báo cáo.
4. Đối chiếu mũi tên trên sơ đồ với log, file, biểu mẫu và người thực hiện.
5. Ghi mọi tranh chấp dữ liệu hoặc phần chưa kiểm chứng trong **issue log**.
6. Chốt phiên bản bản đồ, người xác nhận, ngày, phạm vi và các điều kiện còn mở.

**Tiêu chí bản đồ đủ dùng** không phải số lượng hình vẽ, mà là:

- Hệ thống và file trọng yếu có chủ sở hữu, vai trò và phạm vi.
- Các luồng dữ liệu trọng yếu có điểm gửi–nhận, phương thức, thời điểm, mã khóa và chủ lỗi.
- Các điểm nhập tay/nhập lặp có định nghĩa và ít nhất một bằng chứng giao dịch.
- Biết dữ liệu nào là nguồn có thẩm quyền hoặc còn đang tranh chấp.
- Tồn tại và tác động được ghi rõ, không bị biến thành khẳng định chưa kiểm chứng.
- Chủ quy trình liên quan đã xác nhận phần của họ hoặc ghi rõ điểm bất đồng.

### Quản lý phiên bản và bảo vệ dữ liệu khảo sát

Lưu sơ đồ, inventory, ảnh minh chứng và sổ vấn đề trong không gian được cấp quyền; dùng mã phiên bản, ngày cập nhật và người phê duyệt. Không gửi nguyên tệp khách hàng, số tài khoản hoặc dữ liệu nhân viên cho người không có nhiệm vụ. Khi dùng dữ liệu mẫu trong tài liệu đào tạo/đánh giá nhà cung cấp, cần **ẩn hoặc thay thông tin nhạy cảm** theo quy định của doanh nghiệp. Không tự chạy script quét thư mục cá nhân hay thu thập file không liên quan chỉ để hoàn thiện inventory.

## 14. Bài tập thực hành

**Dữ kiện giả định:** công ty thương mại có CRM ghi 2.000 đơn/tháng, WMS xử lý xuất kho và ứng dụng kế toán riêng. Nhân viên xuất đơn từ CRM sang CSV mỗi ngày; một bảng Excel dùng để bổ sung mã kho. Báo cáo khảo sát một tháng cho thấy:

- **700 đơn** phải gõ lại ít nhất một trường trong WMS vì file nhập thiếu thông tin bắt buộc.
- Mỗi đơn nhập lại tốn trung bình **90 giây**, không tính thời gian sửa lỗi.
- **50 đơn** phát hiện sai mã kho sau nhập; thời gian sửa trung bình **5 phút/đơn**.
- Kho xuất báo cáo XLSX cuối ngày. Kế toán nhập lại tổng giá trị phiếu xuất để ghi sổ.
- Một người dùng duy trì bảng tính quy đổi mã kho, chưa có người phê duyệt công thức.
- Chưa có dữ liệu chắc chắn về số đơn bị trùng do nhập lại.

**Yêu cầu:**

1. Liệt kê các hệ thống và tệp cần đăng ký trong inventory; xác định chủ nghiệp vụ của từng thành phần.
2. Vẽ hoặc mô tả một luồng dữ liệu từ CRM đến kế toán; đánh dấu điểm dữ liệu được biến đổi, nhập lại và đối soát.
3. Tính tỷ lệ đơn phải gõ lại, thời gian nhập lại và thời gian sửa mã kho trong tháng. Nêu giả định cần thiết để tránh tính trùng.
4. Đưa ra ít nhất bốn câu hỏi để kiểm tra nguyên nhân: thiếu trường file, mapping mã kho, lỗi import, dữ liệu chủ hoặc quy trình phê duyệt.
5. Đề xuất ba yêu cầu để đưa vào fit–gap và hai ca SIT/UAT liên phòng ban; mỗi yêu cầu phải truy ngược tới một phát hiện.

### Gợi ý tự đối chiếu

**Hệ thống/tệp:** CRM, WMS, kế toán, CSV đơn, Excel bổ sung mã kho, bảng quy đổi mã kho, XLSX xuất kho; nếu có file đối soát riêng cũng phải ghi nhận, nhưng **không tự khẳng định đã tồn tại** vì đề bài không nêu. Chủ nghiệp vụ dự kiến: bán hàng, kho/điều phối, kế toán; cần phỏng vấn để xác nhận ai quản lý và phê duyệt bảng quy đổi.

**Luồng:** CRM → CSV đơn → Excel bổ sung mã kho → WMS (import hoặc gõ lại dòng lỗi) → XLSX xuất kho → kế toán nhập giá trị → sổ kế toán. Các điểm phải kiểm tra gồm thời gian xuất dữ liệu, quy tắc đổi mã, lỗi import, sự khác nhau giữa giá trị phiếu xuất và số liệu ghi sổ.

**Phép tính:** tỷ lệ nhập lại = 700 / 2.000 × 100% = **35%**. Thời gian nhập lại = 700 × 90 / 60 = **1.050 phút = 17 giờ 30 phút/tháng**. Thời gian sửa mã kho = 50 × 5 = **250 phút = 4 giờ 10 phút/tháng**. Nếu hai khoảng đo **không trùng thao tác**, tổng = **21 giờ 40 phút/tháng**. Đây chưa phải lợi ích tiết kiệm của ERP và chưa chứng minh sai mã kho do nhập lại.

**Câu hỏi kiểm chứng:** file CSV xuất thiếu trường kho hay do hệ thống gốc chưa có? Ai sở hữu bảng mapping? Sự cố xảy ra với mã nào và từ phiên bản nào? WMS từ chối dòng hay nhân viên chủ động gõ lại để đi nhanh? Sau lỗi import có cơ chế chống nhập trùng không? Ai phê duyệt điều chỉnh mã kho?

**Yêu cầu và thử nghiệm:** chuẩn hóa danh mục mã kho, cung cấp đủ trường bắt buộc trong luồng tích hợp, kiểm soát nhập lại/đối soát và lưu log ngoại lệ; SIT thử import thiếu mã kho và gửi lại không tạo trùng; UAT thử đơn nhiều kho rồi xuất hàng–ghi sổ và kiểm tra trường hợp trả hàng hoặc thay đổi sau xác nhận. Tất cả mới là **đề xuất cần duyệt**, không phải kết luận giải pháp đã được chọn.

## 15. Checklist bàn giao khảo sát hiện trạng

- [ ] Phạm vi theo quy trình, pháp nhân, địa điểm, giao dịch và kỳ khảo sát rõ ràng.
- [ ] Danh mục ứng dụng có mã, phiên bản, chức năng, chủ nghiệp vụ và chủ kỹ thuật.
- [ ] Đã tìm tệp ngoài ERP theo đường đi của giao dịch; biết chủ sửa, công thức và vai trò.
- [ ] Bản đồ ngữ cảnh thể hiện đúng chiều dữ liệu và phân biệt tự động với thủ công.
- [ ] Sơ đồ theo vai trò có đủ điểm bàn giao, phê duyệt, xử lý ngoại lệ và đối soát.
- [ ] Ma trận luồng dữ liệu có nguồn–đích, dữ liệu, khóa, tần suất, lỗi và chủ xử lý.
- [ ] Các điểm nhập liệu lặp được xác nhận qua thao tác/log, có mức độ ảnh hưởng và baseline hoặc kế hoạch đo.
- [ ] Dữ liệu chủ, đơn vị tính, nguồn có thẩm quyền và xung đột quyền sửa đã được xác định hoặc ghi là vấn đề còn mở.
- [ ] Phân biệt việc nhập trùng gây lãng phí với đối soát/phê duyệt cần thiết.
- [ ] Chủ quy trình, CNTT và các bên liên quan đã walkthrough bản đồ trên giao dịch đại diện.
- [ ] Phát hiện có ID, bằng chứng, chủ sở hữu, độ tin cậy và liên kết đến đầu việc fit–gap/migration/SIT/UAT.
- [ ] Tài liệu có phiên bản, nơi lưu được kiểm soát, quyền đọc phù hợp và không lộ dữ liệu nhạy cảm.

Một bản đồ hiện trạng đáng tin cậy phải cho phép nhóm dự án trả lời: **“Giao dịch này bắt đầu ở đâu, được ai xử lý, qua hệ thống hay tệp nào, bị nhập lại ở bước nào, số liệu nào là nguồn chuẩn và điều gì xảy ra khi luồng lỗi?”** Trả lời được bằng bằng chứng là tiền đề để triển khai ERP có kiểm soát và đo được kết quả sau chuyển đổi.
