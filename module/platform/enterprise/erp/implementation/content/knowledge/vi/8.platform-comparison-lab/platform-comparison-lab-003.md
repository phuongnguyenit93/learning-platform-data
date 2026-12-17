# Chuẩn bị cùng mã hàng, đối tác, đơn vị tính, tiền tệ và số dư mẫu cho các môi trường đối chứng ERP

## 1. Mục tiêu của lab và nguyên tắc so sánh công bằng

Trong **ERP_IMPLEMENTATION**, lựa chọn và triển khai ERP phải được kiểm chứng bằng cùng một luồng nghiệp vụ, dữ liệu và kết quả có thể đối soát. Nếu người học chạy thử mua hàng trên một hệ thống với tồn đầu bằng 0 nhưng hệ thống khác có sẵn tồn, hoặc một bên dùng VND và bên kia tự cộng thuế, sự khác nhau ở báo cáo có thể đến từ **dữ liệu chuẩn bị** thay vì khả năng của sản phẩm.

Bài trong chương **Lab và đối chứng** này hướng dẫn lập một **bộ dữ liệu chuẩn (*canonical test fixture*)** cho cùng tình huống thương mại trên các môi trường thử độc lập. Bộ dữ liệu phải giữ thống nhất mã tổ chức, mã hàng, đối tác, kho, đơn vị tính, tiền tệ, kỳ kế toán, số dư mở đầu và quy tắc xử lý; đồng thời ghi lại cách mỗi ERP ánh xạ các khái niệm đó vào đối tượng dữ liệu nội bộ.

Kết quả học tập:

1. Tách được **dữ liệu chủ cần tạo trước**, **số dư mở đầu** và **giao dịch phải phát sinh trong lúc chạy thử**.
2. Thiết kế được *data dictionary*, bảng ánh xạ mã và tiêu chí chất lượng dữ liệu dùng chung khi đối chiếu Odoo, ERPNext, SAP hoặc Dynamics.
3. Chuẩn bị được các đối tượng của tình huống **TM-08 / nhánh `thuong-mai`** mà không làm thay đổi giá trị, đơn vị, ngày tháng hay giả định gốc.
4. Dừng các môi trường ở **cùng một điểm kiểm tra GR-81**, so sánh số nhận, số còn mở, giá trị đủ điều kiện và bằng chứng hạch toán.
5. Phân biệt chênh lệch do **cấu hình, quy trình, số dư đầu vào hoặc giới hạn sản phẩm** trước khi kết luận một giải pháp tốt hơn.

Phạm vi bài là **chuẩn bị nền dữ liệu, triển khai các bước thiết lập và kiểm tra tính tương đương**. Những bài thực hành độc lập về tín dụng, bán chiếc cuối, ngân hàng, thuế, giao dịch liên công ty hoặc vốn lưu động chỉ được dùng làm phép thử riêng sau khi đặt lại dữ liệu; **không gộp số dư của chúng vào ca TM-08 chính**.

## 2. Hợp đồng dữ liệu chung của tình huống TM-08

### 2.1. Các quy ước không được tự thay đổi

| Thuộc tính | Giá trị bắt buộc | Cách sử dụng khi so sánh |
| --- | --- | --- |
| Mã bộ thực hành | **TM-08**; ngữ cảnh **`thuong-mai`** | Gắn vào tên môi trường, nhật ký chạy và biên bản đối chứng |
| Công ty | **TM01** | Pháp nhân của ca chính; không trộn với TM02 của nhánh liên công ty |
| Tổ chức mua hàng trong quy tắc mẫu | **M01** | Dùng khi kiểm tra quyền NCC-08 cung ứng HH-08; không đồng nhất máy móc với mã pháp nhân TM01 |
| Kho | **K01** | Kho của toàn bộ giao dịch hàng HH-08 trong ca chính |
| Kỳ dữ liệu | **Tháng 06/2026**, chốt **23:59 ngày 30/06/2026** | Không đưa giao dịch kỳ sau vào ca đang đối chiếu |
| Múi giờ | **Giờ Việt Nam (UTC+07:00)** | Ghi dấu thời gian thống nhất, nhất là xuất kho và giao hàng |
| Tiền tệ của ca chính | **VND** | Ghi nhất quán trên chứng từ, sổ và báo cáo |
| Thuế, chiết khấu, tỷ giá | **Bằng 0 theo giả định ca chính** | Không tự thêm VAT, giảm giá hoặc lãi/lỗ tỷ giá |
| Hàng hóa | **HH-08**, tính bằng **chiếc** | Số lượng tồn, mua, bán và trả lại đều quy về chiếc |
| Khối lượng vận tải | **1 kg/chiếc** | Dùng cho cước xe; **kg là thuộc tính khối lượng**, không thay đơn vị tính tồn kho |
| Giá mua ban đầu | **100.000 đồng/chiếc** | Giá PO và hai hóa đơn mua ban đầu |
| Giá bán | **160.000 đồng/chiếc** | Dùng cho SO-08, hóa đơn và hàng trả lại |
| Giá trị tồn, phải thu, phải trả đầu kỳ | **Đều bằng 0** | Không nạp sẵn hàng hoặc công nợ của giao dịch sẽ chạy |
| Tiền đầu kỳ | **20.000.000 đồng** | Số dư mở đầu dùng cho đối soát tiền cuối kỳ |
| Cước mua | **1.000.000 đồng** cho 100 chiếc, phân bổ theo số lượng | Làm tăng giá hàng tồn và phần giá vốn hàng đã bán |
| Cước giao khách | Hạch toán riêng vào **chi phí bán hàng** | Không đưa vào giá nhập HH-08 |

Các tiền đề trên là **quy ước của bài tập**. Khi triển khai ERP ngoài thực tế, thuế, chuẩn mực kế toán, cấu hình kho và hạch toán có thể khác; chỉ thay đổi chúng trong lab khi xây một nhánh thử **riêng, có đánh dấu và có dữ liệu đối chứng mới**.

### 2.2. Dùng ba lớp dữ liệu thay vì nạp tất cả ngay từ đầu

```mermaid
flowchart TD
    A[Đặc tả chuẩn TM-08 / thuong-mai] --> B[Lớp 1: Danh mục và quy tắc nền]
    A --> C[Lớp 2: Số dư mở đầu]
    B --> D{Kiểm tra baseline PASS?}
    C --> D
    D -->|Chưa| E[Sửa dữ liệu hoặc cấu hình, đối soát lại]
    E --> D
    D -->|Đạt| F[Chụp snapshot / lưu điểm khôi phục]
    F --> G[Lớp 3: Phát sinh giao dịch theo nhật ký]
    G --> H[Dừng cùng mốc GR-81 và đối chiếu]
    H --> I[Chạy tiếp các mốc được giao, lưu chứng cứ]
    I --> J[Đặt lại snapshot trước mỗi nhánh thử độc lập]
```

- **Lớp 1 — danh mục:** pháp nhân, kho/vị trí, đơn vị tính, hàng, nhà cung cấp, khách hàng, đơn vị vận tải, vai trò, quy tắc thanh toán và hạch toán.
- **Lớp 2 — số dư:** tồn đầu, công nợ phải thu/phải trả và tiền đầu kỳ được nạp hoặc xác minh theo phương pháp của môi trường.
- **Lớp 3 — giao dịch:** PR, PO, phiếu nhận, hóa đơn, lệnh xuất, trả hàng, cước mua, thanh toán. Các giao dịch này **phải được thực hiện theo thời gian** để đánh giá workflow, không tạo sẵn ở trạng thái hoàn tất trước khi chạy lab.

Ví dụ, không được tạo sẵn 60 chiếc tồn kho của GR-81 ở lớp số dư rồi lại xác nhận GR-81 thêm 60 chiếc. Điều đó sẽ biến số tồn thành 120 chiếc và làm mất khả năng so sánh giữa các ERP.

## 3. Danh mục mã định danh chuẩn và bảng ánh xạ

Các hệ thống ERP có thể dùng ID nội bộ khác nhau. Người thực hành cần một **mã chuẩn ổn định** để định danh cùng đối tượng nghiệp vụ; mã này có thể được lưu ở trường mã hàng, mã đối tác, trường tham chiếu hoặc bảng ánh xạ, miễn đủ để đối chiếu chính xác.

| Loại | Mã chuẩn | Đối tượng hoặc ý nghĩa | Thời điểm tạo |
| --- | --- | --- | --- |
| Công ty | **TM01** | Pháp nhân của ca chính | Lúc chuẩn bị môi trường |
| Tổ chức mua | **M01** | Đơn vị theo quy tắc NCC-08 được phép cung ứng HH-08 đến 30/06 | Lúc cấu hình phân quyền mua |
| Kho | **K01** | Kho chính | Lúc chuẩn bị |
| Vị trí | **A01**, **A02** | Vị trí nhận và lưu hàng trong K01 | Lúc chuẩn bị |
| Hàng hóa | **HH-08** | Hàng mua/bán, đơn vị chiếc | Lúc chuẩn bị |
| Lô hàng | **L8** | Lô của cả hai lần nhận | Khi chuẩn bị danh mục lô hoặc khi nhận, tùy ERP; **tồn của lô vẫn bằng 0 trước GR-81** |
| Nhà cung cấp | **NCC-08** | Đối tác mua chính | Lúc chuẩn bị, sau xác minh mẫu |
| Hồ sơ đề xuất mới | **NCC-88** | Cùng DK08 nhưng đề xuất tài khoản khác, trạng thái chờ kiểm tra | Tạo dưới dạng hồ sơ chờ trong **nhánh kiểm tra dữ liệu đối tác** |
| Khách hàng | **KH-08** | Bên mua chịu SO-08 | Lúc chuẩn bị |
| Đơn vị vận tải | **VC-01**, **VC-02** | VC-01 cước mua; VC-02 cước giao khách | Lúc chuẩn bị, nếu cần lập công nợ trong ca |
| Đề nghị mua | **PR-08** | Nhu cầu 100 chiếc được duyệt 01/06 | Phát sinh trong lúc chạy |
| Đơn mua | **PO-08** | Đặt 100 chiếc, giá 10.000.000 đồng | Phát sinh 02/06 |
| Phiếu nhận/hóa đơn mua | **GR-81/IV-81**, **GR-82/IV-82** | Hai lần nhận 60 và 40 chiếc | Phát sinh 04/06 và 07/06 |
| Kiện/đơn vị chứa | **HU-81**, **HU-82** | Kiện nhận hàng, tương ứng A01 và A02 | Chỉ có hàng khi nhận tương ứng |
| Đơn bán, phiếu xuất | **SO-08**, **DL-81**, **DL-82** | Bán 75 chiếc; giao 50 rồi 25 | Phát sinh 09–11/06 |
| Hóa đơn bán, trả hàng | **AR-08**, **RT-08**, **CM-08** | Hóa đơn 12 triệu, trả 5 chiếc và giảm phải thu 800.000 | Phát sinh 12/06 |
| Kiện hàng trả | **HU-RT08** | Nhập lại 5 chiếc lô L8 tại A02 | Chỉ phát sinh khi xử lý RT-08 |
| Hóa đơn cước mua | **IN-08** | Cước mua VC-01: 1 triệu | Phát sinh 15/06 |
| Thu khách | **RC-08** | Thu 8 triệu từ KH-08 | Phát sinh 20/06 |
| Lô thanh toán giả lập | **PAY-08**, **PAY-08R** | Lệnh chuyển khoản thử và sửa dòng bị trả | Chạy trong nhánh ngân hàng của ca chính, có nhật ký riêng |

**Nguyên tắc định danh:** khóa nội bộ của Odoo, ERPNext, SAP hoặc Dynamics có thể khác mã nguồn. Không được dùng ID tự tăng của môi trường A làm khóa định danh cho môi trường B. Một bảng ánh xạ tối thiểu phải gồm `canonical_id`, `platform`, `object_type`, `internal_id`, `external_reference`, `status` và `evidence_url_or_path`.

Mã nghiệp vụ như `GR-81` hoặc `IV-81` có thể được ERP tự sinh mã khác. Hãy lưu mã TM-08 vào **trường tham chiếu đã được chọn**, rồi kiểm tra quan hệ với chứng từ thực. Nếu ERP yêu cầu số chứng từ duy nhất theo series hoặc năm, không nên cố ghi đè khóa hệ thống để “làm giống” môi trường khác.

## 4. Chuẩn bị pháp nhân, kho, vị trí và vai trò trước khi tạo giao dịch

### 4.1. Cấu trúc tổ chức và kho

Tạo hoặc lựa chọn **TM01** là pháp nhân của giao dịch; **M01** được dùng trong quy tắc mua hàng cấp tổ chức, không tự coi M01 là pháp nhân khác. Khởi tạo **K01**, với hai vị trí **A01** và **A02**. Nếu một sản phẩm ERP không quản lý vị trí con trong cấu hình hiện tại, ghi rõ cách ánh xạ và giới hạn của lần thử; không làm mất dữ liệu vị trí rồi tuyên bố hệ thống đã đáp ứng yêu cầu theo dõi A01/A02.

Các kiện/đơn vị chứa **HU-81, HU-82, HU-RT08** là **kết quả giao dịch nhận/trả hàng**. Có thể chuẩn bị trước cấu trúc quản lý đơn vị chứa, nhưng **không được tạo tồn vật lý** trong các kiện trước ngày phát sinh.

Bảng kiểm:

| Đối tượng | Dữ liệu chuẩn | Điều kiện PASS |
| --- | --- | --- |
| Pháp nhân | TM01 | Chứng từ và sổ cái thuộc đúng TM01 |
| Tổ chức mua | M01 | Có thể gắn quy tắc NCC-08 cung ứng HH-08 tới 30/06 |
| Kho | K01 | Có thể nhận, xuất, hoàn trả và xem tồn của HH-08 |
| Vị trí | A01 và A02 | Phân biệt đúng vị trí qua GR-81, GR-82, RT-08 |
| Kiện/handling unit | HU-81, HU-82, HU-RT08 | Có thể truy ra lô, vị trí và số lượng; không có tồn giả lúc baseline |
| Múi giờ chứng từ | UTC+07:00 | Không đổi ngày xuất thực 11/06 thành ngày ERP nhận phiếu 12/06 |

### 4.2. Phân quyền tối thiểu có thể kiểm thử

Không cần tạo tài khoản cá nhân thật để làm bài, nhưng nên bố trí **vai trò giả lập**:

- **Người đề nghị mua:** tạo yêu cầu, không tự phê duyệt hồ sơ nhà cung cấp hoặc gỡ khóa.
- **Người xác minh NCC:** đối chiếu DK08 và thông tin thanh toán qua đầu mối đã đăng ký.
- **Trưởng mua:** phê duyệt các quyền mua và xử lý tiếp PO còn mở theo quy định.
- **Nhân viên kho:** ghi nhận nhận/xuất/hoàn trả hàng; không chỉnh sửa nguyên tắc đối soát kế toán.
- **Kế toán AP/AR:** đối chiếu và ghi sổ công nợ theo quyền được cấp.
- **Người lập thanh toán NV-LAP** và **người duyệt NV-DUYET:** là hai vai trò riêng, phục vụ PAY-08.
- **Kiểm soát viên ngân hàng/đối tác:** phê duyệt kết quả xác minh tài khoản.

Tách nhiệm vụ **người yêu cầu – người xác minh – người phê duyệt**, không cho người đề nghị đổi ngân hàng tự gỡ khóa. Phân biệt **khóa mua mới** với **khóa thanh toán** và **khóa hóa đơn do sai lệch**; ba điều kiện này không được bị gộp thành một cờ chung làm sai quy trình.

## 5. Chuẩn hóa mã hàng, đơn vị tính và thuộc tính lô

### 5.1. Danh mục chuẩn HH-08

| Thuộc tính | Giá trị | Hệ quả kiểm thử |
| --- | --- | --- |
| Mã hàng | **HH-08** | Sử dụng một mã trên mua, kho, bán, trả hàng và báo cáo |
| Loại hàng | **Hàng tồn kho có quản lý số lượng và giá trị** | Không cấu hình thành dịch vụ hoặc hàng phi tồn kho |
| Đơn vị tính gốc | **chiếc** | PO, GR, SO, DL, RT cùng một chuẩn đo |
| Quy đổi số lượng | **1 chiếc = 1 đơn vị tồn chuẩn** | Không tự tạo quy đổi “thùng”, “hộp” khi đề bài không cung cấp |
| Khối lượng | **1 kg mỗi chiếc** | 50 chiếc = 50 kg, 25 chiếc = 25 kg trong tính cước vận tải |
| Giá mua ban đầu | **100.000 VND/chiếc** | PO 100 chiếc = 10.000.000 VND |
| Giá bán | **160.000 VND/chiếc** | SO 75 chiếc = 12.000.000 VND |
| Theo dõi lô | **L8** | Hai phiếu nhận GR-81 và GR-82 cùng lô L8 |
| Cho phép tồn âm trong phép thử bán chiếc cuối | **Không** | Không thể chốt xuất/giữ chỗ hai lần cho một chiếc |
| Quy tắc cước mua | **Phân bổ 1 triệu theo số lượng của 100 chiếc, gồm cả phần đã bán** | Giá mỗi chiếc sau phân bổ là 110.000 VND |

Khối lượng `kg` được khai báo **phục vụ vận tải** và không thay phép tính tồn kho bằng chiếc. Nếu hệ thống yêu cầu cấu hình riêng đơn vị mua, đơn vị bán và đơn vị tồn, phải ánh xạ cả ba về cùng đại lượng chiếc với hệ số **1:1** và kiểm tra sau khi lưu dữ liệu.

### 5.2. Bảo đảm hành vi giá vốn có thể đối chiếu

Mốc **GR-81** diễn ra trước hóa đơn cước mua IN-08. Vì vậy tại mốc đầu tiên, giá mua đơn vị là **100.000 đồng**, không được nạp trước giá 110.000 đồng như giá chuẩn cố định. Sau ngày 15/06, cước mua 1 triệu mới được phân bổ cho **cả 100 chiếc** của lô.

Trường hợp hàng đã bán trước khi hóa đơn cước mua được ghi nhận, mỗi ERP có thể có cơ chế khác nhau cho điều chỉnh giá vốn và giá trị tồn còn lại. Để so sánh công bằng, cần:

1. Chốt cùng **mục tiêu kế toán**: cước tăng giá mỗi chiếc **10.000 đồng**, gồm **70 chiếc đã bán ròng** và **30 chiếc còn tồn**.
2. Kiểm tra cơ chế sản phẩm và quy tắc hạch toán được phép; không giả vờ rằng hệ thống nào cũng tự điều chỉnh giá vốn đã ghi sổ theo cùng cách.
3. Nếu cần bút toán điều chỉnh có kiểm soát, ghi rõ số tiền, ngày, người duyệt và nguyên nhân; phân biệt tự động/tùy chỉnh/thủ công.
4. So sánh **kết quả sau đối soát** và **mức công sức thực hiện** như hai chiều đánh giá khác nhau.

## 6. Chuẩn hóa đối tác: mã, danh tính, tài khoản thử và quyền giao dịch

### 6.1. NCC-08 và tình huống trùng danh tính NCC-88

Hồ sơ **NCC-08** có:

- Mã nhà cung cấp: **NCC-08**.
- Mã đăng ký mẫu: **DK08**.
- Tài khoản thanh toán giả lập đã xác minh: **TK08**.
- Quyền bán **HH-08** cho tổ chức mua **M01**, có hiệu lực đến **30/06/2026**.

Hồ sơ đề xuất **NCC-88** sử dụng cùng **DK08** nhưng khai tài khoản khác. Hồ sơ này phải **chờ xác minh** trước khi được cấp mã giao dịch hoặc cho phép mua và thanh toán; không coi khác số tài khoản là đủ để chứng minh đó là đối tác mới.

| Bản ghi | Mã đăng ký | Tài khoản | Trạng thái chuẩn trong phép thử | Hành động |
| --- | --- | --- | --- | --- |
| NCC-08 | DK08 | TK08 | Đối tác được sử dụng theo quyền và kỳ hạn xác định | Cho phép giao dịch hợp lệ, chịu các khóa phát sinh theo sự kiện |
| NCC-88 | DK08 | **Khác TK08, không có số cụ thể được cung cấp** | Chờ kiểm tra trùng danh tính và thông tin thanh toán | Chưa phê duyệt tạo mới/gỡ khóa/thanh toán |

**Không tự chế số tài khoản ngân hàng cho NCC-88** và không sử dụng thông tin thật ở môi trường thử. Có thể dùng trạng thái hoặc hồ sơ đề nghị tách khỏi danh mục nhà cung cấp đã duyệt tùy khả năng ERP. Điều kiện kiểm tra là **không xuất hiện giao dịch mua hoặc thanh toán được phép chỉ vì người dùng nhập hồ sơ này**.

### 6.2. Khách hàng và nhà cung cấp dịch vụ

| Mã chuẩn | Vai trò | Dữ kiện cần giữ | Điều không được tự suy diễn |
| --- | --- | --- | --- |
| **KH-08** | Khách mua chịu | Giá bán HH-08 160.000/chiếc; trong ca chính hạn mức trước bán còn **13.000.000** | Không lấy dư nợ cũ 2 triệu của **nhánh chặn tín dụng độc lập** làm số dư ca chính |
| **VC-01** | Cung cấp cước mua | Hóa đơn **IN-08 = 1.000.000** phát sinh 15/06 | Không hạch toán là cước giao khách |
| **VC-02** | Cung cấp cước giao khách | Phải trả cước vận tải hợp lệ **1.100.000** | Không tự chấp nhận yêu cầu 1.150.000 do phụ phí bị lặp |
| **NCC-09** | Đối tác thay thế trong **nhánh thử riêng** | Nhu cầu mua mới 10 chiếc chỉ chuyển sau khi xác nhận chưa có PO thay thế | Không đưa giao dịch NCC-09 vào ca chính |

Phải lưu tách biệt **mã đối tác**, **mã đăng ký**, **tài khoản ngân hàng** và **vai trò mua/bán/vận tải**. Một đối tác có thể có nhiều vai trò, nhưng không nên gộp bản ghi chỉ vì tên hiển thị giống nhau.

### 6.3. Trạng thái đối tác và hóa đơn là hai cấp khác nhau

Trong ca chính, **05/06** NCC-08 bị đình chỉ **đặt mua mới** vì đề nghị đổi tài khoản. Tuy nhiên PO-08 vẫn còn **40 chiếc** mở. Ngày **07/06**, trưởng mua phê duyệt **tiếp nhận phần còn lại của chính PO-08** mà không mở quyền đặt mới. Kế toán giữ **khóa thanh toán riêng** tới khi kiểm soát viên xác minh ngày **16/06** qua đầu mối đã đăng ký; yêu cầu đổi ngân hàng bị bác, tiếp tục sử dụng tài khoản cũ TK08 đã xác minh.

Điều này tạo ba quy tắc phải thể hiện trong dữ liệu kiểm thử và quyền:

- Không cấp quyền đặt PO mới khi đối tác đang bị giữ ở cấp mua hàng.
- Có thể xử lý một **đơn cũ** theo phê duyệt ngoại lệ rõ ràng, không tự gỡ khóa đối tác.
- Không thanh toán cho tới khi **khóa cấp thanh toán** đã được xử lý hợp lệ.

Không cần tạo sẵn trạng thái đình chỉ ngay tại baseline trước 01/06: đó là **sự kiện phát sinh ngày 05/06** dùng để kiểm tra workflow.

## 7. Tiền tệ, kỳ hạch toán, thuế và quy ước giá trị

### 7.1. Cấu hình VND và làm tròn

Dùng **VND** cho giá mua, giá bán, hóa đơn, công nợ và đối chiếu sổ của ca chính. Đơn giá 100.000 và 160.000 VND là giá trị nguyên; không có tỷ giá, thuế hoặc chiết khấu trong tình huống chính. Nếu hệ thống có trường “thuế mặc định” hoặc tự động áp chính sách thuế, phải cấu hình bài thử **không phát sinh thuế** hoặc dùng cách diễn đạt tương đương phù hợp hệ thống và ghi rõ lựa chọn; **không tuyên bố giao dịch thực tế được miễn thuế**.

Nên lưu trong bảng cấu hình:

```text
Currency                  = VND
Case timezone             = Asia/Ho_Chi_Minh (UTC+07:00)
Period                    = 2026-06-01 .. 2026-06-30
Period cut-off             = 2026-06-30 23:59 (giờ Việt Nam)
Purchase price per piece  = 100000
Sales price per piece     = 160000
Tax, discounts, FX effect = 0 (giả định riêng của ca)
Purchase freight          = 1000000 / 100 = 10000 VND/chiếc
```

Đồng thời kiểm tra cài đặt **độ chính xác số lượng**: HH-08 là số chiếc, các giao dịch nêu là số nguyên. Nếu ERP cho phép lượng lẻ theo mặc định, đó là một khả năng cấu hình, không có nghĩa được phép thay số lượng của đề bài.

### 7.2. Phân biệt thời gian nghiệp vụ và thời gian ERP nhận thông điệp

Ví dụ **DL-82** xuất thật ngày **11/06** nhưng phiếu xuất của kho thuê ngoài tới ERP lúc **07:30 ngày 12/06**. Đối chiếu vận tải phải dùng **ngày/giờ xuất thực** và mã chứng từ gốc, trong khi độ trễ đồng bộ ghi nhận từ hai timestamp này là **23 giờ** (từ 08:30 ngày 11/06 đến 07:30 ngày 12/06).

Không được coi “thời điểm ERP nhận” là “thời điểm hàng đã giao”. Thiết lập các trường `event_time`, `received_time`, `document_date`, `posting_date` theo ý nghĩa cụ thể mà ERP hỗ trợ; nếu cơ chế hệ thống khác, lập bảng quy đổi và ghi bằng chứng để không làm sai kỳ.

## 8. Khởi tạo và đối soát số dư đầu kỳ

**Dữ liệu mở đầu của ca chính TM-08** phải được thiết lập trước PR-08. Đây là phần dễ sai nhất khi các môi trường có dữ liệu demo hoặc bút toán mẫu có sẵn.

| Loại số dư tại đầu kỳ | Số lượng/giá trị | Điều kiện PASS |
| --- | ---: | --- |
| Tồn HH-08 trong K01 | **0 chiếc**, giá trị **0 VND** | Không có tồn ở A01, A02 hay lô L8 trước lần nhập đầu |
| Phải thu KH-08 | **0 VND** | Không mang dư nợ 2 triệu từ nhánh chặn tín dụng vào ca chính |
| Phải trả NCC-08 | **0 VND** | Chưa ghi IV-81/IV-82 |
| Phải trả VC-01, VC-02 | **0 VND** | Chưa có IN-08 hoặc hóa đơn cước giao |
| Tiền | **20.000.000 VND** | Dùng số dư mở đầu cho đối chiếu dòng tiền |
| Vốn đầu kỳ trong sổ giản lược | **20.000.000 VND** | Giữ cân đối phương trình tài sản = nợ phải trả + vốn |
| Chứng từ thương mại TM-08 | **Chưa phát sinh** | Chưa nạp PO-08, GR-81, AR-08 dưới dạng đã ghi sổ |

Để hệ thống mở sổ đúng, cần dùng **cơ chế nhập số dư đầu kỳ hoặc chứng từ khởi tạo** được ERP hỗ trợ và phê duyệt, sao cho bên Nợ/bên Có có cơ sở và **không tạo thêm thu nhập/chi phí ngoài tình huống**. Các mã tài khoản GL cụ thể phụ thuộc chart of accounts của môi trường; **bộ đề không cấp số hiệu tài khoản**, vì vậy không được tự tuyên bố một mã tài khoản là bắt buộc cho mọi ERP.

### 8.1. Phép kiểm cân bằng ngay sau khi khởi tạo

Trong sổ giản lược của tình huống:

```text
Tài sản đầu kỳ = Tiền 20.000.000 + Hàng 0 + Phải thu 0
               = 20.000.000 VND

Nguồn vốn đầu kỳ = Phải trả 0 + Vốn đầu kỳ 20.000.000
                 = 20.000.000 VND
```

**Không** ghi “số dư ngân hàng 20 triệu” thành một khoản **thu tiền trong tháng 6**, vì số tiền này là **số dư đầu kỳ**. Nếu môi trường cần tài khoản ngân hàng giả lập để phục vụ PAY-08, dùng dữ liệu thử và giữ kết quả mở sổ/nhật ký rõ ràng, tuyệt đối không kết nối chuyển tiền thật.

### 8.2. Tiêu chí loại bỏ dữ liệu demo

Trước khi chụp baseline, kiểm tra tất cả số dư theo **pháp nhân TM01, kỳ 06/2026 và mã HH-08/KH-08/NCC-08**. Bản ghi mẫu không liên quan có thể tồn tại ở tenant nhưng **không được ảnh hưởng số dư, chọn nhầm đối tác hoặc công nợ đang đối chứng**. Cách an toàn nhất là dùng môi trường thử sạch hoặc một công ty/kho và bộ mã có phạm vi dữ liệu được cô lập.

Ghi lại:

- Snapshot hoặc mã phiên bản dữ liệu trước khi chạy giao dịch.
- Danh sách bản ghi tạo mới cùng mã chuẩn và ID nội bộ.
- Ngày khóa sổ/thời gian múi giờ hệ thống.
- Báo cáo số dư đầu kỳ và nhật ký bút toán nhập số dư.
- Trạng thái xác nhận của người chịu trách nhiệm dữ liệu và kế toán.

## 9. Ánh xạ khái niệm sang Odoo, ERPNext, SAP và Dynamics

Không nên yêu cầu các ERP dùng **cùng tên màn hình**, vì cấu trúc dữ liệu và phiên bản khác nhau. Bài so sánh dùng **khái niệm nghiệp vụ chung** và bắt buộc ghi rõ sản phẩm/phiên bản, cấu hình kích hoạt và cách ánh xạ thực tế của mỗi môi trường. Các nhãn trong bảng là *gợi ý định hướng*, cần xác nhận trên phiên bản đang thử.

| Khái niệm chuẩn TM-08 | Odoo (định hướng) | ERPNext (định hướng) | SAP (tùy sản phẩm, ví dụ S/4HANA) | Dynamics (tùy ứng dụng/phiên bản) |
| --- | --- | --- | --- | --- |
| TM01 | Company | Company | Company code / tổ chức pháp nhân | Legal entity |
| HH-08 | Product có theo dõi tồn | Item với quản lý tồn | Material/product master | Released product/item |
| chiếc, kg/chiếc | UoM và thuộc tính weight | UOM và weight | Base unit và gross/net weight phù hợp | Inventory unit và physical dimensions/weight |
| NCC-08 và KH-08 | Vendor/Customer qua contact/partner | Supplier/Customer | Business Partner, vai trò vendor/customer | Vendor/Customer |
| K01, A01/A02 | Warehouse / location | Warehouse / vị trí theo cấu hình | Plant/storage location; vị trí chi tiết tùy chức năng kho | Site/warehouse/location tùy cấu hình kho |
| PR/PO/GR/IV | Quy trình mua, nhập và hóa đơn | Purchase Request/Order/Receipt/Invoice tương ứng | Quy trình purchase-to-pay | Purchase order/receipt/vendor invoice |
| Danh mục tài khoản và số dư mở đầu | Kế toán và bảng số dư khởi tạo | Chart of Accounts và opening entries | GL/migration theo phương án hệ thống | Ledger và opening balances |
| Mã chuẩn để đối chiếu | Mã hoặc tham chiếu ngoài | Mã hoặc trường tham chiếu | External reference/định danh nghiệp vụ phù hợp | External reference/định danh nghiệp vụ phù hợp |

**Không xem bảng này là hướng dẫn thao tác cố định.** Tên trường, mối quan hệ vật tư–kho, phạm vi accounting và tính năng handling unit/lô phụ thuộc sản phẩm, phiên bản, quốc gia, cấu hình và giấy phép. Ví dụ, “SAP” có thể là S/4HANA hoặc Business One với đối tượng khác; “Dynamics” có thể là Dynamics 365 Finance/Supply Chain Management hoặc Business Central. Trước khi thao tác, phải ghi **sản phẩm chính xác**, không kết luận “SAP hỗ trợ/không hỗ trợ” chỉ dựa trên một cấu hình.

### 9.1. Bảng ánh xạ thực thi cần hoàn thiện

| Mã chuẩn | Loại | Odoo ID + trường tham chiếu | ERPNext ID + tham chiếu | SAP ID + tham chiếu | Dynamics ID + tham chiếu |
| --- | --- | --- | --- | --- | --- |
| TM01 | Pháp nhân | … | … | … | … |
| K01/A01/A02 | Kho/vị trí | … | … | … | … |
| HH-08 | Hàng hóa | … | … | … | … |
| NCC-08 | Nhà cung cấp | … | … | … | … |
| KH-08 | Khách hàng | … | … | … | … |
| VC-01/VC-02 | Đơn vị vận tải | … | … | … | … |
| L8 | Lô | … | … | … | … |

Dấu `…` là **ô để người thực hành điền bằng chứng thực tế**, không phải dữ liệu đã được thử nghiệm. Cần bổ sung **tên phiên bản, cách cấu hình, đối tượng nội bộ và chứng cứ màn hình/báo cáo** trước khi coi ô đó đạt.

## 10. Trình tự chuẩn bị bốn môi trường đối chứng

Một quy trình thao tác lặp lại được nên dùng cùng **thứ tự phụ thuộc** ở mọi môi trường:

| Bước | Việc cần làm | Bằng chứng hoàn tất |
| --- | --- | --- |
| **1. Định danh môi trường** | Ghi sản phẩm, phiên bản/build, tên tenant, mô-đun kích hoạt, ngôn ngữ, timezone | Phiếu thông tin môi trường, người thực hiện, ngày |
| **2. Tạo/cô lập TM01** | Chọn pháp nhân, lịch kỳ 06/2026, VND, tài khoản và cơ chế nhập số dư | Pháp nhân có sổ thử và cấu hình kỳ chính xác |
| **3. Thiết lập kho và vị trí** | K01, A01, A02; hỗ trợ lô và kiện khi có trong phạm vi | Màn hình/bản ghi kho và khả năng nhận xuất |
| **4. Tạo đơn vị tính** | chiếc làm UoM tồn/mua/bán; 1 kg/chiếc là thông số khối lượng | Kiểm tra số lượng không bị nhân/chia đơn vị |
| **5. Tạo HH-08** | Mã, loại tồn kho, giá mua/bán, lô và cấu hình định giá theo giả định | Danh mục HH-08, tồn hiện tại bằng 0 |
| **6. Tạo các đối tác chuẩn** | NCC-08, KH-08, VC-01, VC-02; xác minh quy tắc NCC-08–HH-08–M01 | Bảng đối tác/điều kiện có mã tham chiếu |
| **7. Gán quyền và chính sách** | Tách người đề nghị/xác minh/phê duyệt, khóa mua/khóa thanh toán độc lập | Ma trận quyền, kiểm tra hành vi cấm |
| **8. Nạp/xác minh số dư đầu kỳ** | Hàng 0, AR 0, AP 0, tiền 20 triệu, vốn mở đầu 20 triệu | Báo cáo đối soát nền, chứng từ khởi tạo |
| **9. Kiểm tra dữ liệu và snapshot** | Kiểm tra trùng mã, dữ liệu demo, kỳ, UoM, đối tác và số dư | Nhật ký baseline PASS, ảnh chụp/điểm khôi phục |
| **10. Mở phiên chạy cùng kịch bản** | Tạo PR-08, PO-08 và các sự kiện đúng thời điểm | Nhật ký thực thi và mã tham chiếu xuyên ERP |

**Điểm khóa:** chưa qua bước 9 thì **không chạy PO-08 hoặc GR-81**. Nếu phát hiện thiết lập sai sau khi đã chạy, phải đặt lại baseline hoặc thực hiện sửa chữa có dấu vết và chứng minh tính tương đương, tránh sửa âm thầm làm mất khả năng tái lập.

## 11. Bảng kiểm dữ liệu trước khi phát sinh PR-08

Đây là checklist kiểm tra có thể dùng như biên bản nghiệm thu **dữ liệu nền**:

- [ ] Tất cả môi trường được gắn cùng tình huống `TM-08 / thuong-mai`, ghi chính xác sản phẩm và phiên bản.
- [ ] Pháp nhân **TM01**, tổ chức mua **M01**, kho **K01**, vị trí **A01/A02** được cấu hình hoặc có ánh xạ được giải trình.
- [ ] **HH-08** là hàng quản lý tồn, mua/bán bằng **chiếc**, khối lượng **1 kg/chiếc** và mã lô **L8** có cơ chế theo dõi.
- [ ] Giá mua cơ sở **100.000 VND/chiếc**, giá bán **160.000 VND/chiếc**; không tự cộng thuế, chiết khấu hoặc tỷ giá.
- [ ] NCC-08 có **DK08**, tài khoản thử **TK08**, quyền bán **HH-08 cho M01 đến 30/06**; không dùng hồ sơ trùng NCC-88 chưa xác minh.
- [ ] KH-08, VC-01, VC-02 được định danh riêng; không tạo sẵn hóa đơn và công nợ sẽ phát sinh trong tháng.
- [ ] Có phân biệt người yêu cầu, xác minh, duyệt; quy tắc khóa đối tác, hóa đơn và thanh toán được mô tả tách biệt.
- [ ] Tồn đầu **0 chiếc**, giá trị **0**; AR/AP đầu kỳ **0**; tiền và vốn đầu kỳ **20.000.000 VND** mỗi khoản.
- [ ] Chốt kỳ **30/06/2026 23:59 giờ Việt Nam**; không có giao dịch kỳ khác trong baseline.
- [ ] Bảng ánh xạ mã chuẩn–ID nội bộ và nơi lưu chứng cứ đã được tạo.
- [ ] Snapshot hoặc phương án đặt lại dữ liệu được ghi nhận và có thể kiểm tra.
- [ ] Người thực hiện đã ghi rõ những tính năng phải cấu hình/tùy chỉnh hoặc chưa kiểm chứng, không coi đó là kết quả PASS.

## 12. Bước đối chứng đầu tiên: dùng đúng PO-08 và GR-81

Theo dữ kiện TM-08, hai hệ thống **Odoo** và **ERPNext** phải **dừng đối chứng lần đầu tại GR-81**; sau đó có thể dùng lại **đúng mã PO-08, HH-08 và mốc GR-81** khi so với SAP hoặc Dynamics. Mục tiêu là đánh giá **cùng một sự kiện**, không đem kết quả cuối kỳ của hệ thống này so với kết quả đầu tháng ở hệ thống khác.

### 12.1. Dữ liệu cần thiết để tự chạy mốc đầu

- **PR-08:** phê duyệt **01/06/2026**, nhu cầu **100 chiếc HH-08**.
- **PO-08:** ngày **02/06**, nhà cung cấp **NCC-08**, **100 chiếc × 100.000 VND = 10.000.000 VND**.
- **GR-81:** ngày **04/06**, nhận **60 chiếc**, **lô L8**, **kiện HU-81**, **vị trí A01** trong K01.
- **IV-81:** hóa đơn cùng ngày, số tiền **6.000.000 VND**, được chấp nhận theo chính sách lập hóa đơn **theo hàng đã nhận**, **chưa thanh toán**.
- **Chưa có** cước mua IN-08, GR-82, SO-08 hoặc các sự kiện phát sinh sau đó tại thời điểm chốt phép đối chứng đầu tiên.

Nếu đối chứng chỉ ở **ngay sau phiếu nhận GR-81** mà chưa ghi IV-81, phải ghi rõ trạng thái đó; đừng so công nợ của bản **sau hóa đơn** với bản **trước hóa đơn**. Để kiểm tra đầy đủ cả giá trị công nợ, hãy dùng hai mốc con thống nhất: **(A) nhận GR-81; (B) chấp nhận IV-81**.

### 12.2. Các phép đối soát tại hai mốc con

| Chỉ số | Mốc A: sau GR-81 | Mốc B: sau IV-81 |
| --- | ---: | ---: |
| Số lượng đặt PO-08 | 100 chiếc | 100 chiếc |
| Số đã nhận | **60 chiếc** | **60 chiếc** |
| Số còn mở để nhận | **40 chiếc** | **40 chiếc** |
| Giá trị hàng đã nhận theo giá mua ban đầu | **6.000.000 VND** | **6.000.000 VND** |
| Giá trị đủ điều kiện lập hóa đơn theo lượng đã nhận | **6.000.000 VND** | **6.000.000 VND** |
| Hóa đơn IV-81 đã được chấp nhận | Chưa | **6.000.000 VND** |
| Phải trả NCC-08 do IV-81 | Chưa phát sinh từ hóa đơn này | **6.000.000 VND**, chưa trả |
| Tồn HH-08 trong K01 | **60 chiếc** | **60 chiếc** |
| Cước mua đã phân bổ | **0** | **0** |

**Công thức kiểm tra:**

```text
Đã nhận                          = 60 chiếc
Còn mở                           = 100 - 60 = 40 chiếc
Giá trị nhận và hóa đơn đủ điều kiện = 60 × 100.000
                                 = 6.000.000 VND
Giá trị phần PO chưa nhận        = 40 × 100.000 = 4.000.000 VND
Tồn HH-08 sau GR-81             = 0 + 60 = 60 chiếc
```

Tùy quy tắc kế toán, giữa mốc A và B có thể xuất hiện tài khoản hàng nhận chưa hóa đơn hoặc hạch toán tạm. Kết quả cần kiểm tra là **trạng thái giao dịch và số dư sau mốc tương ứng**, không buộc hai hệ thống có đúng cùng số dòng bút toán hoặc cùng tên tài khoản trung gian.

### 12.3. Bộ bằng chứng bắt buộc khi chấm mốc GR-81

Mỗi môi trường cần lưu:

1. **Mã chuẩn và mã nội bộ:** PR-08, PO-08, GR-81, IV-81, HH-08, NCC-08.
2. **Cấu hình:** sản phẩm/phiên bản, pháp nhân, kho, đơn vị tính, tiền tệ, chính sách lập hóa đơn theo hàng nhận và phương pháp định giá đã chọn.
3. **Chứng từ nguồn:** PO 100 chiếc, GR 60 chiếc lô L8/A01, hóa đơn 6 triệu và trạng thái chưa thanh toán.
4. **Báo cáo:** tồn kho 60, số PO còn mở 40, giá trị phù hợp, AP của NCC-08 sau IV-81 là 6 triệu.
5. **Mốc thời gian:** ngày nghiệp vụ và thời điểm ghi sổ; nếu nhập dữ liệu hồi cứu, ghi rõ thao tác thử và cấu hình cho phép.
6. **Giới hạn:** chức năng nào tự động, cần cấu hình, bổ sung thao tác hoặc không kiểm chứng được.

Thêm một cột **“Chứng cứ đã chạy thực tế”** và một cột **“Chỉ đối chiếu tài liệu”**. Một nhận định dựa trên tài liệu sản phẩm không đồng nghĩa đã vượt qua bài kiểm tra trong môi trường của người học.

## 13. Mẫu biên bản so sánh kết quả giữa các nền tảng

Bảng dưới để trống các ô kết quả nhằm tránh tuyên bố sản phẩm đã đạt khi chưa có lần chạy thật.

| Tiêu chí | Kết quả chuẩn | Odoo | ERPNext | SAP | Dynamics |
| --- | --- | --- | --- | --- | --- |
| Mã HH-08 và đơn vị chiếc | Một mã, không đổi đơn vị | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| NCC-08, DK08, TK08 | Đúng danh tính, ngân hàng giả lập | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| Pháp nhân TM01, kho K01 | Đúng phạm vi và địa điểm | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| Số dư mở đầu | Hàng/AR/AP 0; tiền 20 triệu | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| PO-08 | 100 chiếc; 10 triệu | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| GR-81 | Nhận 60, còn 40 | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| IV-81 | 6 triệu, chưa trả | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| Tồn HH-08 sau GR-81 | 60 chiếc, theo lô L8/A01 | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |
| Bằng chứng đối soát | Mã chứng từ, số lượng, giá trị, thời điểm | Chưa chạy | Chưa chạy | Chưa chạy | Chưa chạy |

Khi đã chạy, thay “Chưa chạy” bằng một trong bốn trạng thái thống nhất:

- **PASS:** có bằng chứng đạt đúng kết quả và giả định chuẩn.
- **PASS CÓ ĐIỀU KIỆN:** đạt kết quả bằng cấu hình hoặc thao tác bổ sung được ghi rõ; còn ràng buộc cần chú ý.
- **FAIL:** đã chạy cùng điều kiện nhưng kết quả khác và chưa có giải thích/khắc phục hợp lệ.
- **NOT TESTED:** chưa thực hiện phép thử hoặc thiếu điều kiện/bằng chứng để kết luận.

Có thể lưu thêm **mức công sức** (số bước cấu hình, thao tác, yêu cầu tùy biến), **nguy cơ vận hành** và **khả năng truy vết**. Không nên cho điểm một ERP cao hơn chỉ vì người thực hành quen giao diện hơn; phải giữ nguyên phép thử và tiêu chí chấm.

## 14. Kiểm soát dữ liệu thử, lỗi nhập và tính lặp lại

### 14.1. Những lỗi làm sai phép đối chứng

| Lỗi chuẩn bị | Hệ quả | Cách phát hiện/khắc phục |
| --- | --- | --- |
| Nạp 60 chiếc GR-81 thành tồn đầu rồi nhận lần nữa | Tồn 120 chiếc | Đối chiếu snapshot baseline tồn 0 trước GR |
| Dùng đơn vị “thùng” nhưng quên hệ số quy đổi | Số lượng và giá trị sai | Đưa tất cả giao dịch về **chiếc** và đối chiếu 1:1 |
| Tự thêm VAT hoặc chiết khấu | IV-81 không còn 6 triệu | Kiểm tra giả định thuế/chiết khấu bằng 0 của ca chính |
| Nhập cước mua 1 triệu trước ngày 15/06 | Mốc GR-81 không còn cùng giá mua cơ sở | Đối chiếu ngày phát sinh, không seed giao dịch tương lai |
| Gộp M01 và TM01 thành một mã không có giải trình | Sai quyền mua NCC-08 | Lưu quy tắc đối tác theo đúng cấp tổ chức |
| Chấp nhận NCC-88 vì có số ngân hàng khác | Rủi ro hồ sơ trùng DK08 | Đưa yêu cầu sang xác minh, chặn phê duyệt tự động |
| Gắn 2 triệu dư nợ của nhánh tín dụng vào ca chính | Số dư AR đầu kỳ sai | Dùng snapshot riêng cho mỗi nhánh, không cộng dồn |
| Dùng ngày ERP nhận DL-82 làm ngày xuất thực | Sai đối soát giao nhận | Lưu riêng ngày xuất thực 11/06 và ERP nhận 12/06 |
| Gửi lại một nghiệp vụ nhưng ghi nhận lần hai | Trùng xuất/nhập, ngân hàng hoặc công nợ | Giữ mã idempotency/tham chiếu gốc và phát hiện trùng |
| Đưa hóa đơn cước giao VC-02 vào giá nhập | Tồn và giá vốn sai | VC-02 thuộc chi phí bán hàng, tách khỏi cước mua VC-01 |

### 14.2. Quản trị phiên chạy và đặt lại dữ liệu

Một bộ chứng cứ nên có **run ID**, tên sản phẩm/phiên bản, người thực hiện, ngày, snapshot nguồn, seed version, trạng thái giao dịch và báo cáo kết quả. Dùng cùng danh sách kiểm để mỗi người thực hành có thể lặp lại trên một tenant khác.

Nếu môi trường không hỗ trợ snapshot dữ liệu trực tiếp, có thể dùng **công ty thử riêng, tenant riêng hoặc quy trình tái tạo từ cấu hình và số dư đã kiểm chứng**, miễn đủ để khôi phục cùng baseline. Không nên xóa chứng từ đang ghi sổ một cách tùy tiện để “làm sạch”; thao tác hủy/reverse phải phù hợp thiết kế, hoặc tạo môi trường thử mới.

**Quy tắc nhất quán:** sau khi hoàn thành một phép thử độc lập, **khôi phục dữ liệu đầu vào của phép thử đó** trước khi chạy phép thử tiếp theo. Không cộng dồn ca tín dụng, bán chiếc cuối, thuế, liên công ty hay vốn lưu động vào ca chính TM-08.

## 15. Kiểm tra đối chứng cuối kỳ sau khi đã thiết lập dữ liệu nền

Mục tiêu chính của bài vẫn là chuẩn bị dữ liệu và dừng sớm tại GR-81. Tuy nhiên, cần biết **những số cuối kỳ sẽ dùng để phát hiện sai dữ liệu đầu vào** khi bài thực hành tiếp theo chạy trọn luồng.

Giữ các giao dịch chính: nhập **60 + 40 = 100 chiếc**; bán và giao **75 chiếc**; khách trả **5 chiếc**; cước mua **1.000.000 đồng** phân bổ cho cả lô; giá bán **160.000 đồng/chiếc**; thu khách **8.000.000 đồng**; ngân hàng thanh toán NCC-08 **10.000.000** và VC-01 **1.000.000**; cước giao khách hợp lệ của VC-02 **1.100.000**, chưa chi.

### 15.1. Đối chiếu hàng, doanh thu, công nợ và tiền

```text
Tồn cuối (chiếc)        = 0 + 100 - 75 + 5 = 30

Cước mua/chiếc         = 1.000.000 / 100 = 10.000
Giá vốn/chiếc          = 100.000 + 10.000 = 110.000
Tồn cuối (VND)         = 30 × 110.000 = 3.300.000
Giá vốn thuần          = (75 - 5) × 110.000 = 7.700.000

Doanh thu bán          = 75 × 160.000 = 12.000.000
Giảm doanh thu trả hàng= 5 × 160.000 = 800.000
Doanh thu thuần        = 11.200.000
Lãi gộp                = 11.200.000 - 7.700.000 = 3.500.000
Kết quả sau cước bán   = 3.500.000 - 1.100.000 = 2.400.000

Phải thu cuối          = 12.000.000 - 800.000 - 8.000.000 = 3.200.000
Phải trả NCC-08        = 10.000.000 - 10.000.000 = 0
Phải trả VC-01         = 1.000.000 - 1.000.000 = 0
Phải trả VC-02         = 1.100.000 (chưa chi)
Tiền cuối              = 20.000.000 + 8.000.000 - 11.000.000
                       = 17.000.000
```

**Kiểm cân bằng sổ cái giản lược tại 30/06:**

```text
Tài sản:    Tiền 17.000.000 + AR 3.200.000 + Tồn 3.300.000
          = 23.500.000

Nguồn vốn:  AP VC-02 1.100.000 + Vốn đầu kỳ 20.000.000
            + Kết quả kỳ 2.400.000
          = 23.500.000
```

Số liệu này là **mốc kết quả sau khi chạy toàn bộ ca chính**. Nếu mới dừng ở GR-81, không nên điền kết quả 30 chiếc hoặc 17 triệu tiền cuối kỳ vào báo cáo của phiên chạy đầu.

### 15.2. Cước giao khách và idempotency là phép kiểm phụ thuộc dữ liệu nền

Vì 1 chiếc = 1 kg, hai lần giao **50** và **25** chiếc tương ứng **50** và **25 kg**, không vượt tải **50 kg mỗi xe**.

| Chuyến | Khối lượng | Tiền trước phụ phí | Phụ phí một lần | Cước hợp lệ |
| --- | ---: | ---: | ---: | ---: |
| FO-81 | 50 kg | 200.000 + 8.000 × 50 = **600.000** | 50.000 | **650.000** |
| FO-82 | 25 kg | 200.000 + 8.000 × 25 = **400.000** | 50.000 | **450.000** |
| **Tổng** | **75 kg** | **1.000.000** | **100.000** | **1.100.000** |

VC-02 đề nghị **1.150.000** do lặp một phụ phí 50.000; chấp nhận **1.100.000** sau điều chỉnh. Đây là **chi phí bán hàng** và khoản phải trả chưa thanh toán, không cộng vào giá tồn. Khi máy quét gửi lại cùng tác vụ lấy 25 chiếc của DL-82, tồn kho phải giảm **một lần**. Khi gửi lại RT-08 với cùng mã, không tạo thêm kiện HU-RT08 hoặc chứng từ giảm công nợ lần hai.

Các kiểm tra này chỉ có ý nghĩa khi **mã HH-08, đơn vị chiếc, lô L8, kho K01, mã chứng từ gốc và giá trị VND** đã được thiết lập nhất quán từ đầu.

## 16. Phân tách dữ liệu của các nhánh độc lập

Phụ lục TM-08 có nhiều bài thử kiểm soát; một số dùng cùng mã hàng hoặc khách hàng nhưng **không cùng số dư khởi đầu**. Chúng cần snapshot hoặc namespace riêng.

| Nhánh thử | Dữ liệu đầu vào đặc thù | Điều kiện tách khỏi ca chính |
| --- | --- | --- |
| **NCC-88 trùng hồ sơ** | Cùng DK08, tài khoản khác TK08 | Chờ xác minh; không tự thay tài khoản NCC-08 |
| **Sai lệch IV-81** | Bản nháp 61 chiếc với dung sai số lượng bằng 0 | Lệch **1 chiếc = 100.000 VND**; giữ nháp, chỉ ghi bản đúng 60; không tăng AP ca chính do bản lỗi |
| **Tín dụng SO-CR08** | Hạn mức 13 triệu, dư nợ cũ **2 triệu**, đơn mới 12 triệu | Tổng dự kiến 14 triệu, vượt 1 triệu; chỉ riêng nhánh này có nợ cũ |
| **Bán chiếc cuối POS-08/WEB-08** | K01 có **đúng 1 chiếc** khả dụng, chưa giữ, không tồn âm | Một kênh giữ trước; kênh kia chờ; đặt lại trước lần thử đảo người thắng |
| **Thuế mô phỏng** | Thuế giả lập **10%** trên AR-08 và CM-08 | Thuế đầu ra 1,2 triệu, giảm 80.000; **không cộng vào ca chính thuế bằng 0** |
| **Liên công ty IC-08** | TM01–TM02, hàng riêng **HH-IC**; 10 chiếc × 200.000 | Giao dịch 2 triệu theo lịch 30/06–01/07, không nhập vào HH-08/KH-08 |
| **Vốn lưu động độc lập** | Sổ toàn công ty **30 ngày**, đơn vị **triệu đồng** | Không trộn số dư AR, hàng và AP của bảng này với PO-08 |

Ví dụ với nhánh tín dụng, sau khi KH-08 trả **1.500.000 đồng nợ cũ**, tổng sử dụng tín dụng của đơn thử trở thành **12.500.000**, còn **500.000**; đó là kết quả **riêng** của nhánh SO-CR08, không được thay số phải thu cuối **3.200.000** của ca TM-08.

Tương tự, giao dịch liên công ty IC-08 dùng **HH-IC**, không được “mượn” 10 chiếc tồn của HH-08; nhánh vốn lưu động tính theo **triệu đồng** và sử dụng số dư bình quân theo kỳ 30 ngày, không sử dụng để tính hàng tồn của K01.

## 17. Bài thực hành tự làm: chuẩn hóa và kiểm chứng bộ dữ liệu

### Đề bài

Bạn có bốn môi trường thử ERP, dự định so sánh một quy trình mua hàng–kho–kế toán. **Chưa có bằng chứng hệ thống nào đã vượt qua bài thử.** Hãy chuẩn bị cùng bộ dữ liệu `thuong-mai / TM-08` với những giả định:

- Công ty **TM01**, tổ chức mua **M01**, kho **K01**, vị trí **A01/A02**; thời gian **06/2026**, giờ Việt Nam, chốt kỳ **30/06 lúc 23:59**.
- Hàng **HH-08**, đơn vị tồn/mua/bán **chiếc**, khối lượng **1 kg/chiếc**; giá mua ban đầu **100.000 VND/chiếc**, giá bán **160.000 VND/chiếc**; thuế, chiết khấu và tỷ giá **0** trong ca chính.
- NCC-08 có **DK08** và tài khoản giả **TK08**, được phép bán HH-08 cho M01 tới **30/06**; hồ sơ đề xuất NCC-88 cùng DK08 nhưng thay tài khoản đang **chờ xác minh**.
- Đầu kỳ: **0 chiếc tồn**, **0 phải thu**, **0 phải trả**, **20.000.000 VND tiền**, **20.000.000 VND vốn** trong sổ giản lược.
- **PR-08** được duyệt **01/06** cho 100 chiếc; **PO-08** đặt ngày **02/06**, tổng **10.000.000 VND**.
- **GR-81** nhận **60 chiếc** vào **04/06**, lô **L8**, kiện **HU-81** tại **A01**; hóa đơn **IV-81** đúng **6.000.000 VND**, chưa trả. Theo chính sách bài thử, chỉ lập hóa đơn theo **hàng đã nhận**.

**Yêu cầu người học:**

1. Lập bảng ánh xạ **TM01, M01, K01, HH-08, NCC-08, KH-08, VC-01, VC-02, chiếc và VND** sang đối tượng tương ứng của từng môi trường. Nêu những trường có thể khác tên nhưng phải giữ cùng ý nghĩa.
2. Lập checklist để chứng minh **baseline trước PR-08** sạch và cân bằng, gồm bằng chứng số dư và cách đặt lại dữ liệu.
3. Tạo PO-08 và xử lý GR-81, IV-81 theo chính sách mẫu. Tính **số lượng nhận, số còn mở, giá trị đã nhận, giá trị đủ điều kiện lập hóa đơn, tồn và phải trả** tại mốc chung.
4. Nếu người dùng đề nghị tạo NCC-88 có cùng DK08 nhưng tài khoản mới, hoặc nhập một hóa đơn nháp **61 chiếc** khi dung sai số lượng bằng 0, hãy xác định điều kiện nào phải chặn và lý do.
5. Lập bảng so sánh bốn môi trường, tách các cột **đã thực hiện**, **chỉ đọc tài liệu**, **mã chứng từ**, **số lượng/giá trị thực tế**, **sai lệch so với chuẩn** và **cách xử lý**.
6. Khi dùng lại dữ liệu để chạy hết ca chính (với tổng nhập 100, giao 75, nhận trả lại 5, cước mua 1 triệu phân bổ theo lượng, khách trả 8 triệu và đã chi 11 triệu cho NCC-08/VC-01), dự đoán **tồn cuối theo chiếc và giá trị, phải thu khách, tiền cuối kỳ**. Giả định giá bán 160.000/chiếc, cước giao khách 1.100.000 chưa chi. Phần này là **kiểm chứng dự kiến sau toàn ca**, không dùng thay cho mốc GR-81.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Ánh xạ:** TM01 là pháp nhân; M01 là tổ chức mua/điều kiện quyền mua; K01/A01/A02 là kho/vị trí; HH-08 là hàng tồn theo chiếc; NCC-08 là supplier/vendor có DK08 và TK08; KH-08 là customer; VC-01/VC-02 là đối tác cước mua/cước bán. Ghi bản ghi nội bộ và nơi lưu mã tham chiếu TM-08. Không buộc các ERP có cùng nhãn giao diện.

**2. Baseline:** tồn 0, AP/AR 0; tiền 20 triệu, vốn 20 triệu; tài sản và nguồn vốn đều **20 triệu**. Kiểm tra không có chứng từ TM-08 đã ghi sổ, thuế mặc định không làm phát sinh tiền thuế, UoM đều chiếc, VND và kỳ đúng, có snapshot/khả năng dựng lại.

**3. Mốc GR-81/IV-81:** `100 - 60 = 40 chiếc` còn mở; số nhận `60`, giá trị nhận và hóa đơn `60 × 100.000 = 6.000.000 VND`; tồn từ 0 lên 60 chiếc. Sau IV-81, AP NCC-08 là **6 triệu chưa thanh toán**. Chưa cộng cước mua vì IN-08 chỉ phát sinh 15/06.

**4. Chặn:** NCC-88 trùng **DK08** với NCC-08 nhưng thay tài khoản, chuyển sang kiểm tra, không cấp quyền giao dịch ngay. Với bản nháp 61 chiếc, sai lệch so với 60 chiếc đủ điều kiện là **1 chiếc = 100.000 VND**, dung sai bằng 0 nên **không ghi hóa đơn sai**; ghi bản đúng 60 theo quy tắc chống trùng.

**5. So sánh:** mỗi môi trường phải ghi sản phẩm/phiên bản và minh chứng của một lần chạy. Ô không có chứng cứ là **NOT TESTED**, không cho điểm PASS theo quảng cáo. Nếu số báo cáo bằng nhau nhưng một hệ cần thao tác tùy chỉnh, ghi **PASS CÓ ĐIỀU KIỆN**.

**6. Cuối ca:** tồn `100 - 75 + 5 = 30 chiếc`; giá vốn đơn vị sau cước `100.000 + 1.000.000/100 = 110.000`, tồn `30 × 110.000 = 3.300.000 VND`. Phải thu `75 × 160.000 - 5 × 160.000 - 8.000.000 = 3.200.000`. Tiền `20.000.000 + 8.000.000 - 11.000.000 = 17.000.000`. Cước giao khách 1,1 triệu là **chi phí bán hàng**, không cộng vào giá tồn; nhà vận tải VC-02 còn phải trả 1,1 triệu.

</details>

## 18. Kết quả cần bàn giao sau lab

Một lần chuẩn bị đạt yêu cầu nên có:

| Hồ sơ | Nội dung cần có |
| --- | --- |
| **Đặc tả dữ liệu chuẩn TM-08** | Pháp nhân, kho, hàng, đối tác, UoM, tiền tệ, ngày, số dư, giả định và các mã chuẩn |
| **Bảng ánh xạ** | Canonical ID → ID nội bộ và tham chiếu tại từng ERP, phiên bản được chạy |
| **Biên bản baseline** | Báo cáo tồn/AR/AP/tiền/vốn đầu kỳ, kiểm tra kỳ và quyền truy cập, snapshot |
| **Nhật ký tạo cấu hình** | Quy tắc định giá, lô/vị trí, workflow đối tác, thuế 0, hạch toán và giới hạn có ghi nhận |
| **Bằng chứng mốc GR-81** | PO 100, nhận 60, còn 40, giá trị 6 triệu, hóa đơn 6 triệu và trạng thái chưa thanh toán |
| **Bảng so sánh có điều kiện** | PASS/FAIL/NOT TESTED, chứng cứ thực chạy tách với thông tin tài liệu, sai khác và nguyên nhân |
| **Kế hoạch đặt lại dữ liệu** | Cách phục hồi trước nhánh thử độc lập, mã phiên chạy và người chịu trách nhiệm |

**Kết luận:** chỉ khi các môi trường dùng cùng **HH-08, NCC-08, KH-08, K01, đơn vị chiếc, VND, số dư mở đầu và cùng sự kiện GR-81**, kết quả so sánh mới có ý nghĩa. Chuẩn hóa dữ liệu trước giúp nhóm triển khai ERP tách bạch khác biệt của sản phẩm với khác biệt do cấu hình hoặc đầu vào, đồng thời tạo nền truy vết chắc chắn cho fit–gap, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, SIT/UAT và chuyển đổi vận hành.

