# Kiểm thử tác động chéo trước khi sửa tham số nền tảng

## 1. Vì sao phải kiểm thử tác động chéo?

Trong **ERP_IMPLEMENTATION**, một tham số nền tảng có thể ảnh hưởng đến nhiều quy trình, phân hệ, pháp nhân và địa điểm. Ví dụ, thay đổi cách cho phép xuất kho âm có thể tác động đến giao hàng bán hàng, tồn kho, giữ chỗ, giá vốn, sổ cái, kế hoạch bổ sung, giao dịch liên kho, tích hợp WMS và báo cáo quản trị. Một tham số tưởng như chỉ nằm ở màn hình cấu hình kho có thể làm thay đổi kết quả tài chính hoặc quyền kiểm soát ở nơi khác.

**Kiểm thử tác động chéo** là hoạt động xác định và kiểm chứng những quy trình, dữ liệu, vai trò, giao diện, báo cáo và kiểm soát có thể bị ảnh hưởng khi một tham số thay đổi. Mục tiêu là chứng minh:

- Thay đổi tạo ra đúng hành vi được phê duyệt trong phạm vi dự kiến.
- Các phạm vi không được phép thay đổi vẫn giữ hành vi cũ.
- Quy trình liên quan, số liệu kế toán, dữ liệu và tích hợp vẫn nhất quán.
- Quyền, nhật ký, ngoại lệ và khả năng khôi phục vẫn hoạt động.
- Không có tác dụng phụ ngoài dự kiến khi tham số được áp dụng, cache được làm mới hoặc dịch vụ được khởi động lại.

Một lần thử chỉ xác nhận màn hình cấu hình lưu được giá trị mới là chưa đủ. Cần kiểm tra **hành vi đầu cuối** và so sánh trước–sau trong các phạm vi bị ảnh hưởng.

### Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện tham số có phạm vi ảnh hưởng rộng và các phụ thuộc của nó.
2. Phân biệt tham số toàn hệ thống, tập đoàn, pháp nhân, kho, phân hệ và người dùng.
3. Lập ma trận tác động liên quy trình, dữ liệu, tích hợp, báo cáo, quyền và vận hành.
4. Thiết kế kiểm thử dương, âm, biên, hồi quy và kiểm soát phạm vi không thay đổi.
5. Đánh giá kết quả trước–sau, phân loại lỗi và đề xuất rollback hoặc điều chỉnh.
6. Lưu bằng chứng và phê duyệt trước khi đưa thay đổi vào môi trường dùng chung hoặc production.

## 2. Thế nào là tham số nền tảng?

Trong bài này, **tham số nền tảng** là thiết lập có thể làm thay đổi hành vi mặc định hoặc quy tắc xử lý của một phần ERP. Nó có thể thuộc tầng kỹ thuật, tổ chức, nghiệp vụ hoặc kiểm soát. Không phải mọi tham số đều có phạm vi toàn hệ thống; phải xác minh cách sản phẩm và phiên bản cụ thể hỗ trợ phạm vi áp dụng.

| Nhóm tham số | Ví dụ | Tác động có thể lan tới |
|---|---|---|
| **Tổ chức và phạm vi dữ liệu** | Company mặc định, pháp nhân sở hữu kho, phạm vi truy cập liên công ty. | Sổ kế toán, giao dịch nội bộ, báo cáo, quyền dữ liệu. |
| **Tồn kho và logistics** | Cho phép xuất âm, quy tắc giữ chỗ, đơn vị tính, quản lý lô/serial, trạng thái chất lượng. | Bán hàng, mua hàng, sản xuất, giá vốn, định giá và bổ sung hàng. |
| **Tài chính/kế toán** | Kỳ mở, tài khoản mặc định, phương pháp định giá, làm tròn, ngày hạch toán. | Sổ cái, công nợ, tồn kho, thuế, báo cáo và khóa sổ. |
| **Mua hàng và bán hàng** | Dung sai đối chiếu, chính sách duyệt, hạn mức, điều kiện tín dụng. | PO, nhận hàng, hóa đơn, giao hàng, phải trả/phải thu. |
| **Dữ liệu chủ** | Quy tắc mã, đơn vị chuẩn, nguồn sở hữu trường, cho phép trùng. | Tích hợp, báo cáo, tìm kiếm, giao dịch và di chuyển dữ liệu. |
| **Tích hợp và nền tảng** | Retry, timeout, lịch đồng bộ, giới hạn API, timezone. | Queue, giao dịch lặp, độ trễ, chứng từ, thông báo và đối soát. |
| **Bảo mật và kiểm soát** | Chính sách mật khẩu, MFA, session timeout, quyền mặc định, SoD. | Đăng nhập, phê duyệt, truy cập dữ liệu, audit và vận hành. |
| **Hiển thị và địa phương hóa** | Tiền tệ, định dạng ngày, ngôn ngữ, dấu thập phân. | Nhập liệu, chứng từ, báo cáo, tích hợp và đối chiếu. |

### 2.1. Phạm vi cấu hình và quy tắc kế thừa

Một tham số có thể được áp dụng ở nhiều tầng:

| Phạm vi | Ví dụ | Câu hỏi phải xác minh |
|---|---|---|
| Toàn instance/nền tảng | Múi giờ dịch vụ, giới hạn API mặc định. | Có ảnh hưởng mọi company và môi trường không? |
| Tập đoàn/tenant | Chuẩn mã, chính sách kiểm soát chung. | Có thể ghi đè ở pháp nhân không? |
| Pháp nhân/company | Kỳ kế toán, đồng tiền, chính sách thuế. | Mỗi pháp nhân có giá trị độc lập không? |
| Kho/địa điểm | Cho phép xuất âm, vị trí mặc định, quy tắc kiểm kê. | Có hỗ trợ phạm vi từng kho hay chỉ toàn company? |
| Phân hệ/loại giao dịch | Workflow mua hàng, quy tắc matching hóa đơn. | Tham số chỉ tác động một loại chứng từ hay dùng chung? |
| Vai trò/người dùng | Quyền sửa, mặc định giao diện. | Có nguy cơ tạo ngoại lệ ngoài ma trận quyền không? |

Phải kiểm tra **giá trị hiệu lực (effective value)** sau khi áp dụng kế thừa và ghi đè. Ví dụ, giá trị mặc định cấp company có thể là “không cho xuất âm”, nhưng kho K01 có override. Nếu chỉ xem màn hình company, người kiểm thử có thể kết luận sai về hành vi của K01.

Không mặc định sản phẩm có đủ mọi tầng cấu hình trong bảng. Nếu phiên bản/edition chỉ hỗ trợ tham số ở cấp company, việc cần áp dụng riêng cho một kho có thể đòi hỏi giải pháp khác hoặc không được hỗ trợ. Ghi rõ khả năng thực tế đã xác minh trên môi trường thử.

## 3. Trước khi thay đổi: lập hồ sơ tham số và baseline

Không bắt đầu kiểm thử từ một ảnh chụp màn hình duy nhất. Lập **Parameter Change Record** để biết chính xác điều gì được thay đổi.

### 3.1. Thuộc tính cần ghi

| Trường | Nội dung |
|---|---|
| Parameter ID | Mã định danh duy nhất của tham số hoặc nhóm tham số. |
| Tên và mô tả | Tên trong ERP, ý nghĩa nghiệp vụ và hành vi được kiểm soát. |
| Giá trị hiện tại | Giá trị trước thay đổi, phạm vi áp dụng và nguồn cấu hình. |
| Giá trị đề xuất | Giá trị mới, kiểu dữ liệu, đơn vị, miền hợp lệ và điều kiện áp dụng. |
| Phạm vi hiệu lực | Instance, group, company, warehouse, module, transaction type hoặc role. |
| Kế thừa/override | Thứ tự ưu tiên, giá trị mặc định, các ghi đè hiện có và cách tính effective value. |
| Chủ sở hữu | Process owner, platform owner hoặc người có thẩm quyền chính sách. |
| Lý do thay đổi | Vấn đề cần giải quyết, lợi ích, rủi ro nếu giữ nguyên. |
| Phụ thuộc | Quy trình, dữ liệu, module, API, báo cáo, job và tham số liên quan. |
| Thời điểm hiệu lực | Ngày/giờ áp dụng, múi giờ, giao dịch cũ hay chỉ giao dịch mới. |
| Cách triển khai | Thay đổi trực tiếp, migration/config package, restart/cache refresh hay feature toggle. |
| Cách hoàn nguyên | Giá trị trước, điều kiện rollback, backup/snapshot và người phê duyệt. |
| Bằng chứng | Test case, kết quả, log, ảnh, báo cáo đối soát và sign-off. |

### 3.2. Chụp baseline trước thay đổi

Lưu ít nhất:

- Giá trị tham số hiện tại tại mọi phạm vi liên quan.
- Danh sách company, kho, module, role và loại giao dịch bị ảnh hưởng.
- Phiên bản ERP, edition/gói, app/add-on và cấu hình môi trường.
- Dữ liệu đầu vào chuẩn, số dư, báo cáo và trạng thái chứng từ trước test.
- Test case đang đạt và các defect đã biết.
- Trạng thái queue, job, tích hợp hoặc cache nếu có liên quan.

Baseline phải cho phép tái lập phép thử. Nếu không biết trước thay đổi có 10 chiếc tồn, 3 chiếc giữ chỗ hay 2 phiếu đang chờ xác nhận, kết quả sau thay đổi sẽ khó giải thích.

## 4. Phương pháp phân tích vùng ảnh hưởng

Phân tích theo nhiều chiều, không chỉ theo tên phân hệ chứa tham số.

### Bước 1 – Xác định mục tiêu và phạm vi thay đổi

Viết rõ vấn đề nghiệp vụ, đối tượng được áp dụng, đối tượng không được áp dụng và thời điểm hiệu lực. Ví dụ: “Cho phép xuất âm tại kho K01 để xử lý giao hàng khi chứng từ nhận hàng đến muộn; kho K02 và các pháp nhân khác tiếp tục bị chặn.”

Nếu mục tiêu chỉ nói “bật cho phép xuất âm”, chưa đủ để cấu hình hoặc test vì chưa biết phạm vi và giới hạn.

### Bước 2 – Lập danh sách quy trình bị ảnh hưởng

Tìm mọi quy trình đọc hoặc ghi dữ liệu liên quan đến tham số. Với tồn kho, không chỉ xem giao hàng mà còn xem giữ chỗ, chuyển kho, trả hàng, sản xuất, kiểm kê, định giá, mua hàng, kế hoạch bổ sung và báo cáo.

### Bước 3 – Theo dấu dữ liệu và sự kiện

Xác định bảng/đối tượng, trường, trạng thái chứng từ, sổ giao dịch, khóa tham chiếu, sự kiện tích hợp và báo cáo sử dụng dữ liệu đó. Một thay đổi có thể không làm đổi số lượng nhưng đổi thời điểm ghi nhận hoặc giá trị kế toán.

### Bước 4 – Kiểm tra tổ chức và phân quyền

Lập danh sách pháp nhân, kho, người dùng, role và tuyến duyệt. Kiểm tra cả nơi tham số được bật và nơi không được bật; người có quyền thay đổi tham số cũng cần được xác định.

### Bước 5 – Đánh giá tích hợp và tác vụ nền

Kiểm tra WMS, OMS, MES, CRM, ngân hàng, hóa đơn, API, queue, scheduler và báo cáo BI. Xác định thông điệp có thể đến muộn, gửi lại, chạy đồng thời hoặc được xử lý sau khi tham số đổi.

### Bước 6 – Xếp hạng rủi ro và thiết kế test

Đánh giá mức ảnh hưởng, xác suất, khả năng phát hiện, phạm vi lan truyền và khả năng phục hồi. Thiết kế test dương, âm, biên, liên phân hệ, regression và kiểm soát dữ liệu.

### 4.1. Ma trận tác động chéo

| Chiều đánh giá | Câu hỏi | Đầu ra cần có |
|---|---|---|
| Quy trình | Bước nào thay đổi hành vi? Quy trình nào phụ thuộc? | Process impact list và sơ đồ luồng. |
| Dữ liệu | Số lượng, trạng thái, giá trị, ngày hiệu lực hoặc khóa có đổi không? | Data impact map và baseline đối soát. |
| Kế toán | Tài khoản, giá vốn, công nợ, kỳ và báo cáo bị ảnh hưởng? | Accounting impact assessment và expected posting. |
| Tích hợp | API, message, retry, mapping và thứ tự sự kiện thay đổi? | Interface impact list và test tích hợp. |
| Phân quyền | Ai được thay tham số, ai thực hiện giao dịch, ai duyệt ngoại lệ? | Role/SoD impact matrix. |
| Báo cáo | KPI, dashboard, cảnh báo, báo cáo pháp định hoặc hợp nhất thay đổi? | Report inventory và số đối chiếu. |
| Vận hành | Job, cache, restart, monitoring, hỗ trợ và runbook có thay đổi? | Operations checklist và kế hoạch giám sát. |
| Chuyển đổi | Dữ liệu cũ, chứng từ mở, cutover và đối soát có chịu ảnh hưởng? | Migration/cutover impact note. |

## 5. Mô hình phụ thuộc và cách truy vết

Một tham số thường đi qua chuỗi phụ thuộc:

~~~mermaid
flowchart TD
    P["Tham số nền tảng"] --> C["Giá trị hiệu lực theo phạm vi"]
    C --> W["Workflow và trạng thái chứng từ"]
    C --> D["Dữ liệu giao dịch và sổ chi tiết"]
    W --> S["Bán hàng / Mua hàng / Kho / Sản xuất"]
    D --> A["Định giá và kế toán"]
    S --> I["Tích hợp và hàng đợi"]
    A --> R["Báo cáo quản trị / tài chính"]
    I --> R
    C --> U["Vai trò, phê duyệt và audit"]
    U --> S
~~~

Sơ đồ là cách tư duy tổng quát. Với mỗi dự án, cần thay bằng sơ đồ thực tế từ tài liệu giải pháp, cấu hình, log và thử nghiệm. Nếu chưa biết một tham số được đọc ở đâu, hãy tìm trong tài liệu sản phẩm hoặc hỏi kiến trúc sư/nhà cung cấp; không đoán rằng nó chỉ tác động màn hình đang mở.

### 5.1. Phân biệt tác động trực tiếp và gián tiếp

- **Trực tiếp:** tham số làm thay đổi điều kiện cho phép lưu/xác nhận chứng từ.
- **Gián tiếp:** chứng từ mới làm thay đổi tồn, giá vốn, số dư, lịch bổ sung hoặc kết quả báo cáo.
- **Theo thời gian:** giao dịch đã tạo trước đó có thể được tính lại, hoặc chỉ giao dịch mới chịu quy tắc mới.
- **Theo tích hợp:** hệ thống ngoài gửi dữ liệu đến sau thời điểm đổi, làm phát sinh kết quả khác.
- **Theo quyền:** người có quyền thao tác có thể tận dụng tham số mới để thực hiện nghiệp vụ trước đây bị chặn.

Phải ghi rõ tham số áp dụng **ngay lập tức**, theo ngày hiệu lực hay sau khi restart/cache refresh. Nếu sản phẩm không hỗ trợ hiệu lực theo thời gian, kế hoạch triển khai cần tính đến cửa sổ thay đổi và giao dịch đang chạy.

## 6. Thiết kế bộ kiểm thử tác động chéo

### 6.1. Các lớp test cần cân nhắc

| Lớp kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| **Configuration test** | Giá trị đúng phạm vi, kiểu và kế thừa. | K01 bật; K02 vẫn tắt; company khác không bị đổi. |
| **Unit/component test** | Logic trực tiếp dùng tham số hoạt động đúng. | Hệ thống chặn hoặc cho phép xác nhận giao hàng theo effective value. |
| **Process test** | Quy trình đầu cuối không bị đứt. | Đơn bán → giữ chỗ → giao hàng → xuất kho → hóa đơn. |
| **Cross-module test** | Số liệu truyền đúng qua các phân hệ. | Xuất kho cập nhật tồn, giá vốn, kế toán và báo cáo. |
| **Integration test** | Thông điệp, thứ tự, retry và chống trùng đúng. | WMS gửi giao dịch xuất muộn hoặc gửi lại. |
| **Security/SoD test** | Người không có quyền không thay tham số hoặc duyệt ngoại lệ. | User kho tạo giao dịch nhưng không sửa policy. |
| **Regression test** | Hành vi cũ ở phạm vi không đổi vẫn đúng. | K02 tiếp tục chặn xuất vượt tồn. |
| **Operational test** | Job, cache, restart, monitoring và phục hồi ổn định. | Sau deploy/restart, effective value không đổi ngoài ý muốn. |
| **Reporting/reconciliation test** | Sổ chi tiết, báo cáo và GL khớp theo quy tắc. | Tồn âm, giá trị tồn và giá vốn được giải thích, đối soát. |

### 6.2. Ma trận loại test

Mỗi bộ test nên bao gồm:

- **Dương tính:** điều kiện hợp lệ, kết quả mong đợi được chấp nhận.
- **Âm tính:** người dùng hoặc giao dịch không đủ điều kiện vẫn bị chặn.
- **Biên:** đúng ngưỡng, vượt ngưỡng, bằng 0, số âm, ngày cuối kỳ, số lượng tối thiểu.
- **Ngoại lệ:** hủy, trả, nhận thiếu, chứng từ nháp, giao dịch đến muộn, lỗi tích hợp.
- **Đồng thời:** hai người hoặc hai hệ thống cập nhật cùng tồn/đơn hàng.
- **Hồi quy:** quy trình không nằm trong phạm vi thay đổi không bị tác động.
- **Phục hồi:** rollback hoặc đưa tham số về giá trị trước mà không làm mất dấu vết giao dịch.

Không phải mọi tham số cần mọi loại test. Mức độ bao phủ phải tương xứng với rủi ro và khả năng lan truyền.

### 6.3. Chọn dữ liệu đại diện

Thiết kế dữ liệu có phân biệt:

- Nhiều pháp nhân, kho, vị trí, lô/serial và đơn vị tính nếu liên quan.
- Hàng có tồn dương, bằng 0, âm, bị giữ chỗ hoặc đang chuyển kho.
- Chứng từ nháp, chờ duyệt, đã xác nhận, đã hủy và đã hạch toán.
- Người dùng có quyền và không có quyền.
- Giao dịch trong kỳ mở, kỳ đã khóa, ngày hiện tại và ngày hiệu lực quá khứ.
- Sự kiện đến đúng thứ tự, đến muộn, gửi lặp và lỗi giữa chừng.

Nếu chỉ test một company, một kho và một giao dịch bình thường, có thể bỏ sót chính rủi ro của tham số có phạm vi rộng.

## 7. Ma trận truy vết tham số – tác động – test – bằng chứng

Mỗi tác động trọng yếu cần được truy vết từ yêu cầu thay đổi tới kết quả:

| Parameter/CR | Phạm vi | Tác động | Test ID | Bằng chứng |
|---|---|---|---|---|
| PAR-INV-NEG / CR-021 | K01 | Giao hàng khi số lượng thực có thể âm | TC-INV-NEG-01 | Chứng từ giao, sổ tồn trước/sau, log trạng thái. |
| PAR-INV-NEG / CR-021 | K02 | Không bị ảnh hưởng, vẫn chặn xuất vượt tồn | TC-INV-NEG-02 | Ảnh cấu hình hiệu lực, kết quả bị chặn. |
| PAR-INV-NEG / CR-021 | Company A | Giá vốn/định giá và bút toán | TC-ACC-NEG-03 | Sổ kho, valuation report, GL và đối soát. |
| PAR-INV-NEG / CR-021 | WMS interface | Sự kiện xuất đến muộn/gửi lặp | TC-INT-NEG-04 | Message ID, log retry, số lượng không ghi trùng. |
| PAR-INV-NEG / CR-021 | User roles | Chỉ role được phép thay tham số | TC-SEC-NEG-05 | Role matrix, audit log và kết quả truy cập. |

Ma trận cần có cả **phạm vi thay đổi** và **phạm vi không được thay đổi**. Nếu chỉ chứng minh K01 chạy được mà không chứng minh K02 không bị ảnh hưởng, chưa đủ cơ sở để kết luận thay đổi được kiểm soát.

## 8. Tình huống minh họa: thay đổi tham số cho phép xuất kho âm

Ví dụ dưới đây là dữ liệu giả định để thiết kế test, không phải mô tả mặc định của một sản phẩm ERP cụ thể.

### 8.1. Bối cảnh và đề xuất

Pháp nhân **A** có hai kho **K01** và **K02**, cùng quản lý mặt hàng **HH-01**, đơn vị **chiếc**. Chính sách hiện tại không cho phép xác nhận giao hàng nếu số lượng xuất vượt tồn có hiệu lực. Bộ phận vận hành đề nghị bật cho phép xuất kho âm tại K01 để xử lý trường hợp hàng đã rời kho nhưng chứng từ nhận hàng từ hệ thống ngoài đến muộn.

Baseline trước thay đổi:

| Thuộc tính | K01 | K02 |
|---|---|---|
| Cho phép xuất kho âm | Tắt | Tắt |
| Tồn HH-01 đầu test | 10 chiếc | 10 chiếc |
| Số lượng giữ chỗ | 0 | 0 |
| Đơn giá tham chiếu trong dữ liệu test | 100.000 VND/chiếc | 100.000 VND/chiếc |
| Quyền xác nhận giao hàng | Nhân viên kho theo role được cấp | Nhân viên kho theo role được cấp |

Đề xuất được giới hạn: **chỉ K01 được bật**, K02 và các pháp nhân khác giữ nguyên. Tham số mới không được phép tự động thay đổi phương pháp định giá, quyền phê duyệt, ngày hạch toán hoặc chính sách kiểm soát giao dịch.

### 8.2. Quyết định nghiệp vụ phải chốt trước khi test

Process owner, trưởng kho, kế toán và chủ tích hợp phải thống nhất:

1. Có cho phép mọi mặt hàng xuất âm hay chỉ nhóm hàng được duyệt?
2. Có giới hạn số lượng âm hoặc thời gian được phép tồn âm không?
3. Ai được xác nhận giao dịch làm phát sinh tồn âm? Có cần phê duyệt ngoại lệ?
4. Khi hàng nhận đến muộn, hệ thống xử lý giá vốn tạm tính và điều chỉnh giá vốn như thế nào?
5. Giao dịch có ngày hiệu lực quá khứ được phép không? Kỳ đã khóa xử lý ra sao?
6. Báo cáo nào theo dõi tồn âm, tuổi tồn âm, giá trị và người chịu trách nhiệm?
7. Khi tích hợp gửi lại sự kiện xuất/nhập, cơ chế chống trùng và đối soát là gì?

Nếu chưa chốt cách xử lý định giá và hạch toán, không thể nghiệm thu chỉ dựa trên việc số lượng cho phép xuống âm.

### 8.3. Bộ dữ liệu kiểm thử chính

Kịch bản tại K01:

- Tồn đầu HH-01: **10 chiếc**.
- Không có số lượng giữ chỗ hoặc giao dịch khác.
- Đơn bán SO-01 yêu cầu giao **12 chiếc**.
- Phiếu giao DO-01 xuất **12 chiếc**.
- Sau đó, phiếu nhận GR-01 nhận bù **5 chiếc** từ giao dịch mua đã được phê duyệt.
- Giá mua trên GR-01: **110.000 VND/chiếc**; đơn giá tham chiếu trước đó là **100.000 VND/chiếc**.

Phép tính số lượng:

| Mốc | Sự kiện | Tồn K01 |
|---|---|---:|
| T0 | Tồn đầu | 10 |
| T1 | Xác nhận DO-01 xuất 12 khi tham số cho phép | -2 |
| T2 | Xác nhận GR-01 nhận bù 5 | 3 |

Phép tính chỉ mô tả **số lượng**. Giá trị tồn, giá vốn, bút toán tạm tính và điều chỉnh sau khi nhận hàng phụ thuộc phương pháp định giá, cấu hình kế toán và khả năng của phiên bản ERP. Phải xác định expected accounting result từ thiết kế đã duyệt và kiểm tra trên môi trường thử; không suy ra giá trị kế toán chỉ bằng phép nhân số lượng với giá tham chiếu.

### 8.4. Bộ test dương, âm và hồi quy

| Test ID | Phạm vi/kịch bản | Kết quả mong đợi |
|---|---|---|
| **TC-NEG-01** | K01, tham số tắt; tồn 10, giao 12. | Giao dịch bị chặn; tồn và sổ kho không đổi. |
| **TC-NEG-02** | K01, bật tham số đã duyệt; tồn 10, giao 12. | Giao dịch được xử lý theo chính sách; tồn số lượng là -2; ghi nhận người thao tác và cảnh báo tồn âm. |
| **TC-NEG-03** | K01, sau đó nhận bù 5. | Tồn số lượng trở thành 3; đối chiếu DO-01/GR-01 và kiểm tra cách xử lý định giá đã duyệt. |
| **TC-NEG-04** | K02, tham số vẫn tắt; tồn 10, giao 12. | Tiếp tục bị chặn; chứng minh phạm vi không bị lan. |
| **TC-NEG-05** | User kho thường thử sửa tham số. | Bị từ chối; chỉ role được ủy quyền mới thay đổi được và có audit log. |
| **TC-NEG-06** | Gửi lại DO-01 qua WMS/API. | Không trừ tồn lần hai; sự kiện trùng được nhận diện theo khóa nguồn. |
| **TC-NEG-07** | GR-01 đến muộn hoặc có ngày nghiệp vụ trước DO-01. | Hệ thống xử lý theo chính sách ngày hiệu lực, kỳ mở/khóa và đối soát; không tự sửa lịch sử ngoài quyền. |
| **TC-NEG-08** | Chạy báo cáo tồn, tuổi tồn âm, valuation và GL. | Số lượng, giá trị, cảnh báo và bút toán khớp định nghĩa đã duyệt. |
| **TC-NEG-09** | Hủy/đảo DO-01 sau khi đã nhận bù. | Đảo đúng giao dịch, không tạo tồn dương/âm sai hoặc ghi trùng. |
| **TC-NEG-10** | Đổi tham số về tắt sau khi có tồn âm. | Giao dịch mới bị chặn theo chính sách; số dư âm hiện có vẫn được xử lý có kiểm soát, không bị xóa hoặc tự điều chỉnh. |

### 8.5. Những điểm cần quan sát ngoài số tồn

Trong test DO-01 và GR-01, ghi nhận:

- Trạng thái chứng từ và thời điểm có hiệu lực.
- Sổ biến động tồn theo công ty, kho, mã hàng, đơn vị và lô nếu có.
- Giá trị tồn và giá vốn theo phương pháp định giá đã cấu hình.
- Bút toán GL, tài khoản chờ/điều chỉnh nếu thiết kế sử dụng.
- Đơn bán còn mở, trạng thái giao hàng và hóa đơn liên quan.
- Cảnh báo tồn âm, người chịu trách nhiệm, tuổi của số dư âm.
- Message ID, retry, event time và processing time của WMS/API.
- Báo cáo tổng hợp và đối soát giữa ERP với hệ thống kho ngoài.

Nếu số lượng đúng nhưng giá vốn sai, test vẫn không đạt. Nếu K01 chạy đúng nhưng K02 cũng được xuất âm ngoài ý muốn, test cũng không đạt.

## 9. Đánh giá kết quả và phân loại sai lệch

### 9.1. So sánh trước–sau theo cùng một điều kiện

Mỗi phép so sánh cần dùng cùng dữ liệu đầu vào, cùng phiên bản ERP, cùng phạm vi tổ chức và cùng định nghĩa chỉ tiêu. Nếu tham số có hiệu lực theo thời điểm, ghi rõ giao dịch nào được tạo trước và sau thời điểm đổi.

| Nội dung so sánh | Trước thay đổi | Sau thay đổi | Bằng chứng |
|---|---|---|---|
| Giá trị tham số | Giá trị cũ và phạm vi hiệu lực. | Giá trị mới và phạm vi hiệu lực. | Export cấu hình, audit log. |
| Hành vi nghiệp vụ | Kết quả khi chạy cùng kịch bản. | Kết quả sau khi áp dụng thay đổi. | Test execution, chứng từ và log. |
| Dữ liệu | Số lượng, trạng thái, số dư ban đầu. | Số lượng, trạng thái và số dư sau giao dịch. | Sổ chi tiết và báo cáo đối soát. |
| Kế toán | Bút toán hoặc không phát sinh theo baseline. | Bút toán, định giá và điều chỉnh theo thiết kế. | GL, valuation report, journal. |
| Tích hợp | Message và trạng thái xử lý ban đầu. | Message, retry, chống trùng và trạng thái mới. | Log nguồn/đích, correlation ID. |
| Phạm vi không đổi | Hành vi baseline. | Phải giữ nguyên theo tiêu chí hồi quy. | Kết quả test âm và regression. |

Không so báo cáo của hai thời điểm khác nhau nếu trong khoảng đó có giao dịch khác xen vào. Khi không thể khóa dữ liệu, cần dùng dataset riêng hoặc snapshot có thể tái lập.

### 9.2. Phân loại sai lệch

| Loại phát hiện | Ví dụ | Cách xử lý |
|---|---|---|
| **Defect chức năng** | K01 vẫn chặn giao dịch dù tham số đã bật và điều kiện hợp lệ. | Ghi defect, tái hiện, sửa và chạy lại test. |
| **Sai phạm vi cấu hình** | K02 cũng cho xuất âm dù không thuộc phạm vi. | Dừng phát hành, kiểm tra kế thừa/override và quyền cấu hình. |
| **Sai lệch dữ liệu** | Số lượng âm bị ghi hai lần do API gửi lặp. | Đối chiếu khóa sự kiện, sửa dữ liệu theo quy trình và kiểm thử idempotency. |
| **Sai lệch kế toán** | Số lượng đúng nhưng giá trị tồn/giá vốn không đúng quy tắc đã duyệt. | Phân tích valuation, thời điểm và bút toán; kế toán xác nhận cách xử lý. |
| **Thiếu yêu cầu/thiết kế** | Chưa có quy tắc cho hàng âm kéo dài qua kỳ khóa sổ. | Mở câu hỏi nghiệp vụ hoặc CR; không tự đặt expected result. |
| **Vấn đề vận hành** | Cache chưa cập nhật nên các node dùng giá trị khác nhau. | Kiểm tra cách triển khai, đồng bộ node và cơ chế restart/cache. |
| **Vấn đề quyền/kiểm soát** | User thường có thể thay tham số. | Thu hồi quyền sai, điều tra audit và bổ sung test bảo mật. |

Không gộp mọi sai lệch thành “test fail” mà thiếu phân loại. Người xử lý phải biết lỗi nằm ở yêu cầu, cấu hình, code, dữ liệu, tích hợp, quyền hay môi trường.

### 9.3. Đánh giá mức độ nghiêm trọng

Có thể dùng ma trận rủi ro dự án để xếp mức. Một cách tham khảo:

| Mức | Đặc điểm | Quyết định |
|---|---|---|
| **Critical** | Gây giao dịch tài chính sai trọng yếu, mất dữ liệu, truy cập trái phép, tác động lan ngoài phạm vi hoặc không thể đối soát. | Dừng phát hành; khắc phục/rollback và đánh giá sự cố. |
| **High** | Làm sai quy trình chính, số dư hoặc tích hợp quan trọng; có workaround nhưng rủi ro lớn. | Chưa go-live phạm vi liên quan cho tới khi có quyết định xử lý và phê duyệt đúng thẩm quyền. |
| **Medium** | Ảnh hưởng một luồng phụ, báo cáo hoặc nhóm người dùng; có workaround được kiểm soát. | Ghi owner, hạn xử lý, kiểm tra tác động và xin chấp nhận nếu để lại. |
| **Low** | Lỗi hiển thị hoặc tài liệu không làm sai giao dịch/kiểm soát. | Sửa theo kế hoạch và xác minh trước mốc phát hành thích hợp. |

Thang mức cần theo tiêu chuẩn dự án. Một lỗi được đánh dấu Low không thể bỏ qua nếu nó che khuất thông tin cần cho quyết định tài chính hoặc tuân thủ.

## 10. Lập kế hoạch test theo rủi ro và trình tự thực hiện

### 10.1. Ưu tiên theo vùng ảnh hưởng

Ưu tiên test cao cho:

1. Tham số có phạm vi global hoặc kế thừa tới nhiều pháp nhân/kho.
2. Tham số ảnh hưởng đến sổ cái, giá vốn, công nợ, thuế, kỳ kế toán hoặc quyền.
3. Tham số được đọc bởi nhiều module hoặc hệ thống ngoài.
4. Tham số có tác động hồi tố, phụ thuộc thời gian, cache hoặc job nền.
5. Tham số khó hoàn nguyên vì giao dịch đã ghi sổ hoặc đã gửi ra ngoài.

Các test ít rủi ro vẫn cần được ghi nhận nhưng không nên chiếm hết thời gian trước các luồng có thể gây sai số dư hoặc vi phạm kiểm soát.

### 10.2. Trình tự test đề xuất

1. **Xác minh baseline:** chụp giá trị hiện tại, phạm vi, phiên bản, dữ liệu và cấu hình phụ thuộc.
2. **Kiểm tra quyền:** xác minh chỉ người được ủy quyền mới sửa được tham số.
3. **Kiểm tra cấu hình:** xác nhận giá trị mới được lưu đúng phạm vi, kế thừa và effective value.
4. **Test đơn lẻ:** chạy một giao dịch đơn giản để kiểm tra điều kiện trực tiếp.
5. **Test đầu cuối:** chạy luồng nghiệp vụ qua các phân hệ.
6. **Test tích hợp:** gửi sự kiện đúng thứ tự, đến muộn, gửi lặp và xử lý lỗi.
7. **Test kế toán/báo cáo:** kiểm tra số lượng, giá trị, bút toán và chỉ tiêu.
8. **Test phạm vi không đổi:** chạy kịch bản âm ở các company/kho không được phép.
9. **Test vận hành:** cache, restart, scheduler, queue, log và monitoring.
10. **Regression và xác nhận:** chạy lại các luồng quan trọng, tổng hợp bằng chứng và xin sign-off.

Nếu bước cấu hình không đạt, không tiếp tục chạy hàng loạt test nghiệp vụ trên một giá trị chưa được xác nhận. Nếu phát hiện sai lệch nghiêm trọng ở bất kỳ bước nào, dừng phạm vi liên quan và đánh giá dữ liệu đã phát sinh.

### 10.3. Phân biệt test dữ liệu và test hành vi

Một tham số có thể lưu đúng nhưng dữ liệu đã tồn tại không tự cập nhật. Ví dụ, bật cho phép xuất âm không có nghĩa các giao dịch bị chặn trước đó tự động được xác nhận lại. Ngược lại, một lần restart có thể khiến job đang chờ chạy lại. Cần kiểm tra riêng:

- Giá trị cấu hình đã thay đổi.
- Giao dịch mới chịu quy tắc mới.
- Giao dịch cũ giữ trạng thái hoặc được tính lại theo chính sách nào.
- Job/queue đang chờ có được xử lý lại không.
- Báo cáo có dùng dữ liệu hiện tại, snapshot hoặc cache không.

Không giả định tham số thay đổi sẽ tự sửa dữ liệu lịch sử. Nếu cần tái xử lý giao dịch, phải có kế hoạch riêng, phê duyệt và kiểm soát chống trùng.

## 11. Kiểm soát triển khai và khả năng rollback

### 11.1. Trình tự phát hành thay đổi tham số

- Tạo change request, ghi lý do, phạm vi, giá trị cũ/mới và chủ sở hữu.
- Phân tích tác động và phê duyệt thiết kế/kiểm soát.
- Cấu hình trong DEV hoặc môi trường thử nghiệm phù hợp.
- Chạy test cấu hình, liên phân hệ, tích hợp, bảo mật và regression.
- Chuyển qua SIT/UAT theo quy trình release; lưu manifest và bằng chứng.
- Chốt cửa sổ triển khai, người thực hiện, người giám sát và tiêu chí dừng.
- Áp dụng ở production theo đúng phạm vi, kiểm tra effective value và smoke test.
- Theo dõi số liệu, cảnh báo và ngoại lệ sau phát hành; lưu hồ sơ hoàn tất.

Không sửa tham số trực tiếp trên production ngoài quy trình khẩn cấp được phê duyệt. Nếu có thay đổi khẩn cấp, phải ghi lại người phê duyệt, giá trị, phạm vi, thời gian, kiểm soát bù và hậu kiểm.

### 11.2. Rollback tham số không đồng nghĩa đảo ngược giao dịch

Đây là điểm đặc biệt quan trọng. Nếu bật tham số cho phép xuất âm và đã có giao dịch xuất được xác nhận, đưa tham số về trạng thái tắt **không tự động hoàn tác** giao dịch đó. Tồn kho, giá vốn, bút toán, hóa đơn, giao dịch tích hợp và báo cáo đã phát sinh vẫn cần được xử lý.

Kế hoạch rollback phải xác định:

1. Đưa giá trị tham số về trạng thái trước hoặc vô hiệu hóa thay đổi theo phạm vi nào.
2. Xử lý các chứng từ đã tạo khi tham số mới có hiệu lực.
3. Đối soát tồn, định giá, GL, công nợ và hệ thống ngoài.
4. Đảo chứng từ hoặc ghi bút toán điều chỉnh theo quy trình được phê duyệt, không xóa dấu vết.
5. Xử lý queue/message đang chờ và ngăn gửi lặp.
6. Chạy lại regression để chứng minh hành vi cũ đã trở lại trong các giao dịch mới.

Với thay đổi khó đảo ngược, cần có phương án hạn chế phạm vi, feature toggle hoặc đợt triển khai nhỏ nếu sản phẩm hỗ trợ. Không giả định mọi ERP đều có feature flag hay tham số theo từng kho; phải xác minh trước.

### 11.3. Điều kiện dừng phát hành

Dừng phát hành hoặc giữ phạm vi liên quan ở trạng thái chưa mở khi:

- Giá trị hiệu lực không đúng company/kho/role đã duyệt.
- Test âm cho thấy phạm vi ngoài ý muốn cũng bị thay đổi.
- Số lượng, định giá hoặc GL không đối soát được.
- Có thể phát sinh giao dịch trùng hoặc gửi ra endpoint production sai.
- Người không có quyền có thể sửa tham số hoặc duyệt ngoại lệ.
- Chưa có phương án xử lý giao dịch đang chạy, queue hoặc chứng từ mở.
- Chưa có backup, kế hoạch phục hồi hoặc người có thẩm quyền chấp nhận rủi ro.

## 12. Bằng chứng và tiêu chí nghiệm thu thay đổi tham số

### 12.1. Hồ sơ bằng chứng

| Bằng chứng | Thông tin tối thiểu |
|---|---|
| Change Request | Lý do, phạm vi, giá trị cũ/mới, chủ, người duyệt và ngày hiệu lực. |
| Parameter snapshot | Giá trị trước/sau, phạm vi, kế thừa/override và phiên bản ERP. |
| Impact assessment | Quy trình, dữ liệu, tích hợp, báo cáo, quyền và vận hành bị ảnh hưởng. |
| Test plan/RTM | Test ID, dữ liệu, expected result, yêu cầu và phạm vi. |
| Test execution | Người chạy, thời gian, môi trường, chứng từ, kết quả và log. |
| Accounting/reconciliation | Sổ kho, valuation, GL, công nợ và chênh lệch được giải thích. |
| Security evidence | Role matrix, audit log và kết quả kiểm thử quyền. |
| Release record | Người triển khai, thời điểm, manifest, smoke test và rollback plan. |
| Sign-off | Process owner, data/finance/integration/security owner theo phạm vi. |

### 12.2. Tiêu chí đạt

Một thay đổi tham số chỉ đạt khi:

- Được phê duyệt đúng thẩm quyền và áp dụng đúng phạm vi.
- Giá trị hiệu lực đúng sau khi xét kế thừa, override, cache và restart.
- Luồng nghiệp vụ được phép hoạt động đúng theo yêu cầu.
- Luồng ngoài phạm vi vẫn giữ hành vi baseline.
- Dữ liệu, định giá, GL, báo cáo và tích hợp được đối soát.
- Quyền, nhật ký và cảnh báo hoạt động đúng.
- Defect còn mở được phân loại, có owner và quyết định xử lý theo mức độ.
- Có bằng chứng, hướng dẫn vận hành và xác nhận của các chủ quy trình liên quan.

Không dùng tỷ lệ test pass đơn lẻ để thay tiêu chí nghiệm thu. Một test trọng yếu về quyền hoặc số dư thất bại không thể được bù bằng nhiều test hiển thị thành công.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ test màn hình tham số | Không phát hiện tác động lên giao dịch, kế toán hoặc tích hợp. | Test đầu cuối và cross-module theo ma trận ảnh hưởng. |
| Không xác định phạm vi kế thừa | Thay đổi lan tới company/kho không được duyệt. | Ghi giá trị hiệu lực và test cả phạm vi được bật/không được bật. |
| Chỉ test giao dịch thuận lợi | Bỏ sót âm, biên, gửi lặp, đến muộn và đồng thời. | Thiết kế bộ test theo rủi ro và trạng thái. |
| Chỉ nhìn số lượng, bỏ qua giá trị | Tồn đúng nhưng giá vốn/GL sai. | Đối soát số lượng, định giá, bút toán và báo cáo. |
| Không kiểm tra quyền thay tham số | Người dùng thường có thể thay chính sách nền tảng. | Test SoD, role và audit log. |
| Bật tham số toàn cục để giải quyết một kho | Tạo ngoại lệ ở các đơn vị khác. | Xác minh scope cấu hình; nếu không giới hạn được, đánh giá lại giải pháp. |
| Không xem xét cache/job | Các node hoặc tác vụ nền dùng giá trị khác nhau. | Kiểm tra hiệu lực sau refresh/restart và trạng thái queue. |
| Nghĩ rollback tham số sẽ đảo giao dịch | Dữ liệu và sổ đã phát sinh vẫn còn sai. | Có kế hoạch xử lý chứng từ, bút toán và đối soát riêng. |
| Không lưu baseline trước thay đổi | Không thể chứng minh trước–sau hoặc phục hồi. | Lưu snapshot cấu hình, dữ liệu và manifest. |
| Chỉ test nơi thay đổi | Không chứng minh phạm vi khác vẫn an toàn. | Bổ sung regression ở pháp nhân, kho và role không thuộc phạm vi. |

## 14. Bài tập áp dụng

Doanh nghiệp có pháp nhân A với hai kho K01 và K02. Cả hai kho có 10 chiếc HH-01, không giữ chỗ. Tham số cho phép xuất kho âm hiện tắt. Bộ phận vận hành đề nghị bật tham số tại K01 để xử lý giao hàng trước khi thông điệp nhận hàng từ WMS đến. K02 phải tiếp tục chặn giao dịch vượt tồn.

Đơn bán SO-01 yêu cầu giao 12 chiếc tại K01. Phiếu giao DO-01 có thể được gửi từ ERP sang WMS và phản hồi trạng thái sau đó. Một phiếu nhận GR-01 gồm 5 chiếc sẽ đến muộn, đơn giá mua 110.000 VND/chiếc. Giá tham chiếu tồn trước đó là 100.000 VND/chiếc. Phương pháp định giá của môi trường thử đã được cấu hình nhưng người học phải tra cứu và ghi nhận đúng phương pháp trước khi xác định kết quả kế toán.

**Yêu cầu:**

1. Lập Parameter Change Record gồm giá trị cũ/mới, phạm vi, owner, hiệu lực và rollback.
2. Nêu ít nhất sáu quy trình hoặc thành phần có thể bị ảnh hưởng ngoài màn hình kho.
3. Thiết kế test để chứng minh K01 được phép xử lý theo chính sách mới nhưng K02 vẫn bị chặn.
4. Tính số lượng tồn tại K01 sau DO-01 và sau GR-01.
5. Nêu các bằng chứng cần thu để xác nhận giá vốn, giá trị tồn, GL và đối soát WMS.
6. Nếu DO-01 đã xác nhận rồi mới phát hiện phải rollback tham số, cần xử lý những gì?
7. Đưa ra tiêu chí dừng phát hành nếu người dùng không được phép có thể sửa tham số.

### Hướng tự đối chiếu

| Câu | Kết quả tham khảo |
|---|---|
| **1** | Ghi rõ tắt → bật, chỉ K01 nếu sản phẩm hỗ trợ scope kho; K02 giữ tắt; xác định người duyệt, thời điểm hiệu lực, snapshot và cách xử lý giao dịch đã phát sinh. |
| **2** | Bán hàng/giao hàng, giữ chỗ, tồn kho, định giá/giá vốn, kế toán GL, WMS/API, bổ sung hàng, báo cáo tồn âm, phân quyền và audit. |
| **3** | K01: cùng baseline tồn 10, DO-01 xuất 12; kết quả số lượng -2 nếu quy tắc mới cho phép. K02: thử cùng điều kiện nhưng vẫn bị chặn và không phát sinh sổ giao dịch. |
| **4** | K01 sau DO-01: 10 − 12 = **-2 chiếc**. Sau GR-01 nhận 5: -2 + 5 = **3 chiếc**. |
| **5** | Thu sổ kho, valuation report, GL, tài khoản giá vốn/tồn, ngày hiệu lực, event ID, message log WMS, trạng thái đơn và báo cáo tồn âm. Giá trị kế toán phải theo phương pháp định giá và quy tắc đã xác minh. |
| **6** | Đưa tham số về giá trị cũ cho giao dịch mới; rà soát DO-01/GR-01 và mọi message; xử lý chứng từ/bút toán theo quy trình, đối soát ERP–WMS, giữ audit trail và chạy regression. |
| **7** | Dừng phát hành; thu hồi quyền sai, kiểm tra audit log và phạm vi tác động, sửa role/SoD, chạy lại test quyền và chỉ mở khi có phê duyệt. |

Kết luận mẫu: **“Thay đổi chỉ được nghiệm thu khi giá trị hiệu lực được giới hạn đúng K01, K02 và các phạm vi ngoài mục tiêu giữ nguyên hành vi; số lượng, định giá, GL, tích hợp và quyền đều có bằng chứng kiểm thử. Rollback tham số không tự đảo giao dịch đã xác nhận, nên phải có phương án xử lý dữ liệu và sổ riêng.”**

## 15. Checklist trước khi sửa tham số nền tảng

- [ ] Đã xác định đúng Parameter ID, ý nghĩa, giá trị hiện tại, giá trị đề xuất và đơn vị chưa?
- [ ] Đã kiểm tra phiên bản ERP, edition/gói, tài liệu sản phẩm và phạm vi cấu hình thực tế chưa?
- [ ] Đã xác định tầng áp dụng, quy tắc kế thừa, override và effective value chưa?
- [ ] Đã ghi rõ company/kho/role được thay đổi và các phạm vi phải giữ nguyên chưa?
- [ ] Đã lập impact matrix cho quy trình, dữ liệu, kế toán, tích hợp, báo cáo, bảo mật và vận hành chưa?
- [ ] Đã lưu baseline cấu hình, dữ liệu, phiên bản, chứng từ mở và trạng thái job/queue chưa?
- [ ] Đã thiết kế test dương, âm, biên, ngoại lệ, đồng thời, tích hợp và regression theo rủi ro chưa?
- [ ] Đã có expected result cho số lượng, định giá, GL và báo cáo chưa?
- [ ] Đã xác nhận chỉ role được ủy quyền mới thay tham số và có audit log chưa?
- [ ] Đã kiểm tra cache, restart, scheduler, webhook và message đến muộn chưa?
- [ ] Đã có tiêu chí dừng, phương án rollback và cách xử lý giao dịch đã phát sinh chưa?
- [ ] Đã lưu test evidence, defect, kết quả đối soát và sign-off đúng thẩm quyền chưa?
- [ ] Đã xác nhận phạm vi ngoài thay đổi vẫn hoạt động theo baseline chưa?

**Đầu ra cần đạt:** một hồ sơ thay đổi tham số có baseline trước–sau, phân tích vùng ảnh hưởng, ma trận test liên phân hệ, bằng chứng dữ liệu/kế toán/tích hợp/quyền, phương án rollback và phê duyệt. Khi chứng minh được cả hành vi mới lẫn những hành vi phải giữ nguyên, dự án mới có cơ sở đưa tham số vào cấu hình phát hành và vận hành ERP.
