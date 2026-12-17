# Goods receipt thành phẩm và tác động đến định giá tồn kho trong SAP

## 1. Bối cảnh và mục tiêu học tập

Trong quy trình **thực hiện sản xuất**, hàng hóa vừa hoàn tất trên dây chuyền chưa đồng nghĩa tồn kho trên SAP đã tăng. Bộ phận kho hoặc hệ thống cần ghi nhận nghiệp vụ **goods receipt (GR) – nhập kho thành phẩm** từ lệnh sản xuất. Khi chứng từ được hạch toán thành công, số lượng thành phẩm và, với tồn kho được định giá, giá trị tồn kho trên sổ kế toán thay đổi. Chi phí đã tập hợp trên lệnh sản xuất đồng thời được đối chiếu với giá trị thành phẩm nhập kho.

Đây là một điểm giao quan trọng của **SAP_FUNCTIONAL**: kiểm chứng quy trình nghiệp vụ SAP trên các phân hệ sản xuất **PP**, quản lý vật tư **MM**, tài chính **FI** và kiểm soát chi phí **CO**; đối chiếu dữ liệu chủ, chứng từ vật tư, chứng từ kế toán và chi phí theo lệnh để xác định nguồn sai lệch. Bài học tập trung vào **GR thành phẩm từ production order**, không phải nhập hàng mua từ nhà cung cấp.

Sau bài này, người học có thể:

1. Diễn giải điều kiện phát sinh GR thành phẩm, các chứng từ liên quan và ý nghĩa của movement type **101** và **102**.
2. Phân biệt **số lượng tồn kho**, **giá trị tồn kho**, **giá hạch toán của vật tư** và **chi phí thực tế đã ghi nhận trên production order**.
3. Tính tác động nhập kho đến số lượng và giá trị với **price control S (standard price)** và **V (moving average price)** trong các giả định rõ ràng.
4. Đối chiếu chuỗi PP → MM → FI/CO, nhận biết chênh lệch chi phí sản xuất và cách xử lý khi khóa sổ.
5. Xác định nguyên nhân của các tình huống nhập sai số lượng, sai ngày, sai plant, lệch tài khoản hoặc chênh lệch giữa kế hoạch và thực tế.

## 2. GR thành phẩm nằm ở đâu trong quy trình sản xuất?

Luồng minh họa cho sản xuất rời rạc (*discrete manufacturing*) thường gồm:

~~~mermaid
flowchart TD
    A["Planned order / kế hoạch sản xuất"] --> B["Production order PP"]
    B --> C["Release và thực hiện sản xuất"]
    C --> D["Goods issue vật tư 261"]
    C --> E["Xác nhận công đoạn, hoạt động, chi phí"]
    D --> F["Tập hợp chi phí trên production order"]
    E --> F
    C --> G["Goods receipt thành phẩm 101"]
    G --> H["Material document: tăng tồn kho"]
    G --> I["Accounting document: biến động giá trị nếu có định giá"]
    G --> J["Ghi có giá trị GR cho production order trong CO"]
    H --> K["Tồn kho được quản lý theo stock type, plant, storage location"]
    F --> L["Đối chiếu chi phí thực tế và giá trị GR"]
    J --> L
    L --> M["WIP / variance / settlement theo kỳ và cấu hình"]
~~~

### Các khái niệm cần phân biệt

| Khái niệm | Vai trò | Điều không nên suy luận |
|---|---|---|
| **Production order** | Đối tượng chỉ đạo và tập hợp chi phí sản xuất một vật tư, số lượng và phương án sản xuất | Tạo hoặc release lệnh không tự làm tăng tồn kho thành phẩm |
| **Goods issue (GI) 261** | Xuất vật tư cho production order, làm giảm tồn kho vật tư và ghi chi phí phù hợp lên lệnh | Không phải nhập thành phẩm; số lượng vật tư đã xuất không phải số lượng thành phẩm hoàn tất |
| **Confirmation** | Xác nhận số lượng/công đoạn, thời gian và hoạt động đã thực hiện; có thể kích hoạt ghi nhận tự động theo cấu hình | Xác nhận công đoạn không phải lúc nào cũng đồng nghĩa đã có GR thành phẩm |
| **Goods receipt 101 từ production order** | Hạch toán số lượng thành phẩm đã nhận; có thể phát sinh chứng từ FI và ghi có production order theo giá trị nhận | Không mặc định bằng chi phí thực tế của lệnh hoặc giá bán cho khách hàng |
| **Goods receipt reversal 102** | Đảo nghiệp vụ 101 khi cần sửa sai theo chứng từ gốc, nếu điều kiện hệ thống cho phép | Không dùng để thay thế một phiếu xuất bán hay một điều chỉnh tồn kho không có nguồn gốc |
| **Settlement / actual costing** | Xử lý chi phí dở dang, chênh lệch sản xuất và phân bổ/điều chỉnh giá trị khi khóa sổ theo cấu hình | Không thể coi phần chênh lệch chi phí đã tự động nhập vào tồn kho ngay tại thời điểm 101 |

Trong nhiều kịch bản, kho dùng **MIGO** với nghiệp vụ Goods Receipt → Order, movement type **101**, hoặc ứng dụng Fiori tương đương. Nếu routing/control key hay thao tác xác nhận được cấu hình **automatic goods receipt**, GR có thể phát sinh khi xác nhận phù hợp. Người vận hành phải kiểm tra đã có GR tự động trước khi ghi thủ công để tránh nhập kho hai lần.

## 3. Điều kiện và dữ liệu gốc trước khi nhập kho

Một nghiệp vụ 101 hợp lệ cần xác định đúng cả **hàng hóa** lẫn **đối tượng chi phí**:

| Nhóm dữ liệu | Những trường cần kiểm tra | Vì sao ảnh hưởng kết quả |
|---|---|---|
| **Production order** | Mã lệnh, material thành phẩm, plant, số lượng lệnh, quantity đã nhận, trạng thái release/technical completion, các chỉ báo giao đủ hoặc giới hạn nhận | Xác định 101 phải ghi vào lệnh nào, còn đủ điều kiện nhận hàng hay không |
| **Material master thành phẩm** | Base unit of measure, accounting/valuation view, valuation class, price control S/V, giá hiện hành, batch management hoặc serial number nếu áp dụng | Quyết định đơn vị, cách định giá, phân loại tài khoản và yêu cầu định danh thành phẩm |
| **Địa điểm và loại tồn** | Plant, storage location, stock type (unrestricted-use, quality inspection, v.v.), batch và special stock nếu có | Quyết định số lượng tăng ở đâu và có thể xuất sử dụng/giao bán ngay hay chưa |
| **Cấu hình và master data chi phí** | Costing/production version, BOM/routing, standard cost estimate hoặc giá định giá hợp lệ; tài khoản xác định tự động | Liên kết giá nhập thành phẩm với giá đã duy trì và tài khoản FI thích hợp |
| **Chứng từ GR** | Posting date, document date, quantity, đơn vị, tham chiếu production order, người ghi nhận | Posting date ảnh hưởng kỳ hạch toán và đối chiếu sổ kho – sổ cái |

**Valuation area** thường được thiết lập ở cấp **plant** trong các hệ thống sản xuất, nhưng doanh nghiệp có thể có thiết kế khác. Với **split valuation**, **valuated sales order stock** hoặc **project stock**, việc định giá còn có thêm khóa chi tiết và đối tượng liên quan. Không lấy đơn giá của vật tư ở một plant hoặc valuation type khác để kết luận giá GR tại plant đang kiểm tra.

Nên làm rõ ba loại ngày:

- **Document date:** ngày của chứng từ nguồn hoặc sự kiện được ghi nhận.
- **Posting date:** ngày hạch toán; quyết định kỳ vật tư/kế toán được cập nhật theo điều kiện kỳ mở.
- **Ngày hoàn tất vật lý:** thời điểm thành phẩm thực tế rời công đoạn hoặc được kho xác nhận tiếp nhận.

Ba ngày có thể khác nhau. Hạch toán lùi ngày có thể ảnh hưởng báo cáo tồn kho theo kỳ và cần tuân thủ kiểm soát đóng/mở kỳ MM–FI; không tự sửa ngày để khớp báo cáo khi chưa kiểm tra nguồn.

## 4. Cách 101 tác động đến tồn kho và kế toán

Khi **101** từ production order được hạch toán thành công, trong một quy trình thành phẩm có định giá điển hình:

1. **MM / stock:** tăng số lượng thành phẩm tại plant, storage location và stock type tương ứng; cập nhật dòng lịch sử biến động vật tư.
2. **FI / valuation:** ghi tăng giá trị tồn kho nếu giao dịch có tác động định giá, đồng thời ghi đối ứng vào tài khoản tự động xác định theo cấu hình.
3. **CO / production order:** ghi nhận giá trị thành phẩm đã nhập như một **khoản ghi có (credit) của lệnh** để đối chiếu với các chi phí sản xuất đã tập hợp.
4. **PP / tình trạng giao:** cập nhật số lượng đã GR và các chỉ báo trạng thái giao từng phần/đủ theo lệnh và cấu hình; không có nghĩa mọi bước đóng lệnh đều tự động hoàn tất.

Định lượng đơn giản với trường hợp chưa có biến động khác:

~~~text
Tồn cuối kỳ (số lượng) = Tồn đầu kỳ
                      + GR thành phẩm hợp lệ
                      - Xuất kho thành phẩm
                      +/- các biến động kho khác

Giá trị tăng do GR = Số lượng GR x đơn giá định giá được hệ thống áp dụng
                    [chỉ khi giao dịch là GR có định giá theo đơn giá này]
~~~

### 4.1. Ví dụ bút toán GR từ production order

Giả sử công ty ghi nhận **100 chiếc thành phẩm FG-100** ở plant **1000**, giá trị GR được xác định là **500.000 VND/chiếc**, tổng **50.000.000 VND**. Trong cơ chế tài khoản điển hình cho thành phẩm được định giá:

| Bút toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tài khoản tồn kho thành phẩm, thường xác định qua khóa **BSX** | 50.000.000 | — |
| Tài khoản đối ứng của GR từ production order, thường qua **GBB/AUF** | — | 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

**BSX** và **GBB/AUF** là các khóa xác định tài khoản, không phải tên một tài khoản GL cụ thể và không phải bút toán phụ do người dùng nhập thủ công. Việc chọn tài khoản thực tế còn xét chart of accounts, valuation area/grouping code, valuation class và cấu hình account determination (thường kiểm tra tại **OBYC** trong hệ thống dùng giao dịch cổ điển). Với cấu trúc tài khoản hoặc phương án hạch toán khác, đối ứng có thể có khác biệt; cần xem **accounting document phát sinh thực tế**.

Ở chiều quản trị chi phí, giá trị GR **50.000.000 VND** là khoản ghi có của production order. Khoản này không tự khẳng định chi phí sản xuất thực tế cũng bằng 50 triệu VND.

### 4.2. Trạng thái tồn kho có thể khác trạng thái sẵn sàng bán

Thành phẩm nhập 101 có thể được ghi vào **unrestricted-use stock** hoặc **quality inspection stock** tùy quy trình và chỉ báo QM. Hàng trong quality inspection stock thường chưa khả dụng cho những nhu cầu xuất thông thường cho đến khi có quyết định sử dụng và chuyển trạng thái phù hợp. Một chuyển kho sau kiểm định, chẳng hạn movement **321** trong quy trình điển hình, là **chuyển loại tồn**, không phải sản xuất thêm một lô thành phẩm mới.

Vì vậy cần xem **cả quantity và stock type**: kế toán có thể ghi nhận tài sản tồn kho đã được định giá trong khi đội bán hàng chưa thể xuất hàng từ tồn khả dụng. Điều này còn tùy loại tồn, mô hình định giá và quy trình QM; không phải mọi stock type đều được định giá theo cùng cách.

## 5. Price control S: Nhập kho theo giá tiêu chuẩn

Với **price control S (standard price)**, thành phẩm trong valuation area được quản lý theo **giá tiêu chuẩn** đã duy trì hoặc được cập nhật qua quy trình định giá. Theo kịch bản thông thường, GR thành phẩm được định giá bằng số lượng nhân với giá tiêu chuẩn tại thời điểm hạch toán; chênh lệch giữa chi phí sản xuất phát sinh và giá trị GR được theo dõi trên production order, rồi xử lý trong nghiệp vụ tính sai lệch/settlement phù hợp.

### 5.1. Ví dụ xuyên suốt: tồn kho và lệnh sản xuất

Giả sử ở plant 1000, FG-100 là thành phẩm có định giá tiêu chuẩn:

| Giả định | Số liệu |
|---|---:|
| Giá tiêu chuẩn FG-100 | **500.000 VND/chiếc** |
| Tồn đầu kỳ được định giá | **20 chiếc = 10.000.000 VND** |
| Production order hoàn tất và GR 101 | **100 chiếc** |
| Giá trị GR 101 | **50.000.000 VND** |
| Tổng chi phí đã ghi nhận bên Nợ production order | **56.000.000 VND** |
| Xuất kho, điều chỉnh tồn khác trong khoảng xét | **Không có** |

Giá trị tồn kho thành phẩm ngay sau khi hạch toán 101, trước mọi điều chỉnh tiếp theo:

~~~text
Tồn sau GR            = 20 + 100 = 120 chiếc
Giá trị tăng do GR    = 100 x 500.000 = 50.000.000 VND
Giá trị tồn sau GR    = 10.000.000 + 50.000.000 = 60.000.000 VND
Giá tiêu chuẩn        = 500.000 VND/chiếc (không đổi chỉ do GR)
~~~

Để minh họa đối chiếu chi phí, giả sử **56.000.000 VND** ở phía Nợ lệnh gồm:

| Nguồn chi phí đã ghi nhận lên lệnh | Giá trị (VND) |
|---|---:|
| Nguyên vật liệu xuất dùng cho lệnh | 43.000.000 |
| Hoạt động sản xuất, chi phí nhân công/máy theo phương pháp ghi nhận đang dùng | 8.000.000 |
| Chi phí chung sản xuất đã phân bổ lên lệnh | 5.000.000 |
| **Tổng Nợ của lệnh** | **56.000.000** |

Sau GR, nếu chỉ xét các khoản trên:

~~~text
Nợ chi phí production order     = 56.000.000 VND
Có giá trị GR từ production order = 50.000.000 VND
Số dư Nợ đang chênh lệch         =  6.000.000 VND
~~~

Nếu toàn bộ sản lượng của lệnh đã hoàn tất, không còn WIP, không có các nghiệp vụ bổ sung và quy trình xác định sai lệch đã chạy đúng, **6.000.000 VND** là chênh lệch chi phí cần được xử lý theo cấu hình. Đây là số dư để phân tích tại thời điểm ví dụ, **không tự động là bút toán FI hoàn chỉnh tại thời điểm GR 101**.

Ở giá tiêu chuẩn S, chỉ nhập 101 **không làm tăng giá tiêu chuẩn lên 560.000 VND/chiếc**. Nếu doanh nghiệp dùng Material Ledger/Actual Costing hoặc quy trình revaluation/settlement thích hợp, chi phí chênh lệch có thể được phân bổ và định giá lại tồn kho/giá vốn theo quy tắc kỳ. Nếu không, phần chênh có thể được hạch toán vào tài khoản chênh lệch giá/chi phí theo cấu hình. Phải xem thiết lập và chứng từ đóng kỳ thực tế.

### 5.2. Ba giá trị dễ bị nhầm

| Giá trị | Trong ví dụ | Ý nghĩa |
|---|---:|---|
| Giá trị tồn kho tăng tại GR 101 | **50.000.000 VND** | Giá nhập kho theo standard price |
| Chi phí đã ghi nhận trên production order | **56.000.000 VND** | Tổng giá trị phát sinh, phân bổ vào lệnh theo dữ liệu giả định |
| Chênh giữa chi phí lệnh và giá trị GR | **6.000.000 VND** | Số dư cần kiểm tra và xử lý theo WIP/variance/settlement; không phải 6 triệu thành phẩm nhập thêm |

## 6. Price control V: Moving average price và giá trị GR

Với **price control V (moving average price, MAP)**, giá ghi sổ của vật tư được xác định từ giá trị tồn kho và số lượng tồn kho theo quy tắc định giá đang áp dụng. Một **GR có giá trị giao dịch khác giá bình quân trước đó** có thể làm thay đổi MAP. Tuy nhiên, **không được mặc định** GR từ production order sẽ luôn được định giá giống một GR từ purchase order: giá trị áp dụng cho 101 từ lệnh sản xuất phụ thuộc quy trình sản xuất, dữ liệu giá, cấu hình và các biến động/settlement liên quan. Trong thực tế SAP thường ưu tiên standard price cho thành phẩm tự sản xuất ở nhiều mô hình để quản lý sai lệch ổn định hơn.

### Ví dụ độc lập cho vật tư được định giá V

Xét **một trường hợp riêng**, không cộng dồn với ví dụ giá tiêu chuẩn ở mục 5. Giả sử một thành phẩm FG-200 có:

- Tồn trước GR: **20 chiếc**, tổng giá trị **12.000.000 VND**, MAP trước GR **600.000 VND/chiếc**.
- GR thêm **100 chiếc** từ lệnh sản xuất; **giả định hệ thống thực tế đã ghi nhận giá trị GR là 50.000.000 VND**, tương đương 500.000 VND/chiếc.
- Không có hàng trả lại, xuất kho, điều chỉnh giá, tồn âm hay bút toán khác ảnh hưởng đến giá trị trong khoảng xét.

~~~text
Số lượng tồn sau GR      = 20 + 100 = 120 chiếc
Giá trị tồn sau GR       = 12.000.000 + 50.000.000
                        = 62.000.000 VND
MAP sau GR (minh họa)    = 62.000.000 / 120
                        ≈ 516.666,67 VND/chiếc
~~~

Đây là **công thức bình quân theo các giả định của ví dụ**; hệ thống thực tế có thể có chênh lệch do làm tròn, quantity/value logic, tồn âm, thời điểm phát sinh nghiệp vụ, Material Ledger hoặc các hạn chế cập nhật giá. Khi phát hiện MAP biến động bất thường, đối chiếu **giá trị chứng từ GR thực tế** trước rồi mới truy nguyên vì sao hệ thống dùng giá trị đó.

| Tiêu chí | Standard price **S** | Moving average price **V** |
|---|---|---|
| Giá cơ sở trên material | Giá tiêu chuẩn đang hiệu lực | Giá bình quân động theo quy tắc định giá |
| GR có giá khác giá hiện hữu | Thường ghi nhận tồn kho tại standard price; chênh chi phí nằm ở luồng chênh lệch/settlement phù hợp | Giá trị GR được hạch toán có thể làm MAP thay đổi |
| Phân tích chênh lệch sản xuất | Thường tập trung vào order variance và chênh lệch được xử lý cuối kỳ | Cần theo dõi cả giá trị GR, biến động MAP và xử lý settlement |
| Cần kiểm tra khi có sai lệch | Standard price, kỳ hiệu lực, valuation class, chi phí lệnh, settlement | MAP đầu kỳ, quantity/value trước/sau, valuation amount của GR, stock âm và kỳ ML |

**Lưu ý:** Không đổi price control S ↔ V chỉ để sửa chênh lệch của một lệnh. Thay đổi chính sách định giá có thể ảnh hưởng hàng tồn hiện hữu, báo cáo kế toán và các lệnh đang mở; cần quy trình phê duyệt, đánh giá dữ liệu và kiểm soát kỳ.

## 7. GR từng phần, hoàn tất lệnh và đảo chứng từ

### 7.1. GR từng phần

Ví dụ production order có số lượng **100 chiếc**, kho nhận trước **60 chiếc** rồi nhận thêm **40 chiếc**. Nếu mỗi lần dùng giá tiêu chuẩn 500.000 VND/chiếc và không có điều chỉnh:

| Lần hạch toán | Số lượng GR | Giá trị tăng tồn | Số lượng GR lũy kế |
|---|---:|---:|---:|
| GR thứ nhất, movement 101 | 60 chiếc | 30.000.000 VND | 60 chiếc |
| GR thứ hai, movement 101 | 40 chiếc | 20.000.000 VND | 100 chiếc |
| **Tổng** | **100 chiếc** | **50.000.000 VND** | **100 chiếc** |

Lệnh có thể hiển thị trạng thái **partially delivered (PDLV)** rồi **delivered (DLV)** khi đạt điều kiện giao hàng theo cấu hình. Chỉ báo **final delivery** có thể tác động xử lý phần còn lại; không được đánh đồng trạng thái DLV với **TECO** (technically completed) hoặc **CLSD** (closed). Các trạng thái này phục vụ những kiểm soát khác nhau.

### 7.2. Đảo GR với movement 102

Nếu đã nhập **100 chiếc** nhưng thực tế chỉ có **95 chiếc** đủ điều kiện ghi nhận, cần truy tìm chứng từ 101 gốc và xác định quy trình điều chỉnh phù hợp. Với trường hợp được phép đảo 5 chiếc bằng movement **102** (hoặc đảo và ghi lại theo thủ tục nội bộ), ở giá tiêu chuẩn **500.000 VND/chiếc**, ảnh hưởng minh họa:

~~~text
Số lượng tồn giảm do 102 = 5 chiếc
Giá trị giảm tồn          = 5 x 500.000 = 2.500.000 VND
Giá trị GR thuần còn lại  = 50.000.000 - 2.500.000
                         = 47.500.000 VND
Số lượng GR thuần         = 100 - 5 = 95 chiếc
~~~

Với trường hợp đã có xuất kho, chuyển kho, tiêu thụ hoặc thay đổi giá sau GR, bút toán đảo cần được kiểm tra theo trạng thái thực tế và giá trị hệ thống xác định; **không bảo đảm** mọi trường hợp đảo đều tính đơn giản bằng giá ban đầu. Người dùng phải kiểm tra chứng từ tham chiếu, posting date, kỳ kế toán đang mở, stock khả dụng và nghiệp vụ phát sinh tiếp theo. **102** là đảo 101, khác với **262** (đảo xuất vật tư 261) hoặc **601** (xuất giao hàng từ SD trong quy trình thường gặp).

## 8. Những gì xảy ra với FI/CO khi kết thúc kỳ

Tại thời điểm phát sinh GR, hệ thống ghi nhận tồn kho và giá trị nhận theo quy tắc định giá; nhưng chi phí thực hiện của sản xuất có thể chưa hoàn tất, chẳng hạn hoạt động chưa được phân bổ đủ, giá thành cuối kỳ chưa tính xong hoặc có nguyên vật liệu xuất bổ sung.

Để kết luận chênh lệch thực sự, thông thường cần:

1. **Đối soát số lượng:** production order đã nhận đủ chưa; có GR/102/261/262 còn chờ hoặc sai ngày không?
2. **Hoàn tất ghi nhận chi phí:** xuất vật tư, xác nhận công đoạn, phân bổ chi phí chung và các khoản chi phí liên quan đã đầy đủ, đúng kỳ chưa?
3. **Đánh giá WIP (work in process):** với lệnh còn dở dang, phần dư chi phí có thể là WIP theo phương pháp của doanh nghiệp; không được mặc định toàn bộ là variance.
4. **Tính variance và settlement:** với lệnh đáp ứng điều kiện, phân tích chênh lệch và thực hiện nghiệp vụ kết chuyển/đối ứng theo settlement rule, receiver và cấu hình CO/FI.
5. **Nếu có Material Ledger/Actual Costing:** xác minh tiến trình và chứng từ định giá thực tế cuối kỳ; tùy thiết lập có thể phân bổ chênh lệch đến tồn kho còn lại và hàng đã tiêu thụ, đồng thời ghi nhận đánh giá lại.

Giao dịch cổ điển có thể gặp gồm **CO03** (xem lệnh), **KO88** (settlement từng lệnh), **CO88** (settlement tập thể của production orders), **CKM3N** (phân tích giá vật tư khi chức năng ML phù hợp); hệ thống SAP S/4HANA có thể dùng ứng dụng Fiori hay quy trình closing khác. Các giao dịch này có điều kiện và quyền riêng; tên transaction chỉ là điểm tra cứu, **không thay thế quy trình khóa sổ đã phê duyệt**.

Quay lại ví dụ giá S ở mục 5: nếu lệnh hoàn tất, **56 triệu VND chi phí đã tập hợp** và **50 triệu VND giá trị GR**, chênh lệch **6 triệu VND** có thể trở thành production variance sau khi xác minh điều kiện. Chỉ khi các bước phân tích/settlement và, nếu được triển khai, actual costing đã hoàn thành mới kết luận 6 triệu được hạch toán vào tài khoản nào và có điều chỉnh tồn kho/COGS hay không.

**Không nhầm GR thành phẩm với doanh thu:** nhập kho từ sản xuất chưa phải giao hàng cho khách và chưa tạo doanh thu bán hàng. Nghiệp vụ giao hàng/PGI, lập hóa đơn và ghi nhận doanh thu/giá vốn của SD–FI là chuỗi chứng từ khác, có mối liên hệ qua tồn kho nhưng phát sinh ở thời điểm và tài khoản phù hợp với quy trình bán hàng.

## 9. Quy trình kiểm chứng thực tế trên SAP

### Bước 1. Truy production order và dữ liệu định giá

Mở production order bằng **CO03**, kiểm tra material, plant, số lượng yêu cầu, số lượng đã GR, trạng thái và các chứng từ goods movements. Dùng **MM03** để xem accounting/valuation view của thành phẩm tại đúng valuation area: price control, giá hiện hành, valuation class và đơn vị tính. Nếu áp dụng standard costing, đối chiếu cost estimate đã phát hành và kỳ hiệu lực bằng công cụ costing được phân quyền (ví dụ **CK13N** để xem cost estimate khi phù hợp).

### Bước 2. Xác minh nguồn phát sinh GR

Xác định GR phát sinh từ **MIGO** hoặc ứng dụng Fiori, hay từ **confirmation/automatic GR**. Truy **material document** theo số phiếu, posting date, order, material, movement type, quantity, unit, plant, storage location, stock type, batch/serial khi có. Có thể dùng **MB51** để lọc lịch sử biến động nếu hệ thống hỗ trợ. Kiểm tra có **101 trùng**, **102 đảo**, GR từng phần hoặc GR đi vào special stock hay không.

### Bước 3. Xem tồn kho vật lý và tồn kho theo sổ

Dùng **MMBE** hoặc ứng dụng stock overview tương ứng để xem tồn theo plant, storage location và loại tồn. Nếu đối chiếu chốt ngày/kỳ, dùng báo cáo tồn kho lịch sử phù hợp (ví dụ **MB5B** khi hệ thống sử dụng), kết hợp material documents và posting date. Không so tồn “hiện tại” với số dư GL của kỳ cũ rồi kết luận sai lệch do 101.

### Bước 4. Truy FI document và tài khoản

Từ material document mở accounting document liên kết, nếu giao dịch có phát sinh bút toán FI. Ghi lại số chứng từ, posting date, company code, **Nợ/Có**, GL account, số tiền và tiền tệ. Đối chiếu với **BSX**, **GBB/AUF** và cấu hình xác định tài khoản; nếu hệ thống xuất hiện tài khoản chênh giá (**PRD**) hoặc tài khoản khác, cần giải thích theo thực tế cấu hình và biến động, không giả định luôn có PRD trong mọi GR 101.

### Bước 5. Đối chiếu production order và closing

Xem chi phí bên Nợ của production order từ xuất vật tư, hoạt động và phân bổ; xem giá trị GR được ghi Có; phân tích số dư còn lại. Kiểm tra trạng thái lệnh, WIP, variance calculation, settlement rule và các chứng từ settlement đã chạy theo kỳ. Với doanh nghiệp dùng Material Ledger/Actual Costing, đối chiếu thêm phân tích giá và chứng từ cuối kỳ; phải phân biệt **giá trị tại thời điểm GR** với **giá trị sau khi đóng kỳ**.

### Bước 6. Kết luận dựa trên chứng từ nhất quán

Một kết luận nên ghi ít nhất: **material, plant/valuation area, production order, material document 101/102, posting date, số lượng, giá trị, accounting document, price control và trạng thái closing**. Nếu phát hiện lệch, nêu rõ **nguyên nhân nghiệp vụ**, **bằng chứng** và **cách xác minh sau sửa**; không chỉnh bảng giá hay đảo chứng từ khi chưa xác định chính xác nguồn sai.

~~~mermaid
flowchart LR
    A["Production order / CO03"] --> B["Material document / 101, 102"]
    B --> C["Stock overview / MMBE"]
    B --> D["FI document Nợ/Có"]
    A --> E["Chi phí order và GR credit"]
    D --> F["Đối chiếu giá trị tồn kho và GL"]
    E --> G["WIP, variance, settlement"]
    G --> F
~~~

## 10. Các sai lệch thường gặp và cách phân tích

| Dấu hiệu | Nguyên nhân khả dĩ | Bằng chứng cần kiểm tra |
|---|---|---|
| Kho đếm đủ hàng nhưng SAP chưa tăng tồn | Chưa post GR, post sai ngày/plant/storage location, hoặc nhập vào stock type khác | Material documents 101, posting date, MMBE theo plant và stock type |
| Số lượng tồn bị tăng gấp đôi | GR tự động khi confirmation và GR thủ công lặp lại, hoặc nhập lại cùng lô | Danh sách 101 theo order, thời gian và người/hệ thống tạo; quantity GR lũy kế |
| Đã GR nhưng hàng chưa sẵn sàng bán | Thành phẩm đang nằm trong quality inspection hoặc loại tồn hạn chế | QM inspection lot/usage decision nếu có, stock type và chuyển tồn phù hợp |
| Giá trị GR khác lượng × giá người dùng nhìn thấy | Dùng sai valuation area, khác kỳ giá, valuation type, price control, điều chỉnh giá hoặc rounding | Accounting view đúng plant, material document value và accounting document |
| GR 101 có số lượng nhưng không thấy bút toán FI như kỳ vọng | Tồn không được định giá, special stock/đối tượng định giá đặc biệt, hoặc đọc sai liên kết chứng từ | Valuation setup, material document, accounting document tồn tại hay không |
| Giá trị tồn kho tăng đúng nhưng giá thành thực tế cao hơn | Thành phẩm nhập theo standard price, chi phí lệnh vượt giá trị GR | Tổng Nợ lệnh, GR credit, WIP/variance và settlement |
| Chênh lệch nằm mãi trên production order | Thiếu dữ liệu chi phí, lệnh dở dang, settlement rule hoặc kỳ closing chưa chạy | Status order, cost line items, WIP/variance calculation, settlement logs |
| Bút toán vào GL không đúng dự kiến | Valuation class, account determination, chart of accounts hoặc cấu hình posting khác | Valuation class, OBYC, transaction key, accounting document |
| Báo cáo MM và FI lệch vào thời điểm khóa sổ | So khác ngày/kỳ, backposting, closing chưa hoàn tất, định giá actual costing | Posting period, thời điểm report, material/ FI documents và tiến trình ML |
| Đảo 102 thất bại | Chứng từ đã có biến động theo sau, tồn không đủ, kỳ đóng, trạng thái/khóa lệnh | Chứng từ gốc 101, stock hiện tại, thông báo hệ thống và luồng chứng từ |

Một cách kiểm chứng hiệu quả là dựng **bảng đối chiếu ba chiều**:

| Góc nhìn | Trường khóa | Kết quả kỳ vọng với ví dụ FG-100 mục 5 |
|---|---|---|
| **MM – material document** | Material FG-100, plant 1000, movement 101, production order | GR 100 chiếc |
| **FI – accounting document** | Material document tham chiếu, company code, GL, tiền tệ | Tồn kho Nợ 50.000.000 VND và đối ứng Có 50.000.000 VND theo cấu hình minh họa |
| **CO – production order** | Production order, cost elements/line items, GR credit | Tổng chi phí Nợ 56.000.000 VND, credit GR 50.000.000 VND, số dư Nợ 6.000.000 VND trước xử lý closing |

Ba góc nhìn được lấy ở **cùng plant, đối tượng, kỳ và phạm vi chứng từ**. Báo cáo tồn kho hiện tại, chi phí lệnh tính đến cuối tháng và số liệu FI trong một ngày riêng lẻ có thể khác nhau chỉ vì mốc thời gian chưa đồng nhất.

## 11. Bài thực hành tự kiểm tra

**Tình huống độc lập:** Nhà máy **1000** sản xuất **FG-300** và dùng **price control S**. Giá tiêu chuẩn hiện hành là **350.000 VND/chiếc**. Đầu ngày có **40 chiếc** thành phẩm trong tồn kho được định giá, tổng giá trị **14.000.000 VND**. Production order đã ghi nhận chi phí bên Nợ: nguyên vật liệu **18.000.000 VND**, hoạt động sản xuất **4.000.000 VND**, chi phí chung **2.000.000 VND**. Kho nhận đủ **60 chiếc** bằng một GR **101** từ production order, không có xuất thành phẩm hay biến động khác trong thời gian xét. Giả định GR được hạch toán theo giá tiêu chuẩn, công ty đang ở kỳ mở, không có special stock hay split valuation.

**Yêu cầu:**

1. Tính số lượng và giá trị tồn kho FG-300 sau GR.
2. Viết bút toán Nợ/Có minh họa cho GR 101 và tính khoản ghi Có của production order.
3. Tính số dư chi phí lệnh sau GR. Giải thích vì sao không được gọi ngay số dư đó là bút toán điều chỉnh tồn kho đã hoàn thành.
4. Nếu kế toán phát hiện số lượng GR thực tế chỉ có 55 chiếc, hãy tính **ảnh hưởng minh họa** khi được phép đảo 5 chiếc ở giá tiêu chuẩn; nêu hai bước kiểm chứng trước khi làm.
5. Chỉ ra ba chứng từ/góc nhìn cần đối chiếu để xác minh nghiệp vụ trên SAP.

<details>
<summary><strong>Đáp án và cách tự đối chiếu</strong></summary>

1. Giá trị GR = 60 × 350.000 = **21.000.000 VND**. Tồn sau GR = 40 + 60 = **100 chiếc**. Giá trị tồn sau GR = 14.000.000 + 21.000.000 = **35.000.000 VND**. Giá tiêu chuẩn **350.000 VND/chiếc** không tự đổi vì 101.
2. Trong cách hạch toán minh họa: **Nợ tài khoản tồn kho thành phẩm 21.000.000 VND; Có tài khoản đối ứng GR từ production order 21.000.000 VND**. Trên production order, GR tạo **credit 21.000.000 VND**.
3. Tổng Nợ chi phí lệnh = 18.000.000 + 4.000.000 + 2.000.000 = **24.000.000 VND**. Số dư Nợ sau GR = 24.000.000 − 21.000.000 = **3.000.000 VND**. Cần xét lệnh hoàn tất hay chưa, WIP, chi phí bổ sung và settlement trước khi kết luận phân bổ số dư vào tài khoản nào.
4. Nếu được phép đảo 5 chiếc theo giá tiêu chuẩn không đổi, số lượng giảm **5 chiếc**, giá trị giảm **1.750.000 VND**; tồn sau đảo theo giả định là **95 chiếc = 33.250.000 VND**. Phải xác minh chứng từ 101 gốc và các nghiệp vụ theo sau, đồng thời kiểm tra kỳ mở/trạng thái lệnh và tồn khả dụng phù hợp.
5. Đối chiếu **material document 101/102** cho số lượng và ngày, **accounting document FI** cho giá trị và GL, **production order CO** cho tổng chi phí và GR credit; bổ sung MMBE để xem đúng stock type và plant.

</details>

## 12. Checklist bàn giao và kiểm soát GR thành phẩm

- [ ] Production order, material, plant, storage location, batch/serial và đơn vị tính chính xác.
- [ ] Số lượng hạch toán khớp hàng kho nhận và lũy kế GR; đã kiểm tra automatic GR để tránh ghi trùng.
- [ ] Movement type và posting date phù hợp; trạng thái lệnh và kỳ MM/FI cho phép ghi nhận.
- [ ] Stock type phù hợp quy trình QA và điều kiện có thể xuất tiếp.
- [ ] Price control, giá hiệu lực, valuation class và valuation area đúng.
- [ ] Material document được tạo; accounting document được kiểm tra nếu giao dịch định giá phát sinh FI.
- [ ] Giá trị GR tăng tồn và credit production order được đối chiếu; các chi phí GI/confirmation có chứng từ liên quan.
- [ ] Chênh lệch được phân tích theo WIP, variance, settlement và Material Ledger/Actual Costing nếu có.
- [ ] Trường hợp 102 có tham chiếu chứng từ gốc, được kiểm tra tồn và các nghiệp vụ theo sau.
- [ ] Kết luận sai lệch lưu đầy đủ chứng từ, thời điểm, số lượng, giá trị, tài khoản và nguyên nhân.

**Điểm cốt lõi:** GR thành phẩm không chỉ là nút “nhập kho”. Một nghiệp vụ 101 được kiểm soát đúng phải nối được **số lượng thực nhận trong PP/MM**, **giá trị tồn kho được định giá trong FI**, và **chi phí đã tập hợp cùng khoản ghi Có trên production order trong CO**. Giá nhập kho của thành phẩm và tổng chi phí thực tế của lệnh có thể khác nhau; sự khác biệt phải được giải thích bằng price control, trạng thái lệnh và quy trình closing, thay vì tự điều chỉnh cho hai con số khớp nhau.
