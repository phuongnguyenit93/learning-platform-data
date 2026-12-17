# Thiết kế quy trình to-be có bước xử lý, vai trò và điểm bàn giao rõ ràng

## 1. Mục tiêu học tập và bối cảnh ERP

Trong **ERP_IMPLEMENTATION**, triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*), thiết kế quy trình đích, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. **Thiết kế quy trình to-be** là cầu nối giữa những vấn đề phát hiện trong hiện trạng (*as-is*) và cách doanh nghiệp thực sự vận hành sau khi đưa ERP vào sử dụng.

Một sơ đồ quy trình chỉ ghi “mua hàng → kho → kế toán” chưa đủ để cấu hình hoặc nghiệm thu. Nó không cho biết ai được tạo yêu cầu, ai duyệt khi vượt hạn mức, kho cần nhận thông tin gì, hóa đơn bị lệch sẽ được xử lý bởi ai, thời điểm nào hệ thống cập nhật công nợ và trường hợp nào cần trả lại bước trước. Quy trình to-be phải làm rõ **bước xử lý, trách nhiệm, điều kiện chuyển bước và bằng chứng bàn giao**, đặc biệt tại các ranh giới giữa phòng ban và hệ thống.

Sau bài học, người học có thể:

1. Phân biệt quy trình hiện trạng, yêu cầu cải tiến và quy trình to-be đã được quyết định.
2. Xác định điểm bắt đầu/kết thúc, đầu vào, đầu ra, quy tắc nghiệp vụ, người thực hiện và người phê duyệt của từng bước.
3. Thiết kế các điểm bàn giao giữa mua hàng, kho, tài chính và hệ thống tích hợp sao cho không mất dữ liệu hoặc trách nhiệm.
4. Mô tả nhánh ngoại lệ, quy tắc phân quyền, kiểm soát nội bộ và trạng thái chứng từ.
5. Chuyển bản thiết kế thành cấu hình ERP, yêu cầu tích hợp, danh mục dữ liệu, kịch bản SIT/UAT và tiêu chí nghiệm thu.
6. Quản lý việc phê duyệt, phiên bản và thay đổi quy trình đích trong suốt dự án.

Bài sử dụng luồng **mua hàng đến ghi nhận công nợ (Purchase-to-Pay ở phần chưa bao gồm thanh toán)** để minh họa các điểm bàn giao. Mọi mã chứng từ, số lượng và giá trị trong ví dụ là **giả định giảng dạy**, không phải dữ liệu của doanh nghiệp cụ thể.

## 2. To-be là quyết định thiết kế nghiệp vụ, không phải hình chụp màn hình ERP

Ba loại mô tả phục vụ ba mục đích khác nhau:

| Loại | Câu hỏi chính | Đầu ra | Rủi ro nếu nhầm lẫn |
| --- | --- | --- | --- |
| **As-is** | Công việc đang thực sự diễn ra thế nào, kể cả ngoại lệ và thao tác ngoài hệ thống? | Bản đồ hiện trạng, nhật ký quan sát, vấn đề và chứng cứ | Tự động hóa những thao tác cũ thiếu hiệu quả |
| **Fit–gap** | Quy trình mong muốn đã được xác nhận khác khả năng chuẩn của ERP ở đâu? | Danh sách đáp ứng chuẩn, cần cấu hình, thay quy trình, tích hợp hoặc phát triển thêm | Bỏ qua khoảng cách hoặc tùy biến không có căn cứ |
| **To-be** | Sau triển khai, từng vai trò thực hiện bước nào, theo quy tắc nào và ai xác nhận kết quả? | Bản đồ quy trình đích có quyết định, trách nhiệm và tiêu chí chấp nhận | Có chức năng nhưng không vận hành được đầu-cuối |

To-be không có nghĩa phải sao chép tất cả thói quen hiện hành. Một bước nhập lại dữ liệu từ bảng tính có thể được thay bằng tích hợp; một bước kiểm tra thủ công có thể là **kiểm soát bắt buộc** nên phải được duy trì dưới hình thức thích hợp. Quyết định bỏ, giữ hoặc thay bước phải dựa trên **giá trị nghiệp vụ, rủi ro và quy định áp dụng**, có chủ sở hữu phê duyệt.

Ví dụ, hiện trạng cho phép nhân viên mua gửi email cho trưởng bộ phận xin duyệt ngoài hệ thống. To-be có thể chuyển thành **workflow phê duyệt theo hạn mức trên ERP**, nhưng phải xác định trường hợp ủy quyền, vắng mặt, yêu cầu khẩn và cách lưu bằng chứng. Chỉ vẽ thêm một ô “Duyệt trên ERP” là chưa hoàn tất thiết kế.

### 2.1. Thế nào là một quy trình to-be đủ rõ?

Một quy trình có thể xem là thiết kế được để triển khai khi người đọc độc lập trả lời được:

- **Khi nào** một trường hợp bắt đầu và khi nào được coi là kết thúc?
- **Ai** khởi tạo, thực hiện, phê duyệt, nhận thông tin và chịu trách nhiệm cuối cùng?
- **Dữ liệu/chứng từ nào** vào và ra mỗi bước, có nguồn chuẩn ở đâu?
- **Điều kiện nào** cho phép chuyển bước; tình huống không đạt được xử lý ra sao?
- **Hệ thống nào** thực hiện hoặc nhận sự kiện; ai xử lý khi tích hợp lỗi?
- **Bằng chứng nào** chứng minh bước hoàn tất và có thể nghiệm thu?
- **Cơ chế kiểm soát** nào ngăn thiếu quyền, giao dịch trùng, dữ liệu sai hoặc bỏ qua phê duyệt?

Nếu một câu hỏi chưa có câu trả lời, ghi nó thành **giả định hoặc quyết định còn mở** với người phụ trách và thời hạn; không tự diễn giải thành yêu cầu đã được phê duyệt.

## 3. Phân cấp quy trình và ranh giới đầu-cuối

Một thiết kế to-be cần đủ chi tiết để cấu hình, nhưng vẫn có khả năng đọc được ở cấp điều hành. Có thể dùng cấu trúc:

| Cấp | Nội dung | Ví dụ |
| --- | --- | --- |
| **L0 – Chuỗi giá trị** | Hoạt động nghiệp vụ lớn | Cung ứng và quản lý dòng hàng |
| **L1 – Quy trình đầu-cuối** | Luồng tạo một kết quả kinh doanh hoàn chỉnh | Procure-to-Pay (P2P) |
| **L2 – Quy trình con** | Nhóm bước có đầu ra và chủ trách nhiệm rõ | Đề nghị mua, đặt hàng, nhận hàng, đối chiếu hóa đơn |
| **L3 – Bước xử lý/quy tắc** | Tác vụ, điều kiện, chuyển trạng thái, ngoại lệ | Chặn hóa đơn vượt dung sai, xử lý nhận từng phần |

Khi phê duyệt phạm vi, ghi rõ **điểm bắt đầu và kết thúc của đợt triển khai**. Ví dụ bài này chọn:

- **Điểm bắt đầu:** bộ phận sử dụng phát sinh nhu cầu mua hàng và tạo đề nghị mua.
- **Điểm kết thúc:** hóa đơn nhà cung cấp hợp lệ đã được đối chiếu và ghi nhận công nợ trên ERP.
- **Phạm vi có:** phê duyệt đề nghị, phát hành đơn mua, nhận từng phần, kiểm tra chất lượng nếu cần, tiếp nhận hóa đơn, đối chiếu số lượng/giá và ghi sổ công nợ.
- **Phạm vi chưa bao gồm trong ví dụ:** lập lệnh thanh toán ngân hàng, thực hiện chuyển tiền, xử lý sao kê; những bước này vẫn cần ranh giới giao diện và trách nhiệm nếu thuộc đợt khác.

Phân biệt **ranh giới quy trình** và **ranh giới phân hệ**: một luồng có thể đi qua Procurement, Inventory và Accounts Payable (AP), trong khi một phân hệ dùng cho nhiều quy trình. Trách nhiệm với nghiệp vụ không chấm dứt tại ranh giới màn hình.

## 4. Mẫu đặc tả cho từng bước xử lý

Chỉ nêu tên bước là không đủ. Với mỗi bước L3, dùng một cấu trúc chuẩn để người làm nghiệp vụ, tư vấn ERP, IT, kiểm thử và vận hành hiểu cùng một nội dung.

| Trường bắt buộc | Câu hỏi cần trả lời | Ví dụ ngắn |
| --- | --- | --- |
| **Step ID và tên** | Bước được tham chiếu bằng mã nào? | P2P-04: Xác nhận nhập kho |
| **Sự kiện kích hoạt** | Điều gì đưa case vào bước này? | Kho nhận hàng và chứng từ giao |
| **Vai trò thực hiện (R)** | Ai trực tiếp thao tác? | Nhân viên kho |
| **Người chịu trách nhiệm/duyệt (A)** | Ai quyết định kết quả đạt hay không? | Quản lý kho theo ủy quyền |
| **Đầu vào và nguồn dữ liệu** | Dữ liệu nào bắt buộc, từ đâu? | PO đã duyệt, mã hàng, lượng giao, lô nếu áp dụng |
| **Hành động/quy tắc** | Làm gì, tính gì, kiểm tra gì? | Kiểm đếm thực nhận; không ghi nhiều hơn số được phép |
| **Đầu ra/trạng thái** | Dấu hiệu kết thúc thành công? | Phiếu nhận đã xác nhận, PO còn mở được cập nhật |
| **Điểm bàn giao** | Ai nhận đầu ra và bằng cách nào? | Hệ thống kho cập nhật ERP/AP; có mã sự kiện |
| **Ngoại lệ** | Khi thiếu/sai/không được duyệt thì đi đâu? | Giữ phiếu nháp, yêu cầu kiểm tra, không ghi tăng tồn |
| **Kiểm soát và chứng cứ** | Ai có quyền, log nào dùng đối soát? | Dấu thời gian, người xác nhận, mã PO và phiếu nhận |
| **Thời gian/điều kiện phục vụ** | Khi nào phải hoàn tất và ai xử lý trễ? | Theo ngưỡng SLA dự án sẽ phê duyệt |

Gán mã ổn định cho bước, ví dụ **P2P-04**. Mã này dùng liên kết tới yêu cầu (**REQ-P2P-04**), cấu hình, dữ liệu, quyền và test case (**UAT-P2P-04**). Khi thay đổi thiết kế, cập nhật phiên bản và lưu tác động đến các đối tượng liên quan.

### 4.1. Ba loại kết quả cần phân biệt

Một bước có thể:

1. **Hoàn tất:** đầu ra hợp lệ và người nhận có thể xử lý tiếp.
2. **Chờ xử lý:** chưa đủ điều kiện (chờ duyệt, chờ hàng, chờ dữ liệu hoặc lỗi tích hợp), vẫn có người sở hữu case.
3. **Bị từ chối/hủy:** điều kiện không đạt và luồng đi tới sửa lại, đóng có lý do hoặc một quy trình khác.

Không tự gắn trạng thái “hoàn tất” khi dữ liệu mới được lưu nháp, chưa duyệt hoặc chưa chuyển tới người nhận.

## 5. Phương pháp xây dựng quy trình to-be

### Bước 1 — Chốt mục tiêu, phạm vi và chỉ số đo

Cùng chủ quy trình thống nhất kết quả mong muốn: giảm nhập liệu lặp, kiểm soát phê duyệt, giảm đối chiếu thủ công, cập nhật tồn đúng, rút ngắn thời gian xử lý hóa đơn. Chỉ số nên có **định nghĩa, nguồn dữ liệu, điểm đo và chủ sở hữu** (chẳng hạn thời gian từ khi kho xác nhận nhận hàng đến khi AP nhìn thấy chứng từ đủ điều kiện).

Đánh dấu các phân hệ, pháp nhân, địa điểm, nhóm người dùng và biến thể thuộc giai đoạn triển khai. Không mặc định mọi địa điểm hoặc mọi hình thức mua hàng đều dùng cùng một luồng.

### Bước 2 — Xác minh hiện trạng bằng giao dịch cụ thể

Dùng chứng từ thật được phép xem, nhật ký tác nghiệp và ý kiến người trực tiếp làm để nhận diện điểm chờ, thao tác ngoài hệ thống, quy tắc ngoại lệ và bàn giao đang thiếu. Tách **sự kiện kiểm chứng** với **giả thuyết nguyên nhân**. Ví dụ, hóa đơn đến trước khi nhận đủ hàng là biến thể nghiệp vụ cần xử lý, chưa đủ chứng minh kế toán làm sai.

### Bước 3 — Thiết kế đường đi chuẩn và quyết định nghiệp vụ

Bắt đầu từ sự kiện đầu vào, lần lượt xác định các bước cần thiết đến kết quả đầu-cuối. Với từng điểm quyết định, hỏi:

- Điều kiện nào đủ để qua bước tiếp theo?
- Ai được ra quyết định? Có giới hạn giá trị, đơn vị, loại chứng từ hoặc thời hạn?
- Nếu không đạt, chứng từ chuyển về **vai trò nào** và giữ trạng thái gì?
- Bằng chứng nào phải lưu để người sau không kiểm tra lại từ đầu?

Tránh vẽ một quy trình chỉ có nhánh **Yes**. ERP cần mô hình hóa cả từ chối, sửa, thiếu hàng, hủy, hàng trả và sai lệch dữ liệu theo phạm vi nghiệp vụ thực tế.

### Bước 4 — Gắn vai trò, hệ thống và điểm bàn giao

Tại mỗi bước, xác định:

- Người thực hiện và người chịu trách nhiệm cuối cùng theo cơ cấu phê duyệt.
- Hệ thống ghi nhận và **nguồn dữ liệu chính** (*system of record*).
- Đầu ra có cấu trúc và bên nhận; trạng thái gửi/nhận, quyền xem và người xử lý lỗi.
- Mốc thời gian nghiệp vụ và dấu thời gian hệ thống ghi nhận, nếu khác nhau.

Khi có WMS, CRM, cổng nhà cung cấp, hệ thống ngân hàng hoặc hóa đơn điện tử, ghi rõ **ai phát sự kiện, ai tiếp nhận, ai xử lý khi phát trùng/trễ hoặc không khớp**.

### Bước 5 — Kiểm tra dữ liệu, phân quyền và rủi ro

Đối chiếu trường dữ liệu bắt buộc, mã hàng, mã đối tác, đơn vị tính, kho, thuế/chính sách hạch toán phù hợp. Thiết kế **quyền tối thiểu** và **phân tách nhiệm vụ** (*segregation of duties – SoD*) khi cần. Đặc biệt tránh cho một người vừa tạo vừa tự phê duyệt giao dịch ngoài quyền được cấp.

### Bước 6 — So khả năng sản phẩm và xử lý fit–gap

Đánh dấu từng bước là **đáp ứng chuẩn, cần cấu hình, cần đổi quy trình, cần tích hợp, cần phát triển hoặc chưa có quyết định**. Mọi tùy biến cần phân tích tác động tới dữ liệu, bảo mật, nâng cấp và kiểm thử. Các khoảng cách ảnh hưởng kiểm soát, pháp lý hoặc nghiệp vụ trọng yếu phải được chủ quy trình và cấp có thẩm quyền quyết định trước khi chốt baseline.

### Bước 7 — Walkthrough, xác nhận và phê duyệt

Cho đại diện tất cả phòng ban chạy thử trên giấy **ít nhất một trường hợp chuẩn và các ngoại lệ trọng yếu**. Sau đó chủ quy trình xác nhận logic, IT xác nhận khả năng tích hợp, nhóm dữ liệu xác nhận nguồn/mapping và QA xác nhận có thể kiểm thử. Phiên bản thiết kế được phê duyệt trở thành căn cứ cấu hình và nghiệm thu.

## 6. Ví dụ đầu-cuối: đề nghị mua đến công nợ phải trả

*Tình huống giả định.* Doanh nghiệp có **một pháp nhân**, một kho K1, bộ phận sử dụng, phòng Mua hàng, Kho và Kế toán AP. Bộ phận sử dụng cần **100 chiếc** vật tư với đơn giá theo đơn mua **100.000 đồng/chiếc**, tổng **10.000.000 đồng**. Hàng về hai đợt **60** và **40** chiếc, chất lượng đều đạt. Nhà cung cấp gửi **một hóa đơn 10.000.000 đồng** sau khi nhận đủ; bỏ qua thuế, chiết khấu, tỷ giá và chi phí phát sinh khác trong ví dụ. **Chưa thanh toán** cho nhà cung cấp.

### 6.1. Sơ đồ luồng có điểm quyết định

```mermaid
flowchart TD
    A["Bộ phận sử dụng: tạo PR-100"] --> B{"Quản lý ngân sách: duyệt PR?"}
    B -->|"Không"| B1["Trả lại PR để sửa hoặc đóng có lý do"]
    B1 --> A
    B -->|"Có"| C["Mua hàng: tạo và phát hành PO-100"]
    C --> D["Nhà cung cấp giao hàng; Kho kiểm đếm"]
    D --> E{"Hàng và chứng từ đạt kiểm tra?"}
    E -->|"Không"| E1["Giữ chờ/đề nghị xử lý ngoại lệ"]
    E1 --> D
    E -->|"Có"| F["Kho: ghi nhận 60 rồi 40 chiếc"]
    F --> G["ERP: cập nhật số đã nhận và PO còn mở"]
    G --> H["AP: tiếp nhận IV-100 và đối chiếu PO–GR–IV"]
    H --> I{"Số lượng/giá và quyền đã hợp lệ?"}
    I -->|"Chưa"| I1["Giữ hóa đơn, phân công xử lý sai lệch"]
    I1 --> H
    I -->|"Đạt"| J["AP: ghi nhận phải trả 10.000.000"]
    J --> K["Đối soát, bàn giao sang quy trình thanh toán"]
```

Nhánh “Không” không phải lúc nào cũng quay về cùng bước; từ chối vĩnh viễn có thể **đóng case có lý do**. Sơ đồ được giản lược để tập trung vào điểm bàn giao; phiên bản triển khai phải quy định rõ các trạng thái, quyền và điều kiện ngoại lệ.

### 6.2. Bảng đặc tả bước và điểm bàn giao

| ID | Bước xử lý và quy tắc | Người thực hiện / phê duyệt | Đầu vào | Đầu ra và bàn giao |
| --- | --- | --- | --- | --- |
| **P2P-01** | Tạo đề nghị 100 chiếc, ghi nhu cầu và bộ phận chịu chi phí | Người đề nghị / quản lý bộ phận kiểm tra | Danh mục vật tư, nhu cầu | **PR-100** chờ duyệt → quản lý ngân sách |
| **P2P-02** | Duyệt tính hợp lệ, ngân sách, hạn mức | Quản lý có thẩm quyền | PR-100, hạn mức | PR đã duyệt/từ chối có lý do → Mua hàng hoặc người đề nghị |
| **P2P-03** | Tạo PO theo PR đã duyệt, kiểm tra nhà cung cấp và giá | Nhân viên Mua hàng / cấp duyệt PO theo quy chế | PR đã duyệt, nhà cung cấp, giá 100.000/chiếc | **PO-100: 100 chiếc, 10.000.000 đồng** → NCC và Kho |
| **P2P-04** | Nhận đợt 1, kiểm đếm đúng 60 chiếc | Kho / người xác nhận nhận theo quyền | PO-100, hàng và chứng từ giao | **GR-101: 60 chiếc**, tồn tăng 60, PO còn mở 40 → ERP/AP |
| **P2P-05** | Nhận đợt 2, kiểm đếm đúng 40 chiếc | Kho / người xác nhận nhận theo quyền | PO còn mở 40, hàng và chứng từ | **GR-102: 40 chiếc**, tổng nhận 100, PO còn mở 0 → ERP/AP |
| **P2P-06** | Tiếp nhận hóa đơn và đối chiếu đơn mua–hàng nhận–hóa đơn | Kế toán AP / người duyệt hóa đơn theo quy chế | PO-100, GR-101, GR-102, **IV-100: 100 chiếc, 10.000.000 đồng** | Hóa đơn đủ điều kiện ghi sổ hoặc chuyển xử lý sai lệch |
| **P2P-07** | Ghi công nợ và rà soát dữ liệu liên quan | Kế toán AP / người kiểm tra theo quy chế | Hóa đơn đã đối chiếu, tài khoản và kỳ kế toán | **Phải trả NCC 10.000.000 đồng**, chứng từ đã ghi sổ → quy trình thanh toán riêng |

**Bàn giao** không chỉ là thông báo “đã xong”: bên nhận cần nhận đủ **mã tham chiếu, dữ liệu có hiệu lực, trạng thái được chấp nhận, quyền thao tác, dấu thời gian và người chịu trách nhiệm**. Ví dụ, AP cần liên kết IV-100 với **cả GR-101 lẫn GR-102**, tránh đối chiếu nhầm hóa đơn cho 100 chiếc với duy nhất đợt nhận 60 chiếc.

### 6.3. Kiểm tra tính toàn vẹn số lượng và giá trị

```text
Số lượng PO             = 100 chiếc
Nhận đợt 1             = 60 chiếc
Còn mở sau GR-101      = 100 - 60 = 40 chiếc
Nhận đợt 2             = 40 chiếc
Tổng nhận              = 60 + 40 = 100 chiếc
Còn mở sau GR-102      = 100 - 100 = 0 chiếc
Giá trị PO              = 100 × 100.000 = 10.000.000 đồng
Giá trị đủ điều kiện IV = 100 × 100.000 = 10.000.000 đồng
Phải trả sau IV-100    = 10.000.000 đồng, chưa thanh toán
```

Đây là phép đối soát của tình huống **không có tồn đầu, xuất bán hoặc khoản giá trị khác trong phạm vi minh họa**. Không lấy số tồn 100 chiếc này làm số tồn cuối của một dự án thực mà chưa xét các giao dịch khác. Khi triển khai thật, kế toán phải xác định cách hạch toán hàng nhận chưa hóa đơn, thuế và kỳ ghi nhận theo chính sách áp dụng.

## 7. Ngoại lệ và các nhánh quyết định cần có trong thiết kế

Đường đi chuẩn giúp hình dung quy trình, nhưng chất lượng to-be thể hiện ở cách xử lý **khi thực tế không diễn ra như kế hoạch**.

| Tình huống | Quy tắc xử lý đề xuất | Người chịu trách nhiệm | Kết quả bàn giao/kiểm tra |
| --- | --- | --- | --- |
| **PR thiếu thông tin hoặc vượt quyền duyệt** | Trả lại/chuyển đúng cấp có quyền, giữ lịch sử yêu cầu | Quản lý ngân sách | Không tạo PO từ PR chưa duyệt |
| **Đơn mua chưa được duyệt nhưng kho nhận hàng** | Đánh dấu ngoại lệ, không tự bỏ qua kiểm soát mua | Mua hàng và Kho theo cơ chế cấp có thẩm quyền | Quyết định xử lý và chứng từ được truy vết |
| **Giao thiếu/nhận từng phần** | Ghi đúng lượng thực nhận, giữ lượng PO còn mở | Kho | GR-101 60 → còn 40; GR-102 40 → còn 0 |
| **Hàng không đạt chất lượng** | Cách ly hoặc giữ chờ theo chính sách; không tự tăng tồn khả dụng | Kho/kiểm soát chất lượng | Biên bản kiểm tra, trạng thái hàng, xử lý với NCC |
| **Hóa đơn vượt lượng nhận** | Giữ hóa đơn theo dung sai đã duyệt; không tự ghi công nợ sai | AP phối hợp Mua hàng/Kho | Nhật ký sai lệch và người ra quyết định |
| **Giá hóa đơn khác PO** | Kiểm tra điều kiện giá/dung sai/hợp đồng; duyệt thay đổi nếu hợp lệ | Mua hàng và AP theo thẩm quyền | Giá đã chấp nhận, bút toán/điều chỉnh hợp lệ |
| **Thông điệp nhận hàng gửi hai lần** | Đối chiếu mã chứng từ/sự kiện, không nhân đôi tồn hoặc giá trị | IT tích hợp và Kho | Một phiếu nhận hợp lệ, một ảnh hưởng số lượng |
| **Không nhận được thông điệp tích hợp** | Theo dõi trạng thái chờ, cảnh báo và xử lý gửi lại an toàn | IT tích hợp, chủ hệ thống | Không mất chứng từ; có đối soát nguồn–đích |
| **Hóa đơn đã duyệt nhưng kỳ bị khóa** | Không ghi lùi kỳ tùy tiện; xử lý theo quy trình kế toán được duyệt | Kế toán AP/GL | Kỳ và chứng từ điều chỉnh đúng thẩm quyền |

**Phân biệt lỗi và yêu cầu thay đổi:** nếu ERP chưa xử lý được “nhận từng phần” dù đã có trong thiết kế được duyệt, đó là vấn đề phải khắc phục/đánh giá như lỗi so với phạm vi. Nếu sau này phát sinh loại hợp đồng và quy tắc thanh toán hoàn toàn mới, cần đánh giá thay đổi phạm vi và tác động thiết kế.

### 7.1. Thiết kế cả trạng thái chờ và người sở hữu

Một case chờ phê duyệt, chờ đối soát hoặc chờ tích hợp phải có:

- Trạng thái và lý do chờ theo danh mục thống nhất.
- Người/bộ phận chịu trách nhiệm giải quyết, hạn mục tiêu và cơ chế chuyển cấp.
- Quyền sửa, hủy, từ chối, gửi lại hoặc ghi bổ sung.
- Số lần thử, chứng từ nguồn và nhật ký lịch sử.
- Điều kiện **khôi phục quy trình** hoặc đóng có lý do.

Nếu không có những trường này, ERP dễ trở thành nơi ghi nhận case treo nhưng không biết ai phải hành động.

## 8. Vai trò, RACI và phân quyền tại điểm chuyển trách nhiệm

Để đơn giản hóa trong ví dụ: **BU** = bộ phận yêu cầu, **MG** = người duyệt ngân sách, **PUR** = Mua hàng, **WH** = Kho, **AP** = Kế toán phải trả, **IT** = tích hợp. Trong bảng RACI, **R** làm trực tiếp, **A** chịu trách nhiệm cuối cùng, **C** được tham vấn, **I** nhận thông tin. Ma trận mẫu cần được doanh nghiệp điều chỉnh theo cơ cấu thật, tránh gắn hai người A ngang hàng cho một quyết định đơn nhất nếu không có quy tắc xử lý.

| Hoạt động | BU | MG | PUR | WH | AP | IT |
| --- | --- | --- | --- | --- | --- | --- |
| Tạo PR | **R/A** | I | C | I | I | — |
| Duyệt PR/ngân sách | C | **A/R** | I | — | I | — |
| Phát hành PO | C | I | **A/R** | I | C | — |
| Xác nhận số thực nhận | I | — | C | **A/R** | I | C |
| Đối chiếu hóa đơn | I | — | C | C | **A/R** | C |
| Xử lý sự cố giao diện kho–ERP | I | I | C | C | C | **A/R** |

Khi **A/R** cùng một vai trò, vẫn phải bảo đảm các điểm **tách nhiệm vụ** quan trọng theo chính sách: người nhập chứng từ không mặc nhiên tự duyệt phần cần độc lập; chủ quy trình quyết định nghiệp vụ, IT xử lý kỹ thuật. Nếu AP phát hiện lệch số lượng, AP **không tự sửa phiếu nhận kho** để khớp hóa đơn.

### 8.1. Quyền phải có hai chiều

Một ma trận quyền đầy đủ xem xét:

1. **Loại hành động:** xem, tạo, sửa, gửi duyệt, duyệt, hủy, ghi sổ, xuất dữ liệu.
2. **Phạm vi dữ liệu:** pháp nhân, phòng ban, kho, trung tâm chi phí, nhóm hàng hoặc mức giá trị.

Ví dụ nhân viên Kho K1 được xác nhận nhận hàng **tại K1** nhưng không tự duyệt ngân sách hoặc ghi điều chỉnh công nợ của pháp nhân khác. Trường hợp ủy quyền khi vắng mặt cần người cấp quyền, thời gian hiệu lực, phạm vi và dấu vết.

## 9. Điểm bàn giao: định nghĩa như một “hợp đồng” giữa hai bước

Điểm bàn giao (*handoff*) là nơi dữ liệu hoặc trách nhiệm chuyển từ một vai trò/hệ thống sang bên khác. Nếu bàn giao không rõ, xuất hiện các lỗi thường gặp: “tôi đã gửi rồi”, “bên kia chưa thấy”, “không biết ai sửa”, “ERP tự cập nhật chậm”.

Bảng hợp đồng bàn giao tối thiểu:

| Thành phần | Cần ghi | Ví dụ PO → Kho |
| --- | --- | --- |
| **Bên phát/bên nhận** | Vai trò và hệ thống cụ thể | Mua hàng phát PO; Kho nhận quyền xem PO đã duyệt |
| **Kích hoạt** | Sự kiện và trạng thái | PO-100 ở trạng thái được duyệt/phát hành |
| **Payload/chứng từ** | Mã, dòng hàng, lượng, đơn vị, kho, ngày dự kiến | PO-100, HH, 100 chiếc, K1 |
| **Khóa liên kết** | Mã case, ID chứng từ, external reference | PO-100 để gắn GR-101/GR-102 |
| **Xác nhận nhận** | Biết bên nhận đã nhận và có thể xử lý? | Trạng thái PO hiển thị ở kho hoặc acknowledgment API |
| **Quy tắc xử lý trùng/trễ** | Có cho gửi lại không, kiểm trùng bằng gì? | Một GR chỉ ghi tăng tồn một lần |
| **Lỗi và chuyển cấp** | Ai xử lý, theo dõi ở đâu, bao lâu? | IT nhận cảnh báo API, Kho xác minh chứng từ thực |
| **Bằng chứng** | Dấu thời gian, người thao tác, log và đối soát | Tham chiếu, trạng thái trước–sau, kết quả đồng bộ |

**Xác nhận truyền nhận thành công** không tương đương **nghiệp vụ đã hoàn tất**. Một API trả “đã nhận dữ liệu” có thể chưa chứng minh hàng đã được kiểm đếm; một phiếu nhận đã ghi có thể chưa chứng minh AP đã xử lý hóa đơn.

### 9.1. Sự kiện nghiệp vụ và dấu thời gian kỹ thuật

Nếu kho xuất/nhập vào ngày D nhưng ERP nhận thông điệp ngày D+1, cần phân biệt:

- **Thời điểm thực tế của nghiệp vụ:** hàng được nhận/giao hoặc người phê duyệt đã quyết định.
- **Thời điểm hệ thống nhận/xử lý:** thông điệp được gửi, nhận, ghi sổ hoặc điều chỉnh.

Thiết kế phải ghi quy tắc xác định **ngày chứng từ, ngày hạch toán và kỳ kế toán** phù hợp. Không tự chuyển thời điểm nghiệp vụ sang ngày hệ thống nhận thông điệp chỉ để đơn giản hóa tích hợp.

### 9.2. Chống giao dịch trùng

Các sự kiện có thể được gửi lại khi mất kết nối; kiến trúc cần cơ chế **idempotency** theo khóa đủ duy nhất (chẳng hạn nguồn + loại chứng từ + mã tác vụ + phiên bản phù hợp). Quy tắc kiểm tra phải bảo đảm **hai lần nhận cùng một thông điệp chỉ tạo một tác động nghiệp vụ**, đồng thời vẫn cho phép các phiếu nhận khác nhau thuộc cùng một PO.

Không thể dùng mỗi mã PO làm khóa chống trùng phiếu nhận: PO-100 có **hai lần nhận hợp lệ GR-101 và GR-102**. Nếu khóa chỉ là PO-100, hệ thống có thể chặn nhầm lần nhận thứ hai.

## 10. Quy tắc dữ liệu, trạng thái và hệ thống nguồn

Thiết kế to-be nên có **từ điển dữ liệu tối thiểu** cho những đối tượng liên quan.

| Đối tượng/trường | Ai tạo và sở hữu | Ai được dùng | Điểm kiểm soát |
| --- | --- | --- | --- |
| Danh mục nhà cung cấp, trạng thái và tài khoản | Chủ dữ liệu NCC/Mua hàng theo quy định | PUR, AP | Xác minh trùng danh tính và thay đổi thông tin thanh toán |
| Danh mục vật tư, đơn vị tính | Chủ dữ liệu hàng hóa | BU, PUR, WH, AP | Mã và quy đổi thống nhất, có hiệu lực theo thời gian |
| PR và trạng thái duyệt | BU tạo, MG phê duyệt | PUR, bộ phận liên quan | Quyền và giới hạn ngân sách |
| PO và giá mua | PUR | WH, AP, NCC theo quyền | Đơn vị tính, giá, số lượng, phê duyệt |
| GR và số thực nhận | WH | PUR, AP, Inventory | Không vượt số hợp lệ, có liên kết PO và log |
| Hóa đơn và trạng thái thanh toán | AP | GL, bộ phận thanh toán theo quyền | Đối chiếu PO/GR/IV, kỳ và phân tách nhiệm vụ |
| Log tích hợp | IT/chủ giao diện | IT và nghiệp vụ được phân quyền | Mã tham chiếu, truy vết lỗi/trùng/trễ |

Trên ERP, trạng thái chứng từ phải được định nghĩa chính xác. Ví dụ:

- PR: `DRAFT → PENDING_APPROVAL → APPROVED / REJECTED → CLOSED`.
- PO: `DRAFT → PENDING_APPROVAL → RELEASED → PARTIALLY_RECEIVED → FULLY_RECEIVED / CLOSED`.
- Hóa đơn: `DRAFT → ON_HOLD / READY_TO_POST → POSTED`.

Đây là **mô hình trạng thái minh họa**, không phải tên trạng thái mặc định của mọi giải pháp ERP. Khi thực hiện fit–gap, đối chiếu sang trường và workflow của phiên bản sản phẩm được chọn; giữ nguyên ý nghĩa nghiệp vụ và điều kiện chuyển trạng thái.

## 11. Liên kết quy trình đích với giải pháp ERP, dữ liệu và tích hợp

Sau khi đã mô tả nghiệp vụ, mới xác định ERP sẽ hỗ trợ mỗi bước bằng chức năng nào.

| Bước/nhu cầu | Hướng hiện thực hóa | Điều cần xác minh trước khi chốt |
| --- | --- | --- |
| Duyệt PR theo hạn mức | Workflow hoặc cấu hình phê duyệt | Ủy quyền, phân cấp, thời gian hiệu lực, người tự duyệt |
| Phát hành PO từ PR | Chức năng mua hàng chuẩn hoặc cấu hình | Liên kết PR–PO, sửa sau duyệt, thay đổi giá |
| Nhận từng phần | Chức năng quản lý nhập hàng | PO còn mở, nhận nhiều lần, hàng chờ kiểm |
| Cập nhật từ WMS | Giao diện/API/tích hợp | Mã tham chiếu, bảo đảm nhận đúng một lần, chênh thời điểm |
| Đối chiếu PO–GR–IV | Chức năng kiểm tra hóa đơn và quy tắc dung sai | Nhận trước hóa đơn, hóa đơn trước hàng, trả hàng, sai giá |
| Ghi công nợ và sổ cái | AP/GL và cấu hình hạch toán | Tài khoản, kỳ, thuế, định giá kho theo chính sách áp dụng |
| Báo cáo ngoại lệ | Báo cáo chuẩn/cấu hình/bổ sung nếu được duyệt | Chủ dữ liệu, chỉ số, nhóm người xem, thời gian cập nhật |

Tại mỗi hàng, ghi kết quả fit–gap **“chuẩn / cấu hình / tích hợp / phát triển / thay đổi quy trình / chưa rõ”** cùng người quyết định, công sức dự kiến và ảnh hưởng nghiệp vụ. Không coi việc “ERP có màn hình nhận hàng” là đủ nếu giao diện không hỗ trợ nhận từng phần hoặc các trạng thái bàn giao bị đứt.

### 11.1. Chuẩn bị di chuyển và đối soát dữ liệu

Nếu thay ERP hiện hữu, to-be phải biết **đối tượng dữ liệu nào cần có tại go-live**: danh mục vật tư, nhà cung cấp, kho, tồn đầu kỳ, đơn mua còn mở, hóa đơn chưa ghi/đã ghi, số dư công nợ và dữ liệu lịch sử cần tra cứu. Với PO còn nhận 40/100, kế hoạch chuyển dữ liệu phải quy định **chuyển trạng thái còn mở**, không đưa toàn bộ 100 chiếc thành số lượng chưa nhận.

Nhóm dữ liệu lập mapping trường nguồn–đích, quy tắc làm sạch, kiểm trùng, thời điểm cutover và báo cáo đối soát. **Chủ dữ liệu và chủ quy trình** xác nhận số liệu; IT hoặc đối tác triển khai không tự nhận thay trách nhiệm chấp nhận tồn/công nợ.

## 12. Từ thiết kế to-be đến kiểm thử liên phòng ban và nghiệm thu

Thiết kế càng rõ, việc viết test case càng trực tiếp. Mỗi yêu cầu đã được phê duyệt cần nối đến ít nhất một trường hợp kiểm thử và người chấp nhận.

| Mã yêu cầu/bước | Test case | Đầu vào | Kết quả cần kiểm chứng | Vai trò xác nhận |
| --- | --- | --- | --- | --- |
| REQ-P2P-02 / P2P-02 | **UAT-01:** Duyệt PR đúng hạn mức | PR-100 và người duyệt hợp lệ | Chuyển duyệt đúng cấp; người không đủ quyền không duyệt được | Chủ quy trình yêu cầu/mua |
| REQ-P2P-04 / P2P-04 | **SIT-02:** Nhận lần 1 | PO 100; GR-101 nhận 60 | Tồn tăng 60, PO còn mở 40, đúng kho và mã hàng | Kho và IT/tích hợp |
| REQ-P2P-05 / P2P-05 | **UAT-03:** Nhận lần 2 | GR-102 nhận 40 | Tổng nhận 100; PO còn mở 0; không ghi trùng | Chủ quy trình Kho |
| REQ-P2P-06 / P2P-06 | **UAT-04:** Đối chiếu hóa đơn đúng | IV-100, PO 100, GR 60+40 | Hóa đơn đủ điều kiện; giá trị 10 triệu | Chủ quy trình AP |
| REQ-P2P-06 / P2P-06 | **UAT-05:** Hóa đơn vượt lượng nhận | Chỉ nhận 60 nhưng hóa đơn 100, dung sai giả định 0 | Giữ chờ sai lệch, chưa ghi công nợ 100 chiếc | Chủ quy trình AP/PUR |
| REQ-INT-01 / P2P-04 | **SIT-06:** Trùng thông điệp GR-101 | Gửi lại cùng ID sự kiện GR-101 | Chỉ có **một** ảnh hưởng tăng tồn 60 | IT tích hợp và Kho |
| REQ-P2P-07 / P2P-07 | **UAT-07:** Ghi sổ và đối soát | Hóa đơn hợp lệ 10 triệu | AP tăng 10 triệu, GL và báo cáo công nợ khớp theo quy tắc duyệt | Kế toán AP/GL |

**SIT** kiểm chứng giao diện, dữ liệu và trạng thái giữa các hệ thống. **UAT** kiểm chứng người dùng có thể vận hành quy trình đạt yêu cầu nghiệp vụ, với đúng quyền, chứng từ và ngoại lệ. Một kịch bản có thể cần chạy cả hai, nhưng bằng chứng và người ký xác nhận khác nhau.

### 12.1. Mẫu liên kết truy vết

```text
Quy trình P2P phạm vi đợt 1
  → Bước P2P-04: Nhập kho theo số thực nhận
  → Yêu cầu REQ-P2P-04: Hỗ trợ nhận từng phần và giữ phần PO còn mở
  → Quy tắc BR-P2P-04: Tổng nhận hợp lệ không vượt lượng cho phép
  → Thiết kế/ERP: Chức năng nhập kho + giao diện WMS (nếu có)
  → Dữ liệu: PO ID, GR ID, item, UoM, warehouse, receipt quantity
  → Quyền: WH được xác nhận, người không có quyền bị chặn
  → SIT-02 và SIT-06: Nhận 60, chống trùng sự kiện
  → UAT-03: Nhận tiếp 40, khép PO
  → Bằng chứng: chứng từ nhận, trạng thái PO, tồn kho, log giao diện
  → Người chấp nhận: Chủ quy trình Kho
```

Đây là cơ sở để hỏi: “Nếu sửa quy tắc nhận từng phần, những giao diện, quyền, dữ liệu, test case và tài liệu đào tạo nào phải cập nhật?” Nhờ vậy, thay đổi thiết kế được đánh giá đầy đủ trước khi triển khai.

## 13. Định nghĩa chất lượng của bản thiết kế và tiêu chí phê duyệt

Một bản to-be nên qua các câu hỏi kiểm tra sau trước khi bắt đầu cấu hình sâu:

| Tiêu chí | Câu hỏi PASS/FAIL |
| --- | --- |
| **Đúng phạm vi** | Có điểm bắt đầu/kết thúc, đơn vị, địa điểm, nhóm người dùng, giai đoạn và ngoài phạm vi? |
| **Không thiếu bước** | Đường đi chuẩn và ngoại lệ trọng yếu có người xử lý, quy tắc và trạng thái kết thúc? |
| **Rõ trách nhiệm** | Mỗi bước có R, điểm quyết định có A theo thẩm quyền, bên nhận bàn giao xác định? |
| **Có nguồn dữ liệu** | Trường bắt buộc, nguồn chủ, mã liên kết, thời điểm hiệu lực và quyền được ghi rõ? |
| **Có kiểm soát** | Phân quyền, phê duyệt, chống trùng, nhật ký, sai lệch và kỳ kế toán được xử lý? |
| **Có cơ chế tích hợp** | Nơi phát/nhận thông điệp, xử lý lỗi, xác nhận nhận và đối soát đã thiết kế? |
| **Khả thi trên sản phẩm** | Mỗi bước có kết quả fit–gap và quyết định về cấu hình/tùy biến? |
| **Kiểm thử được** | Có điều kiện đầu vào, kết quả kỳ vọng, mã test và người ký chấp nhận? |
| **Sẵn sàng chuyển đổi** | Có dữ liệu, đào tạo, phương án cutover, hỗ trợ người dùng và vận hành? |

Không có một sơ đồ nào đủ sức mang mọi chi tiết; bộ thiết kế có thể gồm **BPMN/swimlane, bảng đặc tả bước, RACI, ma trận dữ liệu/quyền, danh mục giao diện và bảng truy vết**. Tài liệu phải đồng nhất về tên vai trò, mã chứng từ, trạng thái và phiên bản.

### 13.1. Cơ chế ký duyệt

Thông thường cần sự tham gia của:

- **Process owner:** chịu trách nhiệm nghiệp vụ và quyết định quy tắc to-be.
- **Key user ở các đơn vị/địa điểm liên quan:** xác nhận luồng có thể thực hiện ngoài hiện trường.
- **IT/kiến trúc và tích hợp:** xác nhận ranh giới hệ thống, dữ liệu, khả năng hỗ trợ và xử lý sự cố.
- **Bảo mật/kiểm soát nội bộ:** đánh giá quyền, phân tách nhiệm vụ và điểm kiểm soát.
- **Kế toán/chủ dữ liệu:** xác nhận điều kiện hạch toán, số dư và cách đối soát khi có tác động.
- **PM và cấp phê duyệt:** xác nhận phạm vi, nguồn lực, tiến độ và các quyết định còn mở.

Người ký phê duyệt phải theo cơ chế ủy quyền thực tế của doanh nghiệp; tham gia workshop không có nghĩa được quyền chấp nhận thay đổi chính sách hoặc miễn kiểm soát.

## 14. Quản trị thay đổi sau khi chốt baseline

Quy trình to-be sẽ thay đổi khi phát hiện ngoại lệ mới, yêu cầu pháp lý cần đáp ứng, quy định nội bộ thay đổi hoặc kiểm thử cho thấy thiết kế chưa đủ. Cần phân biệt **lỗi triển khai so với thiết kế đã duyệt** với **yêu cầu thay đổi thiết kế**.

Ví dụ sau khi đã ký duyệt to-be, một phòng ban muốn thêm bước **duyệt mua gấp qua thiết bị di động**. Trước khi cập nhật workflow, cần:

1. Ghi yêu cầu, giá trị nghiệp vụ, lý do và trường hợp cần áp dụng.
2. Kiểm tra yêu cầu đã nằm trong phạm vi/quy tắc cũ chưa hay là thay đổi thực sự.
3. Đánh giá vai trò duyệt, hạn mức, ủy quyền, dấu vết, cấu hình sản phẩm và rủi ro bảo mật.
4. Xác định tác động đến giao diện, dữ liệu, SIT/UAT, tài liệu đào tạo, chi phí và tiến độ.
5. Trình chủ quy trình hoặc ban chỉ đạo có thẩm quyền phê duyệt theo mức ảnh hưởng.
6. Sau khi phê duyệt, cập nhật sơ đồ, bảng bước, RACI, yêu cầu, cấu hình và test case **trong cùng một phiên bản có truy vết**.

Không tự thay sơ đồ và coi như tất cả bộ phận đã đồng ý. Tài liệu to-be là **baseline vận hành**, cần phiên bản, ngày hiệu lực, quyết định và danh mục thay đổi.

## 15. Tổ chức chuyển đổi để quy trình đích vận hành thật

Thiết kế hợp lý về logic vẫn có thể thất bại tại go-live nếu nhân viên không hiểu ai phải nhận việc tiếp theo hoặc dữ liệu đầu kỳ không đúng. Vì vậy cần chuyển thiết kế thành công việc chuẩn bị thực tế:

| Chuẩn bị | Hoạt động cụ thể | Bằng chứng sẵn sàng |
| --- | --- | --- |
| **Cấu hình và quyền** | Cấp role theo RACI và phạm vi pháp nhân/kho | Kiểm thử quyền tạo, duyệt, hủy, ghi sổ và kiểm soát SoD |
| **Dữ liệu** | Làm sạch NCC, vật tư, kho, đơn vị tính; chuyển PO mở và công nợ | Báo cáo đối soát, chủ dữ liệu ký xác nhận |
| **Tích hợp** | Diễn tập gửi/nhận, lỗi, trùng, mất kết nối, nhận trễ | Log, mã tham chiếu và báo cáo đối soát nguồn–đích |
| **Đào tạo theo vai trò** | Người đề nghị, người duyệt, kho, AP thực hành đúng bước | Key user hoàn thành kịch bản và biết xử lý ngoại lệ |
| **Cutover** | Chốt thời điểm khóa hệ cũ, nạp số dư, mở giao dịch trên ERP mới | Runbook, diễn tập và biên bản go/no-go |
| **Hypercare** | Phân loại sự cố theo vai trò/nghiệp vụ/hệ thống; chủ sở hữu và chuyển cấp | Kênh hỗ trợ, danh mục lỗi, đầu mối xử lý, tiêu chí bàn giao |

Đặc biệt phải đào tạo **bàn giao giữa các bộ phận**, vì mỗi phòng ban có thể thực hiện đúng phần mình nhưng luồng đầu-cuối vẫn đứt. Một buổi UAT có đại diện Mua hàng, Kho và AP chạy trọn P2P thường phát hiện vấn đề tốt hơn các demo riêng từng màn hình.

## 16. Mẫu tài liệu to-be có thể dùng trong dự án

Một bộ đặc tả tối thiểu cho mỗi quy trình:

```text
PROCESS_ID / PROCESS_NAME:
Mục tiêu kinh doanh và chỉ số đo:
Phạm vi: pháp nhân / địa điểm / nhóm người dùng / giai đoạn:
Điểm bắt đầu / điều kiện kết thúc:
Process owner và cấp phê duyệt:
Các vai trò, hệ thống, danh mục dữ liệu nguồn:
Đường đi chuẩn (flow ID, step ID):
Từng bước:
  - Trigger, actor R, accountable A
  - Input/nguồn dữ liệu
  - Business rule/điều kiện và thời gian phục vụ
  - Output, trạng thái hoàn tất, người nhận bàn giao
  - Ngoại lệ, quyền kiểm soát, log và chứng cứ
Điểm bàn giao liên phòng ban và liên hệ thống:
Đường đi ngoại lệ và cơ chế xử lý case treo:
RACI và ma trận quyền:
Danh mục dữ liệu / mapping / tích hợp / báo cáo:
Fit–gap, giả định, quyết định còn mở:
Yêu cầu và mã SIT/UAT truy vết:
Điều kiện nghiệm thu:
Người xác nhận và phiên bản phê duyệt:
Rủi ro còn lại / kế hoạch xử lý:
```

Mỗi dòng trống cần người phụ trách bổ sung. Nếu vẫn chưa có quyết định, ghi **Pending**, chủ sở hữu, tác động và hạn giải quyết thay vì tự điền một giả định như kết luận cuối.

## 17. Bài tập thực hành: sửa một thiết kế thiếu điểm bàn giao

### Đề bài

Một doanh nghiệp đang thiết kế quy trình mua 80 chiếc linh kiện, đơn giá **120.000 đồng/chiếc**, chưa xét thuế hoặc chiết khấu. Quy trình đích nháp chỉ có ba ô: **“Mua hàng đặt hàng → Kho nhập hàng → Kế toán nhận hóa đơn”**.

Dữ kiện bổ sung:

- Bộ phận sử dụng tạo đề nghị **PR-20** cho 80 chiếc; quản lý được ủy quyền phải duyệt trước khi Mua hàng phát hành **PO-20**.
- PO-20 có giá trị **9.600.000 đồng**. Kho nhận hai đợt: **GR-21: 50 chiếc**, **GR-22: 30 chiếc**; tất cả đều đạt kiểm tra.
- Nhà cung cấp gửi bản nháp hóa đơn **85 chiếc × 120.000 đồng = 10.200.000 đồng** dù tổng thực nhận là 80 chiếc; **dung sai số lượng bằng 0** trong bài tập.
- Sau khi sai lệch được báo cho nhà cung cấp, hóa đơn đúng có **80 chiếc, 9.600.000 đồng**, chưa thanh toán.
- Bên Kho và AP dùng các màn hình hoặc hệ thống khác nhau; có thể phát sinh thông điệp nhập kho gửi lặp lại khi kết nối chậm.
- Từng bộ phận được cấp quyền phù hợp; nhân viên Mua hàng không được tự phê duyệt PR do chính mình lập nếu quy định yêu cầu duyệt độc lập.

**Yêu cầu:**

1. Thiết kế ít nhất **sáu bước** từ PR đến ghi công nợ; tại mỗi bước ghi người thực hiện, người duyệt khi cần, dữ liệu vào/ra và người nhận bàn giao.
2. Tính PO còn mở sau GR-21 và sau GR-22. Kế toán có được ghi ngay hóa đơn nháp 85 chiếc khi dung sai bằng 0 không? Tại sao?
3. Đề xuất xử lý hai nhánh ngoại lệ: hóa đơn vượt lượng nhận và thông điệp GR-21 được gửi lại.
4. Nêu **ba quy tắc phân quyền/kiểm soát** tại điểm duyệt PR, xác nhận GR và ghi công nợ.
5. Viết hai kịch bản **SIT** và hai kịch bản **UAT** với bằng chứng nghiệm thu phù hợp.
6. Cho biết những tài liệu nào cần cập nhật nếu doanh nghiệp bổ sung một kho thứ hai vào cùng đợt triển khai.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Các bước tối thiểu:** BU tạo PR-20 → người có thẩm quyền duyệt → Mua hàng phát hành PO-20 → Kho nhận 50 → Kho nhận 30 → AP đối chiếu hóa đơn và sai lệch → AP ghi công nợ 9.600.000 sau khi có hóa đơn hợp lệ. Mỗi bước cần chứng từ, người chịu trách nhiệm, trạng thái và nơi chuyển tiếp; có thể thêm bước kiểm tra chất lượng hoặc duyệt PO nếu chính sách yêu cầu.

**2. Số lượng:** sau GR-21 còn `80 − 50 = 30 chiếc`; sau GR-22 còn `80 − 50 − 30 = 0 chiếc`. Giá trị PO/hóa đơn hợp lệ = `80 × 120.000 = 9.600.000 đồng`. Hóa đơn nháp 85 vượt **5 chiếc**, tương đương `5 × 120.000 = 600.000 đồng`. Với dung sai số lượng 0, **giữ chờ xử lý**, không ghi công nợ theo bản sai.

**3. Ngoại lệ:** AP ghi lý do giữ hóa đơn và chuyển cho người xử lý theo chính sách; chỉ nhận bản đúng 80 chiếc hoặc phương án được duyệt hợp lệ. Khi nhận lại **cùng ID sự kiện GR-21**, hệ thống đối chiếu và không tăng tồn thêm 50 chiếc.

**4. Quyền:** người thiếu quyền không tự duyệt PR; nhân viên kho chỉ được ghi nhận hàng ở kho được phân quyền và có bằng chứng thực nhận; AP không sửa phiếu kho để làm khớp hóa đơn, việc ghi sổ phải qua quy tắc đối chiếu và phê duyệt phù hợp.

**5. SIT:** gửi lại GR-21 không nhân đôi tồn; GR-21/GR-22 đồng bộ đủ sang AP với PO còn mở chính xác. **UAT:** từ PR được duyệt đến PO và nhận hai đợt; hóa đơn 85 chiếc bị giữ và bản 80 chiếc ghi phải trả 9,6 triệu. Bằng chứng gồm mã tham chiếu PR/PO/GR/IV, log, trạng thái, báo cáo tồn, danh sách lỗi và AP/GL.

**6. Thay đổi phạm vi:** cập nhật sơ đồ to-be và đường bàn giao, ma trận phân quyền theo kho, dữ liệu danh mục/tồn kho đầu kỳ, giao diện, SIT/UAT, đào tạo, cutover và dự toán nguồn lực, chi phí, tiến độ; trình phê duyệt thay đổi theo mức ảnh hưởng.

</details>

## 18. Checklist chốt thiết kế to-be

- [ ] Mục tiêu và kết quả kinh doanh có chủ sở hữu và chỉ số đo rõ ràng.
- [ ] Phạm vi quy trình, pháp nhân, địa điểm, vai trò, giai đoạn, điểm bắt đầu và kết thúc đã được xác nhận.
- [ ] Từng bước có ID, trigger, người thực hiện, người chịu trách nhiệm, dữ liệu vào/ra và trạng thái hoàn thành.
- [ ] Từng điểm bàn giao xác định bên phát, bên nhận, chứng từ, khóa tham chiếu, cách xác nhận và xử lý lỗi.
- [ ] Có đường đi chuẩn và các ngoại lệ quan trọng: từ chối, sửa, chờ, nhận từng phần, hóa đơn lệch, hủy và xử lý trùng.
- [ ] Phân quyền và phân tách nhiệm vụ theo hành động lẫn phạm vi dữ liệu đã được rà soát.
- [ ] Nguồn dữ liệu, mapping, kỳ hạch toán, ngày hiệu lực và cơ chế đối soát đã được xác định.
- [ ] Mỗi điểm fit–gap có phương án, giả định, người quyết định và trạng thái phê duyệt.
- [ ] Thiết kế có mã truy vết tới yêu cầu, cấu hình, tích hợp, test case và bằng chứng nghiệm thu.
- [ ] Đại diện nghiệp vụ các phòng ban đã walkthrough các trường hợp chuẩn và ngoại lệ.
- [ ] Chủ quy trình cùng các bên có thẩm quyền đã duyệt phiên bản thiết kế; quyết định còn mở có hạn giải quyết.
- [ ] Kế hoạch chuẩn bị dữ liệu, đào tạo, cutover và hỗ trợ sau go-live thể hiện cách vận hành quy trình mới.

**Điểm cốt lõi:** một quy trình to-be cho ERP có thể triển khai và nghiệm thu khi mỗi bước trả lời rõ **ai xử lý – xử lý cái gì – theo quy tắc nào – kết quả bàn giao cho ai – chứng cứ ở đâu – ngoại lệ được giải quyết thế nào**. Cách đặc tả này nối mục tiêu kinh doanh với thiết kế, phân quyền, tích hợp, di chuyển dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống, giúp doanh nghiệp vận hành quy trình đích nhất quán sau go-live.

