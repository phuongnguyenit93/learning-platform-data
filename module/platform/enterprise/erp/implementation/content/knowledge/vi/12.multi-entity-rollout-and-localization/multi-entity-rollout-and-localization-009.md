# Lập kịch bản chuyển đổi so le khi hai pháp nhân còn trao đổi đơn hàng và công nợ

## 1. Bối cảnh và mục tiêu học tập

Trong **ERP_IMPLEMENTATION**, triển khai nhiều pháp nhân thường không thể chuyển toàn bộ doanh nghiệp sang ERP mới cùng một ngày. Mỗi pháp nhân có thể khác nhau về mức sẵn sàng dữ liệu, quy trình, lịch tài chính, yêu cầu bản địa hóa, nhân sự và hệ thống tích hợp. Doanh nghiệp vì vậy có thể chọn **rollout so le** (*staggered rollout*): đưa từng pháp nhân vào vận hành theo các đợt, trong khi các pháp nhân còn lại tiếp tục dùng hệ thống cũ.

Khó khăn xuất hiện khi hai pháp nhân vẫn giao dịch với nhau trong giai đoạn chuyển tiếp. Ví dụ, **TM01** đã go-live ERP mới và bán hàng cho **TM02**, trong khi TM02 vẫn dùng ERP cũ để tạo đơn mua, nhận hàng và ghi nhận công nợ phải trả. Một giao dịch liên công ty lúc này có thể đi qua hai nền tảng, hai quy trình phê duyệt và hai sổ kế toán. Nếu không thiết kế trước, đơn hàng có thể bị tạo hai lần, phiếu giao nhận không khớp, hóa đơn của TM01 không được ghi nhận đúng ở TM02 hoặc số dư phải thu/phải trả liên công ty bị lệch.

Rollout so le do đó cần thiết kế **một quy trình liên công ty hoạt động xuyên suốt trong thời kỳ cùng tồn tại hệ thống** (*coexistence*), đồng thời có cách chuyển quyền xử lý khi pháp nhân thứ hai go-live. Mỗi pháp nhân phải giữ được quyền sở hữu dữ liệu và chứng từ kế toán của mình; hệ thống tích hợp phải bảo toàn quan hệ giữa chứng từ bán của bên cung cấp và chứng từ mua của bên nhận.

Sau bài học, người học có thể:

- Xác định điều kiện lựa chọn thứ tự rollout khi các pháp nhân vẫn có giao dịch mua bán và công nợ nội bộ.
- Thiết kế luồng đơn hàng, giao nhận, hóa đơn và AR/AP liên công ty khi một bên dùng ERP mới, bên kia còn dùng ERP cũ.
- Phân định hệ thống nguồn, chủ sở hữu chứng từ, mã tham chiếu và trách nhiệm xử lý lỗi ở mỗi pháp nhân.
- Lập kế hoạch cutover cho giao dịch đang mở, hàng đang đi đường, hóa đơn chưa ghi sổ và số dư công nợ liên công ty.
- Xây dựng kiểm thử SIT/UAT, đối soát hai chiều và tiêu chí go/no-go cho từng đợt.
- Chuyển luồng tích hợp từ mô hình một bên mới/một bên cũ sang mô hình cả hai bên dùng ERP mới mà không tạo giao dịch trùng hoặc mất dấu vết.

Bài sử dụng tình huống minh họa TM01 bán hàng cho TM02. Các mã, số tiền và quy tắc được nêu để giải thích cách thiết kế; doanh nghiệp phải thay bằng cấu trúc pháp nhân, hợp đồng liên công ty, chính sách kế toán, thuế và quy định địa phương thực tế.

## 2. Rollout so le và giai đoạn cùng tồn tại hệ thống

### 2.1. Mô hình hai đợt

Giả sử tập đoàn có hai pháp nhân:

- **TM01:** pháp nhân bán hàng nội bộ, được triển khai ERP mới trước.
- **TM02:** pháp nhân mua hàng nội bộ, tiếp tục dùng ERP cũ trong giai đoạn đầu.
- Hai bên trao đổi đơn hàng, giao nhận, hóa đơn và thanh toán công nợ liên công ty.

```mermaid
flowchart TD
    subgraph W1["Đợt 1: TM01 go-live trước"]
        A1["TM01: ERP mới"] <-->|"Đơn hàng, giao nhận, hóa đơn, AR/AP references"| B1["TM02: ERP cũ"]
    end
    W1 --> ST["Giai đoạn cùng tồn tại: đối soát liên công ty và xử lý giao dịch mở"]
    subgraph W2["Đợt 2: TM02 go-live"]
        A2["TM01: ERP mới"] <-->|"Luồng liên công ty qua tích hợp đã chuyển tuyến"| B2["TM02: ERP mới"]
    end
    ST --> W2
```

Trong đợt 1, TM01 ghi nhận giao dịch bán trên ERP mới; TM02 ghi nhận giao dịch mua trên ERP cũ. Trong đợt 2, TM02 chuyển sang ERP mới, nhưng TM01 vẫn tiếp tục vận hành trên hệ thống mới. Luồng liên công ty phải chuyển từ **ERP mới ↔ ERP cũ** sang **ERP mới ↔ ERP mới**.

### 2.2. Không có một hệ thống “sở hữu tất cả” chứng từ

Mỗi pháp nhân chịu trách nhiệm với sổ kế toán và chứng từ của mình:

| Đối tượng nghiệp vụ | Chủ sở hữu nghiệp vụ | Ví dụ hệ thống trong đợt 1 |
| --- | --- | --- |
| Đơn mua liên công ty (intercompany PO) | Pháp nhân mua – TM02 | ERP cũ TM02 |
| Đơn bán liên công ty (intercompany SO) | Pháp nhân bán – TM01 | ERP mới TM01 |
| Phiếu xuất/giao hàng | Pháp nhân bán – TM01 | ERP mới TM01 hoặc hệ thống kho được chỉ định |
| Phiếu nhận hàng | Pháp nhân mua – TM02 | ERP cũ TM02 hoặc WMS thuộc TM02 |
| Hóa đơn bán và khoản phải thu | Pháp nhân bán – TM01 | ERP mới TM01 |
| Hóa đơn mua và khoản phải trả | Pháp nhân mua – TM02 | ERP cũ TM02 |
| Thanh toán | Pháp nhân trả tiền | Hệ thống ngân hàng/ERP của pháp nhân trả |

Một nền tảng tích hợp có thể vận chuyển thông điệp và lưu trạng thái truyền nhận, nhưng không vì thế trở thành chủ sở hữu kế toán của chứng từ. **TM01 phải chịu trách nhiệm số liệu doanh thu và AR của TM01; TM02 chịu trách nhiệm AP và ghi nhận mua của TM02** theo chính sách được duyệt.

### 2.3. Tách ba khái niệm khi lập kế hoạch

- **Ngày go-live của pháp nhân:** thời điểm pháp nhân bắt đầu ghi nhận giao dịch mới trên ERP mới theo phạm vi đã duyệt.
- **Ngày chuyển tuyến tích hợp:** thời điểm thông điệp mới được gửi đến endpoint của ERP mới thay cho ERP cũ, hoặc ngược lại.
- **Ngày chuyển dữ liệu:** thời điểm chốt, trích xuất, nạp và đối soát dữ liệu mở/số dư của pháp nhân.

Ba ngày này có thể khác nhau. Nếu đổi endpoint trước khi ERP mới sẵn sàng, giao dịch có thể bị treo. Nếu go-live nhưng vẫn gửi đơn vào ERP cũ, hai hệ thống có thể cùng tạo chứng từ. Kế hoạch phải chỉ rõ từng thời điểm và người cho phép chuyển tuyến.

## 3. Chọn thứ tự rollout dựa trên quan hệ phụ thuộc giữa pháp nhân

Không nên chọn pháp nhân go-live trước chỉ vì quy mô nhỏ hoặc ban lãnh đạo muốn thử nghiệm. Cần phân tích **mức sẵn sàng riêng của từng pháp nhân** và **ảnh hưởng của pháp nhân đó tới mạng lưới giao dịch liên công ty**.

### 3.1. Tiêu chí lựa chọn pháp nhân đi trước

| Tiêu chí | Câu hỏi thẩm định |
| --- | --- |
| Độ sẵn sàng dữ liệu | Danh mục khách hàng/nhà cung cấp liên công ty, tồn kho, đơn mở và số dư AR/AP đã làm sạch, đối soát? |
| Mức ổn định quy trình | Quy trình mua, bán, kho, tài chính và ngoại lệ đã được thống nhất? |
| Mức phức tạp liên công ty | Pháp nhân có nhiều đối tác nội bộ, nhiều loại tiền, nhiều tuyến giao hàng hoặc nhiều cơ chế giá chuyển nhượng? |
| Năng lực đội ngũ | Chủ quy trình, kế toán, IT, data owner và key user có đủ thời gian tham gia? |
| Bản địa hóa | Chart of accounts, thuế, hóa đơn điện tử, kỳ tài chính, ngôn ngữ và báo cáo pháp định đã được xác nhận? |
| Phụ thuộc hệ thống | Pháp nhân có kết nối WMS, ngân hàng, cổng hóa đơn hoặc hệ thống tập đoàn nào chưa sẵn sàng? |
| Khả năng hỗ trợ | Có thể vận hành tích hợp với pháp nhân còn dùng ERP cũ và hỗ trợ đối soát mỗi ngày? |
| Rủi ro gián đoạn | Nếu pháp nhân này gặp lỗi, bao nhiêu đơn vị khác bị ảnh hưởng và có phương án dự phòng? |

Pháp nhân có quy mô nhỏ chưa chắc là lựa chọn đầu tiên tốt nếu nó là **đầu mối phát sinh phần lớn đơn hàng liên công ty** hoặc có dữ liệu chưa sạch. Một pháp nhân có quy trình chuẩn, ít ngoại lệ, đội ngũ sẵn sàng và quan hệ tích hợp được kiểm thử có thể phù hợp hơn.

### 3.2. Phân tích đồ thị phụ thuộc

Với nhiều pháp nhân, lập bản đồ ai bán cho ai, ai mua từ ai, luồng hàng và luồng công nợ đi qua đâu. Mỗi quan hệ liên công ty là một cạnh có thể ảnh hưởng tới thứ tự rollout.

| Quan hệ | Pháp nhân cung cấp | Pháp nhân nhận | Dữ liệu cần nối |
| --- | --- | --- | --- |
| IC-01 | TM01 | TM02 | Đơn bán ↔ đơn mua, giao hàng ↔ nhận hàng, AR ↔ AP |
| IC-02 | TM02 | TM03 | Đơn bán ↔ đơn mua, giao hàng ↔ nhận hàng, AR ↔ AP |
| IC-03 | TM03 | TM01 | Đơn bán ↔ đơn mua, giao hàng ↔ nhận hàng, AR ↔ AP |

Nếu TM01 go-live trước TM02 và TM03, đội dự án phải kiểm thử đồng thời các kết nối mới–cũ tới hai pháp nhân. Nếu TM02 go-live sau TM01 nhưng trước TM03, tuyến IC-01 chuyển sang mới–mới trong khi IC-02 vẫn mới–cũ. **Mỗi cạnh cần một trạng thái tích hợp và chủ sở hữu**, không chỉ mỗi pháp nhân có một dòng trạng thái go-live.

### 3.3. Không để thứ tự rollout tạo “điểm mù” kiểm soát

Trước khi chọn đợt đầu, cần xác định ai xử lý khi:

- Bên mua đã gửi PO nhưng bên bán chưa nhận được SO.
- Bên bán đã xuất hàng nhưng bên mua chưa ghi nhận phiếu nhận.
- Bên bán đã lập hóa đơn nhưng bên mua chưa nhận/ghi nhận AP.
- Một bên đổi mã hàng, đơn vị tính hoặc tài khoản đối tác.
- Một bên đã go-live nhưng bên còn lại chưa thể nâng cấp giao diện.

Nếu không có quy tắc xử lý và đối soát, việc chuyển một pháp nhân có thể làm gián đoạn hoạt động của pháp nhân chưa chuyển.

## 4. Thiết kế luồng liên công ty trong giai đoạn một bên mới, một bên cũ

### 4.1. Luồng giao dịch chuẩn

Tình huống minh họa:

- TM02 cần mua **100 chiếc** hàng IC-08 từ TM01.
- Đơn giá liên công ty là **500.000 VND/chiếc**; tổng giá trị **50.000.000 VND**.
- TM02 tạo PO-IC-01 trên ERP cũ.
- TM01 nhận đơn qua tích hợp và tạo SO-IC-01 trên ERP mới.
- TM01 giao hàng; TM02 xác nhận nhận hàng.
- TM01 phát hành hóa đơn liên công ty; TM02 ghi nhận hóa đơn và AP.
- Bỏ qua thuế, chiết khấu, cước và chênh lệch tỷ giá trong phép tính minh họa.

```mermaid
sequenceDiagram
    participant B as TM02 - ERP cũ
    participant I as Integration Hub
    participant A as TM01 - ERP mới
    B->>I: PO-IC-01: 100 chiếc, 50 triệu
    I->>A: Thông điệp đơn mua + mã tham chiếu
    A->>A: Tạo SO-IC-01 và xác nhận điều kiện bán
    A-->>I: Xác nhận SO-IC-01 / ngày giao dự kiến
    I-->>B: Trả mã liên kết và trạng thái xác nhận
    A->>I: Thông tin giao hàng / chứng từ xuất
    I->>B: Thông điệp giao hàng
    B->>B: Kiểm đếm và ghi phiếu nhận
    B-->>I: Xác nhận số lượng nhận
    I-->>A: Kết quả nhận của TM02
    A->>I: Hóa đơn bán liên công ty
    I->>B: Hóa đơn và tham chiếu PO/nhận
    B->>B: Đối chiếu và ghi nhận AP
    B-->>I: Kết quả ghi nhận / sai lệch
    I-->>A: Trạng thái đối soát liên công ty
```

Sơ đồ mô tả luồng dữ liệu và phản hồi, không bắt buộc mọi ERP dùng cùng cơ chế đồng bộ. Có thể dùng API, EDI, middleware hoặc quy trình nhập file có kiểm soát. Dù công nghệ khác nhau, các bên vẫn phải duy trì **mã tham chiếu, trạng thái và trách nhiệm xử lý**.

### 4.2. Hợp đồng dữ liệu giữa hai pháp nhân

Mỗi thông điệp liên công ty nên xác định tối thiểu:

| Nhóm | Trường dữ liệu | Ý nghĩa |
| --- | --- | --- |
| Định danh | Pháp nhân bán/mua, mã quan hệ liên công ty, mã giao dịch nguồn | Xác định hai bên và quan hệ nghiệp vụ |
| Chứng từ | Mã PO bên mua, mã SO bên bán, dòng chứng từ, phiên bản/thay đổi | Nối hai chứng từ tương ứng |
| Hàng hóa | Mã chuẩn, mã hàng nội bộ mỗi bên, mô tả, đơn vị tính và quy đổi | Tránh sai mã hoặc số lượng |
| Giao nhận | Kho, địa điểm, ngày giao dự kiến, ngày xuất thực, ngày nhận thực, số lượng | Đối chiếu hàng đang đi đường và hàng đã nhận |
| Giá trị | Đơn giá, tiền tệ, điều kiện giá, chiết khấu/cước theo thỏa thuận | Đối chiếu doanh thu, tồn kho, giá vốn và công nợ |
| Thuế/bản địa hóa | Mã thuế, thông tin hóa đơn, ngày thuế và pháp nhân phát hành | Tuân thủ yêu cầu của từng pháp nhân/jurisdiction |
| Trạng thái | Đã gửi, đã nhận, đã xác nhận, bị giữ, từ chối, đã ghi sổ | Theo dõi luồng và lỗi |
| Kỹ thuật | Event ID, correlation ID, thời điểm phát/gửi/nhận, số lần gửi | Chống trùng, truy vết và gửi lại an toàn |

Một mã hàng có thể là `IC-08` ở TM01 và `MAT-208` ở TM02. Bảng mapping phải xác định đó là cùng một mặt hàng, cùng quy cách và cùng đơn vị quy đổi. Không dùng tên hiển thị để tự ghép đối tượng nếu chưa có chủ dữ liệu xác nhận.

### 4.3. Mỗi bên giữ chứng từ của mình, dùng tham chiếu chung để đối soát

Ví dụ:

| Chứng từ | TM02 – bên mua | TM01 – bên bán | Liên kết |
| --- | --- | --- | --- |
| Đơn hàng | PO-IC-01 | SO-IC-01 | IC-REF-001 |
| Giao nhận | Phiếu nhận GR-B-01 | Phiếu xuất DN-A-01 | IC-REF-001 + dòng hàng |
| Hóa đơn | Hóa đơn mua AP-B-01 | Hóa đơn bán AR-A-01 | IC-REF-001 + số hóa đơn |
| Công nợ | AP TM02 | AR TM01 | Pháp nhân đối tác + tiền tệ + chứng từ |

Mã tham chiếu chung không thay thế số chứng từ pháp định của từng bên. Nó là khóa liên kết để đối chiếu. Hóa đơn phải được phát hành, nhận và ghi nhận theo quy trình của pháp nhân tương ứng.

## 5. Quản trị dữ liệu chủ và bản địa hóa giữa các pháp nhân

### 5.1. Phân biệt dữ liệu dùng chung và dữ liệu riêng từng pháp nhân

| Loại dữ liệu | Có thể dùng chung | Cần kiểm soát riêng theo pháp nhân |
| --- | --- | --- |
| Danh mục hàng | Mã chuẩn, mô tả, quy cách, nhóm hàng nếu được quản trị tập trung | Mã nội bộ, trạng thái mua/bán, tài khoản tồn/giá vốn, đơn vị/kho được phép |
| Đối tác liên công ty | Mã nhóm hoặc mã quan hệ liên công ty | Vendor/customer account, thông tin thuế, tài khoản thanh toán và điều khoản |
| Đơn vị tính | Mã đơn vị chuẩn và hệ số quy đổi đã duyệt | Đơn vị được dùng trên chứng từ và độ chính xác |
| Giá liên công ty | Bảng giá/transfer pricing theo thỏa thuận | Đồng tiền, ngày hiệu lực, chính sách giá và phê duyệt của từng bên |
| Tài khoản kế toán | Nguyên tắc mapping tập đoàn | Chart of accounts, tài khoản pháp định và sổ địa phương |
| Thuế và hóa đơn | Nguyên tắc dữ liệu chung nếu có | Mã số thuế, quy tắc thuế, hóa đơn điện tử, ngày và định dạng pháp định |
| Lịch tài chính | Lịch báo cáo tập đoàn | Kỳ kế toán, lịch nghỉ, kỳ thuế và thời hạn báo cáo địa phương |
| Người dùng/role | Nguyên tắc vai trò và chính sách bảo mật | Người dùng, phạm vi pháp nhân, kho, đơn vị và thẩm quyền địa phương |

Không giả định hai pháp nhân cùng quốc gia sẽ có cấu hình thuế, sổ kế toán hoặc quyền như nhau. Ngược lại, nếu hai pháp nhân cùng dùng một danh mục chuẩn, cần có chủ sở hữu và quy tắc thay đổi để tránh một bên sửa dữ liệu làm hỏng giao dịch của bên còn lại.

### 5.2. Mô hình quản trị mã đối tác liên công ty

Trong ERP của TM01, TM02 có thể được quản lý như một customer; trong ERP của TM02, TM01 có thể là vendor. Hai bản ghi có vai trò khác nhau nhưng phải nối tới **cùng quan hệ pháp nhân**.

Bảng mapping nên chứa:

- Mã pháp nhân tập đoàn và mã pháp nhân ERP từng bên.
- Mã customer của bên bán và mã vendor của bên mua.
- Mã số thuế/đăng ký pháp nhân theo phạm vi được phép lưu.
- Đồng tiền giao dịch, điều khoản thanh toán và tài khoản đối chiếu.
- Mã tham chiếu liên công ty, hiệu lực và trạng thái.
- Người phê duyệt thay đổi và ngày hiệu lực.

Thay đổi thông tin thanh toán, mã số thuế hoặc trạng thái pháp nhân phải qua xác minh và phê duyệt. Không để một thông điệp đơn hàng tự động ghi đè dữ liệu ngân hàng hoặc thông tin pháp lý của đối tác.

### 5.3. Bản địa hóa và nguyên tắc tập đoàn

Các cấu hình cần xác định ở cả cấp tập đoàn và cấp pháp nhân:

- Chart of accounts và mapping tài khoản hợp nhất.
- Tiền tệ chức năng, tiền tệ giao dịch và quy tắc tỷ giá.
- Thuế, hóa đơn điện tử, số hóa đơn, ngày ghi nhận và nghĩa vụ báo cáo.
- Ngôn ngữ, định dạng ngày, múi giờ và lịch làm việc.
- Kỳ tài chính, khóa/mở kỳ và quy tắc điều chỉnh.
- Quy định lưu trữ chứng từ và quyền truy cập dữ liệu.
- Chính sách giá chuyển nhượng (*transfer pricing*) và hồ sơ liên quan nếu áp dụng.

Không dùng một cấu hình toàn cầu để ghi đè các yêu cầu địa phương. Cần có **nguyên tắc tập đoàn**, **phần cấu hình địa phương** và **người có thẩm quyền phê duyệt ngoại lệ**. Những kết luận về thuế, hóa đơn và kế toán phải được chuyên gia có thẩm quyền của pháp nhân xác nhận theo quy định hiện hành.

## 6. Xử lý giao dịch đang mở khi rollout từng pháp nhân

Đây là điểm quyết định thành công của rollout so le. Không thể chỉ chuyển danh mục và số dư tổng rồi bỏ qua các đơn hàng, phiếu giao nhận và hóa đơn đang ở giữa vòng đời.

### 6.1. Nguyên tắc xử lý

1. **Chỉ có một hệ thống được phép tạo hoặc tiếp tục xử lý chứng từ của một pháp nhân tại một thời điểm**, theo phạm vi và thời điểm đã chốt.
2. Chứng từ của pháp nhân bán và pháp nhân mua là hai bản ghi khác nhau, nhưng phải có mã tham chiếu nối được với nhau.
3. Giao dịch đang mở phải có quyết định: tiếp tục trên hệ thống cũ, chuyển sang hệ thống mới, hoàn tất trước cutover hoặc hủy/tạo lại có kiểm soát.
4. Không chuyển cả chứng từ đã ghi sổ và lại nạp số dư tương ứng như giao dịch mở lần nữa.
5. Ngày nghiệp vụ, ngày ghi sổ, ngày gửi/nhận thông điệp và ngày cutover phải được lưu riêng khi khác nhau.
6. Có biên bản xác nhận giao dịch mở giữa hai pháp nhân trước và sau mỗi đợt.

### 6.2. Ma trận xử lý theo trạng thái chứng từ

| Trạng thái tại cutover | Ví dụ | Quyết định cần thiết |
| --- | --- | --- |
| PO/SO đã duyệt, chưa giao hàng | PO-IC-01 đã phát hành, chưa có phiếu xuất | Giữ trên hệ thống cũ tới khi hoàn tất hoặc chuyển phần còn mở sang ERP mới; tạo đúng chứng từ đối ứng, không tạo đơn mới trùng |
| Đã giao một phần | TM01 đã giao 60/100, TM02 đã nhận 60 | Chuyển số lượng đã giao/nhận và 40 còn mở; giữ liên kết giữa các chứng từ và lô |
| Hàng đã xuất, đang đi đường | TM01 đã ghi xuất, TM02 chưa nhận | Xác định quyền sở hữu và cách ghi nhận hàng đang đi đường theo điều kiện giao hàng/chính sách; không coi là tồn ở cả hai bên |
| Đã nhận hàng, chưa có hóa đơn | TM02 đã nhận 100, TM01 chưa lập hoặc chưa gửi hóa đơn | Giữ trạng thái nhận chưa hóa đơn; chuyển dữ liệu đủ để AP tiếp tục đối chiếu |
| Hóa đơn đã phát hành, bên mua chưa ghi nhận | TM01 đã ghi AR, TM02 đang chờ xử lý AP | Chuyển hóa đơn/chứng từ chờ với tham chiếu gốc; tránh tạo lại hóa đơn hoặc bỏ sót công nợ |
| Hóa đơn đã ghi sổ hai bên, chưa thanh toán | AR TM01 và AP TM02 còn mở | Chuyển số dư mở theo chứng từ, tiền tệ, ngày đến hạn và trạng thái; không tạo lại doanh thu/chi phí |
| Thanh toán đã khởi tạo, chưa xác nhận ngân hàng | Lệnh chuyển tiền đang chờ | Xác minh trạng thái ngân hàng và chủ thể xử lý; không phát lệnh lần hai chỉ vì đổi ERP |
| Có credit note/return đang xử lý | Hàng trả đã gửi nhưng chưa nhận hoặc chưa giảm công nợ | Chuyển trạng thái, số lượng, giá trị và trách nhiệm xử lý còn lại |

### 6.3. Quyết định cụ thể cho đơn hàng đang mở

Với một PO/SO liên công ty chưa hoàn tất, có ba cách xử lý phổ biến:

- **Giữ và hoàn tất trên hệ thống cũ:** phù hợp nếu giao dịch gần hoàn tất, dữ liệu đầy đủ và không kéo dài quá lâu. Cần khóa việc tạo chứng từ trùng trên hệ thống mới.
- **Chuyển trạng thái còn mở sang hệ thống mới:** phù hợp nếu còn nhiều bước và hệ thống mới đã sẵn sàng. Phải chuyển số lượng đã giao/nhận, số còn lại, giá, ngày, tham chiếu và trạng thái duyệt.
- **Đóng/hủy có kiểm soát và tạo lại:** chỉ dùng khi được hai bên phê duyệt, chứng từ cũ được lưu dấu vết và bảo đảm không phát sinh giao dịch kép hoặc thay đổi ngày/giá trị pháp lý.

Không nên chọn cách xử lý chỉ dựa vào việc “dễ nhập dữ liệu”. Cần xem điều kiện giao hàng, quyền sở hữu hàng, trạng thái hóa đơn, kỳ kế toán và nghĩa vụ thuế của hai pháp nhân.

## 7. Cutover đợt 1: TM01 go-live, TM02 còn dùng ERP cũ

### 7.1. Trước go-live TM01

Cần xác nhận:

- TM01 đã hoàn tất thiết kế quy trình bán liên công ty, giao hàng, xuất hóa đơn và ghi AR.
- TM02 vẫn có thể tạo PO, xác nhận nhận hàng và ghi AP trên ERP cũ.
- Danh mục customer/vendor đối ứng, mã hàng, đơn vị, tiền tệ, bảng giá và điều khoản thanh toán đã được ánh xạ.
- Endpoint, API, EDI hoặc cơ chế trao đổi file đã kiểm thử, có mã tham chiếu và khả năng gửi lại an toàn.
- Danh sách PO/SO mở, hàng đang đi đường, hóa đơn chưa ghi và công nợ mở được đối soát.
- Người xử lý lỗi ở cả hai pháp nhân có lịch trực và cơ chế escalations.

### 7.2. Trong cửa sổ chuyển đổi TM01

1. Chốt thời điểm dừng tạo/sửa chứng từ liên công ty trên hệ thống cũ của TM01.
2. Trích xuất các đơn hàng, giao dịch mở và số dư theo phạm vi đã duyệt.
3. Nạp dữ liệu TM01 vào ERP mới và đối soát với hệ thống cũ.
4. Kiểm tra mã customer TM02, mã hàng, giá, thuế, tiền tệ, kỳ và tài khoản.
5. Chuyển tuyến các thông điệp mới từ TM02 ERP cũ đến TM01 ERP mới.
6. Thực hiện một giao dịch kiểm tra có kiểm soát, xác nhận PO/SO và trạng thái nhận thông điệp.
7. Mở giao dịch thật sau khi đạt cổng go/no-go; giám sát giao dịch đầu tiên và đối soát hai chiều.

### 7.3. Trong giai đoạn cùng tồn tại

- TM01 ghi chứng từ bán trên ERP mới; TM02 ghi chứng từ mua trên ERP cũ.
- Giao dịch có mã tham chiếu liên công ty duy nhất; không dùng ID nội bộ làm khóa chung.
- Đối soát hằng ngày hoặc theo nhịp rủi ro đã phê duyệt: số PO, SO, giao hàng, nhận hàng, hóa đơn, AR/AP và thanh toán.
- Các sai lệch phải có người sở hữu ở đúng pháp nhân; không sửa trực tiếp chứng từ của bên kia.
- Mọi lần gửi lại thông điệp phải an toàn, không tạo giao dịch trùng.
- Ghi nhận thay đổi dữ liệu chủ và bảng giá có ngày hiệu lực.

## 8. Cutover đợt 2: TM02 chuyển sang ERP mới

Đợt 2 phức tạp hơn vì TM02 có thể đang có **đơn mua mở, hàng đang đi đường, AP chưa ghi sổ và công nợ đã ghi nhận** với TM01. Cần đảm bảo giao dịch đang chạy trên ERP mới của TM01 tiếp tục được liên kết sau khi TM02 chuyển hệ thống.

### 8.1. Các bước chuyển đổi

1. **Chốt phạm vi và thời điểm:** xác định giao dịch TM02 còn xử lý trên ERP cũ, giao dịch mới bắt đầu trên ERP mới và khoảng freeze.
2. **Đối soát với TM01:** lấy danh sách PO/SO liên công ty, hàng đã giao/nhận, hóa đơn, AR/AP và các khoản đang tranh chấp.
3. **Trích xuất dữ liệu TM02:** vendor TM01, mã hàng, đơn vị, kho, đơn mua mở, phiếu nhận, hóa đơn và số dư công nợ.
4. **Mapping sang ERP mới:** bảo toàn mã tham chiếu, trạng thái, số lượng đã nhận, số còn mở, tiền tệ, ngày và điều khoản.
5. **Nạp và kiểm tra:** không tạo lại SO ở TM01 nếu SO đó đã tồn tại trên ERP mới; chỉ cập nhật liên kết tới PO mới của TM02.
6. **Chuyển tuyến tích hợp:** ngừng gửi giao dịch mới vào ERP cũ, chuyển sang ERP mới sau khi kiểm thử endpoint và quyền.
7. **Đối soát sau mở hệ thống:** kiểm tra giao dịch đầu tiên, AR/AP, hàng đang đi đường, hóa đơn và các thông điệp trong hàng đợi.

### 8.2. Tránh tạo lại chứng từ ở bên đã go-live

Ví dụ PO-IC-01 của TM02 đã được gửi sang TM01 và đã tạo SO-IC-01 trong đợt 1. Khi TM02 go-live:

- PO-IC-01 được chuyển từ ERP cũ TM02 sang ERP mới TM02 với trạng thái và số lượng còn mở.
- SO-IC-01 tiếp tục tồn tại trên ERP mới TM01.
- Bảng mapping cập nhật internal ID của PO sang ERP mới TM02 nhưng **giữ nguyên mã tham chiếu liên công ty**.
- Không gửi lại một yêu cầu tạo đơn mới khiến TM01 tạo thêm SO thứ hai.
- Các giao dịch giao nhận/hóa đơn sau cutover dùng liên kết PO mới và SO hiện hữu.

Đây là lý do cần có **correlation ID / external reference ổn định** xuyên cả hai đợt. Nếu chỉ dựa vào số chứng từ nội bộ, khi đổi hệ thống số PO có thể thay đổi và quan hệ giữa hai bên bị đứt.

## 9. Ví dụ số liệu xuyên suốt: đối soát đơn liên công ty 100 chiếc

*Tình huống giả định; không xét thuế, chiết khấu, cước, tỷ giá hoặc điều chỉnh giá chuyển nhượng.*

TM02 đặt mua **100 chiếc** IC-08 từ TM01 với đơn giá **500.000 VND/chiếc**, tổng **50.000.000 VND**. Hàng được giao hai đợt:

| Sự kiện | Số lượng | Giá trị theo đơn giá | Hệ thống phát sinh trong đợt 1 |
| --- | ---: | ---: | --- |
| PO-IC-01 được duyệt | 100 | 50.000.000 | TM02 ERP cũ |
| SO-IC-01 được tạo | 100 | 50.000.000 | TM01 ERP mới |
| Giao/nhận đợt 1 | 60 | 30.000.000 | TM01 xuất, TM02 nhận |
| Giao/nhận đợt 2 | 40 | 20.000.000 | TM01 xuất, TM02 nhận |
| Hóa đơn liên công ty | 100 | 50.000.000 | TM01 AR, TM02 AP |

### 9.1. Kiểm tra trạng thái sau từng đợt giao

| Chỉ tiêu | Sau đợt 1 | Sau đợt 2 |
| --- | ---: | ---: |
| Số lượng PO | 100 | 100 |
| TM01 đã giao | 60 | 100 |
| TM02 đã nhận | 60 | 100 |
| Số lượng còn mở theo PO | 40 | 0 |
| Giá trị hàng đã giao/nhận | 30.000.000 | 50.000.000 |
| Giá trị hóa đơn nếu chỉ lập sau khi giao đủ | 0 | 50.000.000 |

Nếu hóa đơn được lập sau khi giao đủ, trước hóa đơn có thể tồn tại trạng thái hàng đã giao/nhận nhưng chưa hóa đơn. Nếu chính sách cho phép lập hóa đơn từng phần, thiết kế phải ghi rõ cách đối chiếu mỗi hóa đơn với từng lần giao. Không được mặc định hai pháp nhân phải lập hóa đơn cùng thời điểm nếu quy định và quy trình thực tế khác nhau; cần kiểm tra ngày phát hành, ngày nhận và ngày ghi sổ theo chính sách.

### 9.2. Đối chiếu AR và AP sau hóa đơn

Sau khi TM01 phát hành hóa đơn 50.000.000 VND và TM02 nhận/ghi nhận hóa đơn hợp lệ:

| Chỉ tiêu | TM01 – bên bán | TM02 – bên mua |
| --- | ---: | ---: |
| Giá trị hóa đơn liên công ty | 50.000.000 | 50.000.000 |
| Công nợ phát sinh | AR tăng 50.000.000 | AP tăng 50.000.000 |
| Thanh toán trong ví dụ | 0 | 0 |
| Số dư mở sau ghi nhận | AR 50.000.000 | AP 50.000.000 |

Đây là **số dư hai chiều trước thanh toán**. Nếu có thuế, khấu trừ, chênh lệch tỷ giá, chiết khấu hoặc điều chỉnh, số tiền trên hóa đơn và số dư có thể khác; phải tách phần gốc, thuế và các khoản điều chỉnh khi đối soát.

### 9.3. Đối soát không chỉ theo tổng số tiền

Hai bên cần so sánh theo từng **pháp nhân đối tác, tiền tệ, số hóa đơn, mã tham chiếu, ngày chứng từ, ngày đến hạn và trạng thái**. Tổng AR TM01 bằng tổng AP TM02 là điều kiện cần nhưng không đủ: một hóa đơn thiếu và một hóa đơn trùng có thể làm tổng vẫn bằng nhau.

Báo cáo đối soát nên có các trạng thái:

- **Matched:** khớp chứng từ, số tiền, tiền tệ và trạng thái.
- **Timing difference:** lệch thời điểm hợp lý, có chứng cứ và ngày dự kiến khớp.
- **Quantity/price mismatch:** lệch lượng hoặc giá, có người xử lý.
- **Tax/currency mismatch:** lệch thuế hoặc tiền tệ, cần kế toán địa phương xác minh.
- **Missing on seller/buyer side:** thiếu chứng từ ở một pháp nhân.
- **Duplicate:** một giao dịch được ghi nhận nhiều lần.
- **Disputed/blocked:** có tranh chấp hoặc đang chờ phê duyệt.

## 10. Xử lý hàng đang đi đường, hóa đơn và thanh toán quanh ngày cutover

### 10.1. Hàng đã xuất nhưng bên mua chưa nhận

Giả sử TM01 ghi xuất 60 chiếc vào ngày trước cutover, nhưng TM02 chỉ nhận và ghi phiếu nhập sau cutover. Hai bên cần xác định:

- Điều kiện giao hàng và thời điểm chuyển quyền sở hữu/rủi ro theo hợp đồng.
- Bên nào theo dõi hàng đang đi đường và giá trị liên quan.
- Chứng từ xuất của TM01 đã ghi sổ hay mới ở trạng thái nháp.
- TM02 nhận hàng trên ERP cũ hay ERP mới tùy ngày go-live và quy tắc cutover.
- Thông điệp nhận có liên kết với đúng lần xuất và không làm tăng tồn hai lần.

Không tự động coi hàng đang đi đường là tồn kho của bên bán hoặc bên mua chỉ dựa vào trạng thái vận chuyển. Kế toán hai pháp nhân phải xác nhận cách ghi nhận theo điều kiện giao hàng, chính sách kế toán và quy định áp dụng.

### 10.2. Hóa đơn phát hành trước, ghi nhận sau

Nếu TM01 đã phát hành hóa đơn trước khi TM02 go-live nhưng TM02 chưa ghi nhận AP, khi chuyển dữ liệu cần xác định đó là **hóa đơn đã nhận nhưng chưa ghi sổ**, hay hóa đơn chưa được chuyển tới TM02. Phải giữ số hóa đơn gốc, ngày phát hành, ngày nhận, ngày hạch toán dự kiến, tiền tệ và tham chiếu PO/GR.

Không tạo hóa đơn mới tại TM01 để “đồng bộ lại” chỉ vì TM02 đổi hệ thống. Nếu cần gửi lại thông điệp, phải dùng mã sự kiện gốc và cơ chế nhận diện trùng.

### 10.3. Thanh toán đang chờ ngân hàng

Đối với lệnh thanh toán đã tạo nhưng chưa có kết quả ngân hàng:

- Kiểm tra trạng thái thực tế tại ngân hàng hoặc kênh thanh toán được phê duyệt.
- Xác định lệnh đã gửi, đang xử lý, bị từ chối hay đã thành công.
- Chuyển thông tin và tham chiếu thanh toán sang ERP mới nếu còn nghĩa vụ theo dõi.
- Chỉ phát hành lệnh mới khi đã xác nhận lệnh cũ không có hiệu lực.
- Đối chiếu sao kê và AP/AR sau khi ngân hàng xác nhận.

Không coi việc lệnh không xuất hiện trong ERP mới là bằng chứng ngân hàng chưa thực hiện.

## 11. Tích hợp, điều phối và xử lý lỗi trong giai đoạn cùng tồn tại

### 11.1. Kiến trúc trao đổi

Có thể sử dụng integration hub/middleware để chuyển đổi dữ liệu giữa ERP mới và ERP cũ. Một số doanh nghiệp dùng EDI hoặc API trực tiếp; nơi chưa có tích hợp tự động có thể dùng file trao đổi được kiểm soát. Dù lựa chọn nào, phải có:

- **Bảng mapping:** mã pháp nhân, customer/vendor, hàng, đơn vị, kho, tài khoản, thuế và tiền tệ.
- **Message contract:** schema, trường bắt buộc, quy tắc phiên bản và mã lỗi.
- **Event/correlation ID:** liên kết PO, SO, giao nhận, hóa đơn và thanh toán.
- **Acknowledgment:** xác nhận đã nhận và đã xử lý, phân biệt hai trạng thái.
- **Idempotency:** gửi lại cùng sự kiện không tạo thêm chứng từ hoặc bút toán.
- **Retry và dead-letter queue:** lỗi có thể thử lại, trường hợp không thể xử lý được giữ để điều tra.
- **Monitoring:** số lượng thông điệp gửi/nhận/thất bại, tuổi tồn đọng và cảnh báo.
- **Audit trail:** người, hệ thống, thời điểm, payload/phiên bản và hành động sửa lỗi.

### 11.2. Phân biệt lỗi kỹ thuật và sai lệch nghiệp vụ

| Tình huống | Loại vấn đề | Chủ xử lý chính |
| --- | --- | --- |
| API timeout, không có phản hồi | Kỹ thuật/truyền nhận | IT tích hợp |
| Mã hàng không có mapping | Dữ liệu chủ | Data owner hai pháp nhân |
| PO đã đóng nhưng vẫn gửi giao hàng | Trạng thái nghiệp vụ | Mua hàng và bán hàng |
| Số lượng nhận lớn hơn lượng còn mở | Nghiệp vụ/kiểm soát | Kho, mua hàng và chủ quy trình |
| Hóa đơn sai thuế hoặc thông tin pháp nhân | Kế toán/bản địa hóa | Kế toán và chuyên gia thuế địa phương |
| Cùng một sự kiện tạo hai SO | Chống trùng/tích hợp | IT và chủ hệ thống bán |
| AR/AP lệch ngày đến hạn hoặc tiền tệ | Đối soát tài chính | Kế toán hai pháp nhân |

Không sửa dữ liệu nguồn để làm thông điệp “qua được” nếu chưa có chủ sở hữu phê duyệt. Khi sửa mapping, cần kiểm tra ảnh hưởng tới các giao dịch đã gửi và ghi lại phiên bản hiệu lực.

### 11.3. Nhịp đối soát trong giai đoạn cùng tồn tại

Tần suất có thể hằng ngày với giao dịch giá trị lớn hoặc số lượng nhiều; ít nhất cần một nhịp được thống nhất trong kế hoạch vận hành. Đối soát gồm:

1. Số PO/SO tạo mới, sửa, hủy và số dòng chưa khớp.
2. Số lượng xuất, nhận, đang đi đường và còn mở.
3. Hóa đơn phát hành/nhận/ghi sổ, credit note và công nợ.
4. Thanh toán đã gửi, được ngân hàng xác nhận và còn chờ.
5. Thông điệp lỗi, gửi lại, trùng và tồn đọng theo tuổi.
6. Chênh lệch tiền tệ, thuế, tỷ giá và kỳ ghi nhận.

Mỗi chênh lệch cần **case ID, nguyên nhân, owner, hạn xử lý, mức độ ảnh hưởng và kết quả đóng**. Không chỉ gửi file tổng hợp rồi để hai kế toán tự tìm nguyên nhân.

## 12. Phân quyền và RACI cho giao dịch liên công ty

### 12.1. Nguyên tắc trách nhiệm

- Pháp nhân bán kiểm soát giá bán, phát hành SO/hóa đơn, xuất hàng và ghi AR theo quyền.
- Pháp nhân mua kiểm soát nhu cầu, phê duyệt PO, xác nhận nhận hàng, ghi AP và thanh toán theo quyền.
- Nhóm tích hợp chịu trách nhiệm truyền nhận, giám sát và xử lý lỗi kỹ thuật, không quyết định thay đổi giá hay chấp nhận hàng.
- Chủ dữ liệu tập đoàn quản trị mã chung và mapping; chủ dữ liệu pháp nhân xác nhận dữ liệu riêng.
- Kế toán mỗi bên xác nhận số liệu của pháp nhân mình; đối soát hai bên không thay thế việc phê duyệt sổ riêng.

### 12.2. RACI minh họa

Ký hiệu: **R** thực hiện; **A** chịu trách nhiệm cuối cùng; **C** tham vấn; **I** nhận thông tin. Bảng phải được điều chỉnh theo cơ cấu thực tế và quy chế phân quyền.

| Hoạt động | TM01 – Sales/AR | TM02 – Procurement/AP | Kho hai bên | IT tích hợp | Kế toán tập đoàn |
| --- | --- | --- | --- | --- | --- |
| Xác lập giá/điều khoản liên công ty | **A/R** theo chính sách | C | I | I | C |
| Tạo PO liên công ty | C | **A/R** | I | I | I |
| Tạo SO và xác nhận đơn | **A/R** | C | I | C | I |
| Xuất và nhận hàng | R phía giao | R phía nhận | **A/R theo từng pháp nhân** | C | I |
| Phát hành hóa đơn bán | **A/R** | I | C | C | I |
| Ghi nhận AP | I | **A/R** | C | I | C |
| Xử lý lỗi truyền nhận | C | C | C | **A/R** | I |
| Đối soát AR/AP liên công ty | R cung cấp dữ liệu | R cung cấp dữ liệu | C | C | **A** theo cơ chế tập đoàn |
| Chuyển tuyến tích hợp khi TM02 go-live | C | C | I | **R** | **A** theo quản trị chuyển đổi |

Không để cùng một người vừa thay đổi tài khoản đối tác, vừa phê duyệt thanh toán hoặc vừa lập vừa xác nhận điều chỉnh công nợ nếu chính sách yêu cầu tách nhiệm vụ. Quyền xem dữ liệu pháp nhân khác cũng phải giới hạn theo mục đích công việc và quy định bảo mật.

## 13. Kiểm thử liên công ty cho từng đợt rollout

### 13.1. Bộ SIT/UAT tối thiểu

| ID | Kịch bản | Kết quả cần xác nhận | Loại kiểm thử |
| --- | --- | --- | --- |
| IC-01 | TM02 ERP cũ tạo PO, TM01 ERP mới nhận và tạo SO | PO/SO liên kết đúng, không tạo trùng | SIT |
| IC-02 | TM01 giao 60/100, TM02 nhận 60 rồi nhận tiếp 40 | Số đã giao/nhận và số còn mở khớp | SIT + UAT |
| IC-03 | Hóa đơn TM01 gửi sang TM02 | AP nhận đúng số hóa đơn, tiền tệ, thuế và tham chiếu | SIT |
| IC-04 | TM02 chưa nhận hóa đơn nhưng TM01 đã phát hành | Hóa đơn ở trạng thái chờ, có owner xử lý | UAT |
| IC-05 | Gửi lại cùng message/event ID | Không tạo SO, GR, hóa đơn hoặc bút toán lần hai | SIT |
| IC-06 | Mapping mã hàng hoặc đơn vị tính thiếu | Thông điệp bị giữ và báo lỗi rõ, không tự chuyển sai lượng | SIT |
| IC-07 | Một bên khóa kỳ hoặc đối tác bị giữ | Giao dịch đi theo quy tắc ngoại lệ, không vượt kiểm soát | UAT |
| IC-08 | Hàng đang đi đường tại ngày cutover | Trạng thái, số lượng, quyền sở hữu và số dư được xử lý nhất quán | SIT + UAT |
| IC-09 | TM02 chuyển từ ERP cũ sang ERP mới | PO mở được chuyển, SO hiện hữu TM01 vẫn liên kết đúng | SIT + UAT |
| IC-10 | AR TM01 và AP TM02 trước/sau migration | Đối chiếu theo chứng từ, tiền tệ, ngày đến hạn và trạng thái | UAT |
| IC-11 | Lệnh thanh toán đang chờ ngân hàng | Không phát lệnh trùng, trạng thái được xác minh | SIT + UAT |
| IC-12 | Thay đổi giá/thuế hoặc credit note | Hai bên nhận cùng phiên bản điều kiện và xử lý đúng kỳ | UAT |

### 13.2. Kiểm thử hai giai đoạn, không chỉ kiểm thử sau khi cả hai đã go-live

- **Trước đợt 1:** kiểm thử TM01 mới ↔ TM02 cũ; kiểm tra toàn bộ chuỗi PO/SO/giao nhận/hóa đơn/AP.
- **Sau đợt 1:** chạy giao dịch thật có giám sát, đối soát hằng ngày và diễn tập xử lý thông điệp lỗi.
- **Trước đợt 2:** kiểm thử chuyển đơn mở, số dư AR/AP, hàng đang đi đường, endpoint và mapping sang TM02 mới.
- **Sau đợt 2:** kiểm thử TM01 mới ↔ TM02 mới; xác nhận tắt đúng tuyến cũ, giữ lịch sử và không còn chứng từ mới đi nhầm ERP cũ.

### 13.3. Bằng chứng nghiệm thu

Lưu ít nhất:

- Phiên bản ERP, cấu hình, middleware và endpoint được dùng.
- Mã tham chiếu PO/SO, GR/phiếu xuất, hóa đơn và thanh toán.
- Dấu thời gian gửi, nhận, xử lý và ghi sổ.
- Báo cáo tồn, hàng đang đi đường, AR/AP và đối soát hai bên.
- Log retry, duplicate detection, lỗi mapping và kết quả xử lý.
- Biên bản xác nhận của chủ quy trình và kế toán từng pháp nhân.

## 14. Tiêu chí go/no-go theo từng pháp nhân và toàn bộ mạng lưới

Một pháp nhân có thể sẵn sàng nội bộ nhưng chưa sẵn sàng liên công ty. Vì vậy cần **hai lớp cổng**: readiness của pháp nhân và readiness của các quan hệ giao dịch với pháp nhân khác.

| Nhóm cổng | Điều kiện go | Bằng chứng |
| --- | --- | --- |
| Pháp nhân riêng | Quy trình cốt lõi, quyền, dữ liệu và sổ sách đạt | UAT, role test, migration reconciliation |
| Đối tác liên công ty | Customer/vendor mapping, giá, thuế, tiền tệ và điều khoản đã xác nhận | Master data sign-off, hợp đồng/quy tắc |
| Tích hợp | PO/SO, giao nhận, hóa đơn, trạng thái và lỗi được xử lý | SIT, log, acknowledgment, đối soát |
| Giao dịch mở | Không mất PO/SO mở, hàng đang đi đường, hóa đơn và thanh toán chờ | Danh sách giao dịch mở có hai bên ký |
| Tài chính | AR/AP khớp theo chứng từ và tiền tệ; kỳ và số dư được duyệt | Intercompany reconciliation, biên bản Finance |
| Vận hành | Có người trực, runbook, escalation, phương án dự phòng | Lịch trực, rehearsal, xác nhận Operations |
| Chuyển tuyến | Endpoint mới được kiểm tra; tuyến cũ có thời điểm dừng và giám sát | Kết quả test routing và checklist cutover |

### 14.1. Điều kiện no-go

Cần hoãn hoặc giới hạn rollout nếu:

- Không xác định được hệ thống nào đang có quyền tạo chứng từ của pháp nhân.
- PO/SO, phiếu giao nhận hoặc hóa đơn có thể bị tạo trùng hoặc mất liên kết.
- Danh sách AR/AP liên công ty không đối soát được và chưa có owner xử lý.
- Hàng đang đi đường hoặc giao dịch mở chưa có quyết định cutover.
- Mapping mã hàng, đơn vị tính, tiền tệ, thuế hoặc pháp nhân chưa được xác nhận.
- Không có đội hỗ trợ ở cả hai pháp nhân trong thời kỳ cùng tồn tại.
- Chuyển tuyến tích hợp có thể gửi giao dịch mới vào hệ thống cũ sau khi pháp nhân đã go-live.

Nếu lỗi chỉ ảnh hưởng một luồng không trọng yếu, có thể xem xét giới hạn phạm vi theo phê duyệt; không được gọi là “go có điều kiện” nếu điều kiện đó làm mất kiểm soát giao dịch cốt lõi hoặc nghĩa vụ kế toán.

## 15. Quản trị vận hành trong giai đoạn cùng tồn tại và bàn giao

### 15.1. Sổ theo dõi liên công ty

Trong giai đoạn một bên mới, một bên cũ, duy trì bảng theo dõi tập trung gồm:

| Trường | Mục đích |
| --- | --- |
| Intercompany reference | Khóa liên kết hai pháp nhân |
| Entity seller / buyer | Xác định hai chủ thể |
| PO ID / SO ID | Liên kết đơn mua và đơn bán |
| Shipment / receipt reference | Đối chiếu hàng giao/nhận |
| Invoice / credit note | Đối chiếu doanh thu, công nợ và điều chỉnh |
| Currency / amount | Kiểm tra giá trị theo tiền tệ |
| Status per entity | Nhìn được mỗi bên đang ở trạng thái nào |
| Message/event status | Phát hiện gửi, nhận, xử lý, lỗi hoặc gửi lại |
| Owner / due date | Có người chịu trách nhiệm và hạn xử lý |
| Cutover treatment | Ghi rõ giữ cũ, chuyển mới, hoàn tất hoặc hủy |

Bảng này không thay sổ ERP. Nó là công cụ điều phối và đối soát trong giai đoạn chuyển tiếp, phải được quản lý quyền, lưu phiên bản và đối chiếu với chứng từ nguồn.

### 15.2. Nhịp điều hành

- **Hằng ngày:** giao dịch liên công ty mới, message lỗi, giao nhận, hóa đơn chờ và chênh lệch AR/AP.
- **Hằng tuần:** đơn hàng mở lâu, hàng đang đi đường, credit note, thanh toán chờ, thay đổi dữ liệu chủ và rủi ro tích hợp.
- **Trước mỗi cutover:** rà soát toàn bộ giao dịch mở giữa các pháp nhân liên quan, xác nhận cách xử lý và owner.
- **Sau mỗi đợt:** kiểm tra số dư, báo cáo hợp nhất, quyền truy cập, tuyến tích hợp và danh sách chứng từ còn dùng hệ thống cũ.

### 15.3. Đóng giai đoạn cùng tồn tại

Giai đoạn coexistence chỉ nên kết thúc khi:

- Các pháp nhân trong phạm vi đã go-live hoặc có quyết định chính thức về ngoại lệ còn tồn tại.
- Không còn giao dịch mới đi nhầm hệ thống cũ.
- Giao dịch mở và số dư liên công ty đã đối soát, có owner cho mọi sai lệch.
- Lịch sử chứng từ cũ vẫn tra cứu được theo chính sách lưu trữ.
- Đội vận hành biết cách theo dõi, xử lý lỗi và hỗ trợ quan hệ liên công ty.
- Báo cáo tập đoàn và báo cáo pháp nhân có thể đối chiếu, bao gồm xử lý loại trừ giao dịch nội bộ nếu hợp nhất nằm trong phạm vi.

Việc đóng hệ thống cũ không đồng nghĩa xóa dữ liệu hoặc bỏ khả năng tra cứu. Phải tuân thủ chính sách lưu trữ, kiểm toán, bảo mật và quyền truy cập.

## 16. Bài tập thực hành

### Đề bài

Tập đoàn có hai pháp nhân:

- **TM01** đã go-live ERP mới.
- **TM02** vẫn dùng ERP cũ, dự kiến go-live sau TM01.
- TM02 mua **100 chiếc** hàng IC-08 từ TM01 với giá **500.000 VND/chiếc**, tổng **50.000.000 VND**, bỏ qua thuế và tỷ giá trong bài tập.
- TM02 đã tạo **PO-IC-01** trên ERP cũ; thông điệp đã tới TM01 và tạo **SO-IC-01** trên ERP mới.
- TM01 đã giao **60 chiếc**, TM02 đã nhận **60 chiếc**; còn **40 chiếc** chưa giao.
- TM01 đã phát hành hóa đơn cho **60 chiếc = 30.000.000 VND**; TM02 đã ghi nhận AP cho hóa đơn này. Cả hai bên chưa thanh toán.
- TM02 dự kiến go-live sau đó. Tại thời điểm cutover, PO-IC-01 còn 40 chiếc; SO-IC-01 còn 40 chiếc; hóa đơn 30 triệu đã ghi sổ hai bên; 40 chiếc còn lại chưa giao.
- Có một thông điệp giao hàng 60 chiếc đã được gửi lại do timeout, nhưng chưa rõ hệ thống đích đã xử lý lần đầu hay chưa.

**Yêu cầu:**

1. Xác định hệ thống chủ sở hữu PO, SO, phiếu giao/nhận, hóa đơn và AR/AP trước khi TM02 go-live.
2. Tính số lượng và giá trị còn mở của PO/SO sau khi đã giao nhận 60 chiếc.
3. Thiết kế cách xử lý thông điệp giao hàng 60 chiếc bị gửi lại để không tăng tồn hoặc tạo chứng từ lần hai.
4. Lập phương án chuyển PO-IC-01 và 40 chiếc còn mở từ TM02 ERP cũ sang ERP mới; nêu cách giữ liên kết với SO-IC-01 hiện hữu tại TM01.
5. Xác định cách xử lý hóa đơn 30 triệu và AP/AR đã ghi sổ khi chuyển TM02; có được tạo hóa đơn mới trên TM01 không?
6. Nêu ít nhất sáu test case SIT/UAT cho cả giai đoạn TM01 mới ↔ TM02 cũ và sau khi cả hai cùng dùng ERP mới.
7. Đề xuất năm tiêu chí go/no-go cho đợt TM02 và ba chỉ số theo dõi hằng ngày trong giai đoạn coexistence.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Trước khi TM02 go-live: PO thuộc TM02 ERP cũ; SO và hóa đơn bán thuộc TM01 ERP mới; phiếu xuất do TM01 quản lý, phiếu nhận do TM02 quản lý; AR ở sổ TM01, AP ở sổ TM02. Tích hợp chỉ vận chuyển và liên kết dữ liệu.
2. Còn `100 - 60 = 40 chiếc`, giá trị còn mở theo đơn giá là `40 × 500.000 = 20.000.000 VND`. Hóa đơn và AP/AR đã ghi nhận là 30 triệu, không phải số dư mở của PO.
3. Dùng event ID/correlation ID gốc và kiểm tra trạng thái xử lý. Nếu đã xử lý lần đầu, trả acknowledgment trạng thái hiện có, không tạo phiếu xuất/nhận mới. Nếu chưa xử lý, gửi lại cùng ID theo cơ chế idempotent; không sinh ID mới để lách kiểm trùng.
4. Chuyển PO còn mở 40 chiếc sang TM02 ERP mới, giữ mã tham chiếu PO-IC-01 hoặc mapping rõ mã mới–mã cũ. SO-IC-01 tại TM01 giữ nguyên; cập nhật liên kết tới PO mới của TM02, không gửi yêu cầu tạo SO thứ hai. Đối chiếu số lượng đã giao 60 và còn mở 40.
5. Hóa đơn 30 triệu đã ghi sổ hai bên phải được chuyển/đối chiếu như giao dịch đã ghi nhận và công nợ mở. Không tạo hóa đơn bán mới ở TM01. Khi chuyển AP, giữ số hóa đơn, ngày, tiền tệ, ngày đến hạn và tham chiếu gốc; xác nhận AR TM01 khớp AP TM02.
6. Ví dụ: tạo PO ở TM02 cũ và SO tại TM01 mới; gửi lại message giao hàng không nhân đôi; giao 40 chiếc còn lại; nhận và đối soát; chuyển PO mở sang TM02 mới; liên kết SO cũ không tạo trùng; kiểm tra hóa đơn/AP/AR đã ghi sổ; chuyển tuyến tích hợp sang mới–mới.
7. Ví dụ go/no-go: mapping và quyền đạt; PO/SO và số lượng mở khớp; hóa đơn/AP/AR đối soát; hàng đang đi đường và message lỗi có owner; diễn tập cutover đạt; đội hỗ trợ sẵn sàng. Theo dõi hằng ngày: số message lỗi/tồn đọng, số PO/SO lệch trạng thái/số lượng, số hóa đơn và số dư AR/AP chưa khớp.

</details>

## 17. Checklist trước và sau mỗi đợt rollout so le

### Trước khi go-live pháp nhân đầu tiên

- [ ] Có bản đồ quan hệ mua/bán liên công ty và thứ tự rollout được phê duyệt.
- [ ] Đã xác định hệ thống sở hữu PO, SO, giao nhận, hóa đơn, AR/AP và thanh toán của mỗi pháp nhân.
- [ ] Danh mục đối tác, mã hàng, đơn vị tính, giá, tiền tệ, thuế và điều khoản được ánh xạ.
- [ ] Hợp đồng/quy tắc liên công ty, giá chuyển nhượng và chính sách kế toán đã được xác nhận.
- [ ] Tích hợp mới–cũ có correlation ID, acknowledgment, retry, idempotency và giám sát.
- [ ] Danh sách giao dịch mở, hàng đang đi đường, hóa đơn và công nợ đã đối soát.
- [ ] Có runbook cutover, người xử lý và điều kiện no-go/rollback ở cả hai pháp nhân.
- [ ] Đã kiểm thử quy trình PO–SO–giao nhận–hóa đơn–AR/AP đầu-cuối.

### Trước khi go-live pháp nhân tiếp theo

- [ ] Có danh sách PO/SO mở và giao dịch đang xử lý được hai bên xác nhận.
- [ ] Số dư AR/AP liên công ty, tiền tệ, ngày đến hạn và chứng từ gốc đã đối soát.
- [ ] Hàng đang đi đường, nhận chưa hóa đơn và thanh toán đang chờ có cách xử lý.
- [ ] Đã chuyển dữ liệu mở và kiểm tra không tạo SO/PO/hóa đơn trùng.
- [ ] Bảng mapping nội bộ được cập nhật, giữ nguyên tham chiếu liên công ty.
- [ ] Endpoint và tuyến tích hợp mới đã kiểm thử; tuyến cũ có thời điểm dừng rõ.
- [ ] Đội vận hành và kế toán hai pháp nhân đã được đào tạo và bố trí trực.
- [ ] Có biên bản go/no-go của cấp có thẩm quyền.

### Sau khi cả hai pháp nhân go-live

- [ ] Giao dịch mới đi đúng ERP mới của từng pháp nhân.
- [ ] Không còn chứng từ mới phát sinh ngoài ý muốn trên ERP cũ.
- [ ] Đối soát PO/SO, giao nhận, hóa đơn, AR/AP và thanh toán theo chứng từ.
- [ ] Message lỗi, trùng, chậm hoặc bị giữ có owner và thời hạn xử lý.
- [ ] Số dư liên công ty và báo cáo tập đoàn được kiểm tra; xử lý loại trừ nội bộ nếu thuộc phạm vi.
- [ ] Lịch sử ERP cũ vẫn tra cứu được theo chính sách.
- [ ] Quyền truy cập, tài liệu vận hành và trách nhiệm hỗ trợ đã bàn giao.

**Điểm cần ghi nhớ:** rollout so le không phải hai dự án ERP tách rời. Trong thời gian một pháp nhân đã go-live và pháp nhân còn lại vẫn dùng hệ thống cũ, đơn hàng, giao nhận, hóa đơn và công nợ phải được quản lý như **một chuỗi nghiệp vụ liên công ty có hai chủ sở hữu pháp nhân và một quan hệ tham chiếu chung**. Khi kế hoạch xác định rõ hệ thống nguồn, trạng thái giao dịch mở, cơ chế tích hợp, trách nhiệm đối soát và cách chuyển tuyến ở từng đợt, doanh nghiệp có thể đưa từng pháp nhân vào vận hành mà vẫn giữ tính liên tục của giao dịch, số liệu kế toán và khả năng truy vết.

