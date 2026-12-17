# Truy document flow, lịch sử mua hàng và trạng thái chứng từ để xác định bước lỗi

> **Chương:** Chẩn đoán sai lệch  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ nguồn và bút toán giữa các phân hệ để xác định sai lệch.

## 1. Mục tiêu và nguyên tắc chẩn đoán

Sau bài học, người học có thể:

1. Phân biệt **document flow** của bán hàng/giao vận với **purchase order history** của mua hàng, đồng thời hiểu cách lần về **material document**, **invoice document** và **accounting document**.
2. Tách **chứng từ chưa được tạo**, **đã tạo nhưng chưa ghi sổ**, **đã ghi sổ nhưng bị chặn bước tiếp**, **đã đảo/hủy** và **giao dịch xử lý một phần**.
3. Tìm **mắt xích đầu tiên không đúng kỳ vọng** trong chuỗi chứng từ, không đoán nguyên nhân chỉ từ một báo cáo số dư.
4. Đối chiếu số lượng, giá trị, kỳ, đơn vị tính, trạng thái và quan hệ tham chiếu ở cấp item giữa MM, SD, logistics, FI/CO và các luồng tích hợp.
5. Viết biên bản phân tích có bằng chứng, đề xuất sửa đúng bước và kiểm tra lại trước khi đóng lỗi.

**Câu hỏi trọng tâm:** “Giao dịch đã đi qua bước nào một cách hợp lệ, đang dừng ở đâu và vì sao?” Đây là câu hỏi khác với “Có chênh lệch hay không?”. Một PO mua 100 chiếc nhưng mới nhận 90 chiếc có thể hoàn toàn bình thường khi còn 10 chiếc chưa đến. Ngược lại, một chứng từ xuất kho 100 chiếc và nhận 100 chiếc vẫn có thể sai nếu hạch toán nhầm plant, batch, công ty hoặc tài khoản.

Trong bài, các mã dữ liệu và số tiền là **giả định học tập**, không đại diện cho một tenant SAP cụ thể. Transaction code được nêu để định vị chức năng thường gặp trong SAP GUI; SAP S/4HANA, Fiori, cloud edition và hệ thống tùy chỉnh có thể sử dụng ứng dụng, quyền, trạng thái hoặc quy trình khác.

## 2. Bốn lớp bằng chứng không được đánh đồng

| Lớp bằng chứng | Nó cho biết điều gì? | Nó **không** tự chứng minh điều gì? |
|---|---|---|
| **Document flow** | Quan hệ giữa sales order, outbound delivery, goods issue, billing, cancellation và các chứng từ tiếp theo trong luồng có hỗ trợ | Không bảo đảm tất cả chứng từ đã post thành FI hoặc đã xử lý đủ lượng; cần xem trạng thái từng dòng |
| **Purchase order history** | Các nghiệp vụ tham chiếu PO item như goods receipt, invoice receipt, reversal và các cập nhật liên quan theo thiết kế mua hàng | Không khẳng định chỉ cần thấy invoice là AP đã post; cũng không là danh sách đầy đủ mọi chứng từ của toàn doanh nghiệp |
| **Document status / process log** | Một bước đang mở, đã hoàn tất, bị chặn, thất bại, chờ duyệt hoặc đã hủy tại thời điểm kiểm tra | Không thay thế đối chiếu quantity, value, company code, posting date và reference |
| **Material / FI / CO documents** | Dấu vết thực tế của biến động tồn và hạch toán khi nghiệp vụ có phát sinh; dữ liệu tài khoản và đối tượng chi phí | Không tự giải thích liệu chứng từ đã đáp ứng đúng yêu cầu kinh doanh, số lượng còn mở hay bước downstream đã xong |

Để xác định “bước lỗi”, cần kết hợp **cả quan hệ tham chiếu và trạng thái thực**. Lỗi thường nằm ở **cạnh nối giữa hai bước**: ví dụ PO → GR chưa có, GR → invoice chưa đối chiếu, delivery → PGI chưa post, billing → FI bị từ chối. Tài liệu downstream không xuất hiện có thể là kết quả hợp lệ theo lịch nghiệp vụ; vì vậy phải đặt nó cạnh **expected flow của kịch bản đã được phê duyệt**.

### 2.1. Phân loại trạng thái trước khi kết luận

| Trạng thái quan sát | Diễn giải có thể đúng | Câu kiểm chứng tiếp theo |
|---|---|---|
| Không có chứng từ downstream | Chưa thực hiện, không bắt buộc, chưa đến hạn, lỗi khởi tạo hoặc interface thất bại | Quy trình này có yêu cầu tạo bước ấy ở thời điểm đang xét không? |
| Chứng từ tồn tại nhưng còn open | Có số lượng hoặc thao tác chưa hoàn tất; có thể đang thực hiện từng phần | Open amount/quantity tại **item** bằng bao nhiêu và có final indicator không? |
| Tạo nhưng chưa post | Held, parked, dự thảo, chưa PGI/GR, billing chưa chuyển FI | Có số tài liệu kế toán/material posting thực sự chưa? |
| Đã post nhưng payment blocked | Accounting có thể đã ghi nhận nhưng thanh toán bị giữ | FI/AP đã có chưa; ai có quyền xử lý lý do block? |
| Đã post nhưng reversed/cancelled | Có chứng từ gốc và chứng từ đảo/hủy | Tính **net** sau đảo theo ngày/kỳ nào? |
| Technical success nhưng business chưa hoàn tất | Message/IDoc/API được nhận nhưng validation hoặc posting phía đích còn lỗi | Có document đích và FI post, reference, error log cuối cùng chưa? |

**Phân biệt quan trọng:** “Document created”, “document posted”, “accounting transferred”, “document cleared/paid” và “process completed” là **những mốc khác nhau**, có thể diễn ra ở các ngày và kỳ kế toán khác nhau.

## 3. Trước khi lần chuỗi: khóa phạm vi và dữ liệu

Tối thiểu thu thập:

| Chiều | Cần ghi | Vì sao quan trọng |
|---|---|---|
| **Luồng nghiệp vụ** | P2P, O2C, stock transport, sản xuất, return, intercompany hoặc dịch vụ | Mỗi luồng có các bước và chứng từ bắt buộc khác nhau |
| **Chứng từ gốc** | PO/STO/SO/production order + item và số tham chiếu nếu có | Tránh so hai chứng từ trùng vật tư nhưng khác giao dịch |
| **Tổ chức** | Company code, plant, storage location, purchasing/sales organization, customer/vendor | Sai tổ chức làm lượng/giá trị không nằm ở báo cáo đang xem |
| **Material và định danh** | Mã vật tư, batch, serial, UoM cơ sở và UoM giao dịch | Quy đổi đơn vị, split batch hoặc item có thể tạo lệch giả |
| **Số lượng và tiền** | Ordered, delivered, GI, GR, invoiced, returned/reversed; giá, thuế, currency, tỷ giá | Không trộn “chưa nhận” với “đã nhận chưa hóa đơn” |
| **Thời gian** | Document date, posting date, ngày tạo, fiscal period, thời điểm trích báo cáo | Một giao dịch có thể cắt qua hai kỳ |
| **Trạng thái và quyền** | Item status, header status, block reason, approval/workflow | Header “complete” không bảo đảm mọi item đều giống nhau |
| **Tài liệu kế toán** | Accounting document, company code, fiscal year, ledger/CO object khi áp dụng | Phải truy được ảnh hưởng FI/CO đúng pháp nhân |
| **Điểm kiểm tra** | Expected milestone, SLA/ngày yêu cầu, người phụ trách | Chỉ đánh dấu lỗi nếu lệch yêu cầu theo kịch bản |

**Quy tắc truy vết:** phải liên kết bằng **document number + item + reference** và các khóa liên quan. Không dùng tiêu chí “cùng vật tư, cùng ngày, cùng số tiền” để tự ghép chứng từ. Ở FI, số accounting document có thể lặp ở các company code/năm tài chính khác nhau; cần giữ đầy đủ khóa.

### 3.1. Chốt ảnh chụp tại một thời điểm

Một PO có thể được bổ sung GR trong lúc người kiểm đang truy, khiến PO history thay đổi giữa hai lần mở. Do đó cần ghi **thời điểm kiểm**, system/client, company code, ngày cut-off, dữ liệu đã post đến thời điểm đó và, nếu có, ID lần chạy tích hợp. Không dùng báo cáo xuất lúc 09:00 so với document flow lúc 17:00 rồi gọi chênh lệch là lỗi hệ thống khi các chứng từ mới đã phát sinh trong khoảng giữa.

### 3.2. Hai phép đối chiếu độc lập

- **Quantity reconciliation:** ordered, delivered, PGI, GR, reversal, return, open quantity theo đúng UoM. Mỗi số liệu phải gắn với mốc nghiệp vụ.
- **Value reconciliation:** giá trị material/stock, GR/IR, AP, AR, revenue, COGS, tax, FX và CO theo company code và posting period. Giá trị có thể khác dù lượng khớp vì valuation, pricing, tax hoặc currency.

Không sửa tài khoản để “làm khớp” số lượng; cũng không tạo GR bổ sung để “làm khớp” AP nếu hàng chưa thật sự đến.

## 4. Truy lịch sử mua hàng: PO → GR → Invoice → FI

### 4.1. Purchase order history phải đọc theo item

Trong SAP GUI truyền thống, **ME23N** có thể dùng để xem Purchase Order và tab **Purchase Order History** của item. Lịch sử thường thể hiện các cập nhật nghiệp vụ liên quan PO như goods receipt và invoice receipt; loại dòng, tham chiếu, lượng, giá trị, ngày và dấu +/- phụ thuộc nghiệp vụ.

Quy trình:

1. Xác định **PO number và item**, material, plant, quantity, UoM, net price, loại PO, account assignment và lịch giao.
2. Kiểm **GR indicator**, chế độ **GR-based invoice verification** nếu áp dụng, các chỉ báo final delivery/final invoice hoặc điều kiện đóng theo thiết kế.
3. Đọc từng dòng PO history và **phân loại rõ GR, reversal, return, invoice receipt, credit memo** cùng reference; không cộng mọi dòng như cùng chiều.
4. Từ GR nhảy sang **material document** để kiểm movement type, quantity thực post, stock type, posting date, plant, batch, accounting document nếu nghiệp vụ có định giá.
5. Từ invoice receipt sang **logistics invoice** để xem trạng thái posted/parked/blocked, quantity/value, tax, currency và accounting document nếu có.
6. So PO history với số dư GR/IR/AP, báo cáo tồn và lịch sử trả hàng; không lấy chênh lệch PO–GR làm chênh lệch FI nếu invoice đã cân theo GR.

### 4.2. Một số movement cần đọc theo dấu

Trong luồng mua hàng phổ biến, movement **101** có thể biểu thị GR, **102** đảo/cancel GR, **122** trả hàng cho nhà cung cấp theo quy trình phù hợp. Có những luồng nhận vào GR blocked stock, chuyển trạng thái, subcontracting, consignment hoặc dịch vụ có bộ movement/reference khác. **Không áp một công thức 101 − 102 − 122 cho mọi trường hợp**; phải xác định movement semantics, reference và loại tồn trên hệ thống.

Với một PO item trong tình huống đơn giản, không có chuyển đổi UoM và chỉ có 101/102 hợp lệ:

\[
Q_{\text{GR thuần}}=\sum Q_{101}-\sum Q_{102}
\]

Số lượng PO còn mở cho giao hàng cần xét **quantity lịch sử, final delivery indicator, tolerance và quy tắc đóng item**. Không suy ngược rằng “PO 100, GR 90, luôn phải post thêm 10” khi item có thể được đóng hợp lệ hoặc hàng chưa đến.

### 4.3. Chặn thanh toán không đồng nghĩa chưa ghi sổ

Nếu logistics invoice đã **posted** nhưng có **payment block**, accounting document/AP có thể đã tồn tại. Khi đó câu hỏi là **vì sao chưa được thanh toán/giải phóng**, không phải “tại sao invoice chưa ghi FI”. Ngược lại, invoice **parked** có thể có số chứng từ nhưng chưa có bút toán AP được post.

Trong GUI thường gặp **MIR4** để hiển thị logistics invoice và **MRBR** để xử lý invoice bị khóa theo quyền. Không giải phóng block nếu lý do chênh lệch lượng/giá/chất lượng chưa được giải quyết.

## 5. Truy document flow bán hàng: SO → Delivery → PGI → Billing → FI

### 5.1. Kiểm ở cấp sales order item

Từ sales order trong **VA03** hoặc ứng dụng tương đương, xem **document flow**, schedule line, confirmed quantity, trạng thái giao hàng và billing. Đặc biệt phân biệt:

- **Ordered quantity:** số khách đặt, không đồng nghĩa đã giao.
- **Confirmed quantity:** phần ATP/availability đã xác nhận trong lịch giao, không tự đồng nghĩa PGI.
- **Delivery quantity:** lượng đã ghi trên delivery; cần xem trạng thái picking/PGI.
- **PGI quantity:** lượng đã post goods issue; nếu không có PGI, thường chưa đủ cơ sở gọi đã xuất kho.
- **Billed quantity:** lượng đã lập billing; phải xem billing status và có chuyển FI chưa.
- **Returns/credit/cancellation:** cần xử lý theo dấu và reference để có lượng/giá trị thuần.

Trên SAP GUI, **VL03N** thường dùng để xem outbound delivery và trạng thái PGI; **VF03** thường dùng xem billing/accounting status. Với billing chưa chuyển FI, một số hệ thống dùng chức năng xử lý danh sách billing chưa chuyển accounting (chẳng hạn **VFX3** trong giao diện có hỗ trợ) hoặc ứng dụng Fiori tương ứng.

### 5.2. Khi billing đã tạo nhưng FI chưa có

Phân biệt hai trường hợp:

1. **Chưa tạo billing:** delivery/SO có thể ở trạng thái billing due hoặc bị billing block; không thể tìm accounting document của hóa đơn chưa tồn tại.
2. **Billing đã tạo nhưng accounting transfer thất bại/chưa thực hiện:** có billing document, nhưng chưa có FI posting tương ứng. Cần xem error log, trạng thái billing, account determination, tax/partner, posting period và cấu hình chuyển FI. Không tạo invoice thứ hai để thay hóa đơn đầu nếu chưa xử lý hủy/chuyển đúng.

Một delivery đã PGI có thể ghi giảm tồn và COGS trong khi hóa đơn/AR/doanh thu chưa được ghi. Đó là **chênh lệch giữa các mốc**, cần xác định thuộc timing hợp lệ hay lỗi không hoàn tất. Không dùng việc có PGI để chứng minh billing đã post.

### 5.3. Tài liệu của intercompany sales

Nếu công ty bán cho khách ngoài khác công ty sở hữu delivering plant, có thể tồn tại **external customer billing** và **intercompany billing**, bên cạnh PGI và các chứng từ FI ở hai company code. Truy cả hai luồng theo thiết kế; không lấy external billing làm bằng chứng công nợ nội bộ đã hoàn tất. Nếu là **stock transport** giữa hai plant, phải theo STO/PO history, GI/GR và stock in transit thay vì áp toàn bộ luồng external sales.

## 6. Ma trận điểm dừng: tìm lỗi ở cạnh nào?

| Dấu hiệu đầu tiên sau khi truy tham chiếu | Vị trí dừng có thể có | Cần kiểm tra trước khi sửa |
|---|---|---|
| PO đã được phê duyệt nhưng không có GR | **PO → GR** | Hàng đã đến thật chưa, lịch giao, nhận vào stock type khác, GR block/period/authorization |
| GR có nhưng PO history hiển thị lệch lượng | **GR / reversal / return → PO history** | Movement signs, UoM, item split, 102/return, thời điểm trích báo cáo |
| GR đã post, invoice chưa có | **GR → invoice receipt** | Vendor đã gửi hóa đơn chưa, GR-based IV, kỳ, workflow, interface |
| Invoice xuất hiện nhưng không có AP | **Invoice → FI** | Parked hay posted; accounting link, tax/account error, period, log |
| AP có nhưng payment chưa đi | **Invoice posted → payment** | Payment block, due date, payment proposal, clearing, bank/interface |
| SO có nhưng chưa có delivery | **SO → delivery** | Schedule line, ATP, delivery block, shipping point, credit/control và lịch giao |
| Delivery tồn tại nhưng PGI chưa có | **Delivery → GI** | Picking, batch/serial, stock, goods issue block, period, lỗi movement |
| PGI có nhưng billing chưa có | **PGI/delivery → billing** | Billing relevance, billing block, billing due date, copy control, item status |
| Billing có nhưng không có FI | **Billing → accounting transfer** | Accounting status và log, G/L determination, tax, posting period |
| FI có nhưng báo cáo không thấy | **FI → report** | Company code, fiscal period, ledger, selection filters, reversal, posting status |
| Interface báo gửi thành công nhưng đích thiếu | **Source message → target posting** | Technical ACK, business status, IDoc/API/job log, duplicate/retry, target document |
| STO GI có nhưng GR thiếu | **Supplying plant → receiving plant** | Stock in transit, shipping/receiving, return, cut-off, hai company code và valuation |

**Cách sử dụng:** đi từ trái sang phải theo **luồng đã thiết kế**. Khi lần đầu gặp một cạnh không đúng kỳ vọng, dừng và phân tích cạnh đó, đồng thời kiểm chứng nó có thực sự bắt buộc và đã đến hạn chưa. Không vội sửa downstream hoặc FI chỉ vì đây là nơi phát hiện chênh lệch.

## 7. Tình huống A — Đọc PO history khi số lượng bị cộng sai

### 7.1. Đề bài giả định

Một công ty có:

| Dữ liệu | Giá trị |
|---|---|
| Company code | **C100** |
| Plant / storage location | **P100 / S001** |
| Material | **RM-420** |
| PO item | **4500001100 / 10** (mã minh họa) |
| Ordered quantity | **100 chiếc** |
| Giá mua | **200.000 VND/chiếc**, bỏ qua thuế, vận chuyển và chênh giá |
| PO total | **20.000.000 VND** |
| Kỳ | 11/2026, tất cả chứng từ ví dụ có cùng kỳ và chưa phát sinh giao dịch khác |
| Mô hình hạch toán | Vật tư tồn kho có GR định giá, invoice theo giá nhận và không có chênh lệch định giá |

Trong PO history xuất hiện các dòng sau:

| Thứ tự | Chứng từ và loại cập nhật | Lượng theo dấu | Giá trị theo giả định |
|---|---|---:|---:|
| 1 | Material document M-GR-01, GR movement 101 | **+60 chiếc** | **+12.000.000 VND** |
| 2 | Material document M-GR-02, GR movement 101 | **+40 chiếc** | **+8.000.000 VND** |
| 3 | Material document M-RV-02, reversal movement 102 tham chiếu GR-02 | **−40 chiếc** | **−8.000.000 VND** |
| 4 | Material document M-GR-03, GR mới movement 101 | **+30 chiếc** | **+6.000.000 VND** |
| 5 | Logistics invoice I-001, đã post cho lượng GR thuần | **90 chiếc được invoiced** | **18.000.000 VND** |

**Không cộng 90 chiếc invoice vào số lượng GR.** Invoice receipt là một mốc khác của nghiệp vụ, mặc dù xuất hiện trong lịch sử PO. Ngoài ra, không cộng tất cả các GR dương 60 + 40 + 30 rồi bỏ qua reversal 40.

### 7.2. Kết quả tự tính

~~~text
Ordered quantity                         = 100 chiếc
GR thuần = 60 + 40 - 40 + 30             =  90 chiếc
Phần còn theo PO trước các chỉ báo đóng  =  10 chiếc

Giá trị GR thuần = 90 × 200.000          = 18.000.000 VND
Giá trị PO chưa nhận = 10 × 200.000      =  2.000.000 VND
Logistics invoice đã post: 90 × 200.000  = 18.000.000 VND
~~~

Với **giả định không có chênh giá, thuế hoặc nghiệp vụ khác**, bút toán minh họa:

| Sự kiện | Hạch toán ở C100 theo giả định |
|---|---|
| GR thuần 90 chiếc | Nợ tồn kho **18.000.000 VND**; Có GR/IR **18.000.000 VND** |
| Invoice đã post 90 chiếc | Nợ GR/IR **18.000.000 VND**; Có AP **18.000.000 VND** |
| GR/IR sau hai mốc | **0 VND** đối với phần đã GR và invoiced theo ví dụ |
| PO còn chưa nhận 10 chiếc | **Không tự tạo GR/IR hoặc AP 2.000.000 VND** chỉ vì PO vẫn còn lượng mở |

**Chẩn đoán đúng:** đơn hàng vẫn còn **10 chiếc chưa nhận**. Đây có thể là **open PO hợp lệ**, không phải hóa đơn thiếu 10 chiếc và cũng chưa chứng minh lỗi accounting. Cần hỏi lịch giao và **final delivery indicator**. Nếu bên mua/nhà cung cấp xác nhận giao 90 là kết thúc, xử lý đóng item theo quyền; không ghi GR khống cho 10 chiếc.

**Chẩn đoán sai thường gặp:** thấy tổng 101 là 130 chiếc nên cho rằng kho nhập thừa 30; hoặc thấy PO 100 và invoice 90 nên ghi “AP thiếu 2.000.000 VND”. Cả hai bỏ qua loại dòng, reversal và điều kiện thực hiện nghiệp vụ.

### 7.3. Biến thể: invoice không khớp GR

Nếu trong **một kịch bản riêng** cùng PO này, invoice đến cho **100 chiếc = 20.000.000 VND** khi GR thuần mới 90 chiếc, chênh lượng là **10 chiếc** tương ứng **2.000.000 VND** theo giá giả định. Hệ thống có thể chặn, hạch toán với payment block hoặc xử lý theo quy tắc khác tùy **GR-based invoice verification**, tolerance và thiết lập invoice. Không mặc định mọi hệ thống đều cho post hoặc đều chặn.

Điểm phải kiểm: số invoice được **parked hay posted**, error/block reason, lượng invoice, PO/GR reference và FI/GR/IR/AP thực tế. Chỉ tính khoản GR/IR còn mở từ **chứng từ đã post**, không dùng riêng số invoice được người dùng nhập vào màn hình.

## 8. Tình huống B — Document flow SD chỉ ra lỗi tại bước chuyển FI

### 8.1. Dữ liệu giả định

| Bước | Số lượng và giá | Trạng thái thực |
|---|---|---|
| Sales order SO-100, item 10 | **50 chiếc**, giá bán **300.000 VND/chiếc** | Đã tạo, được phép giao từng phần |
| Outbound delivery D-100 | **40 chiếc** | Đã tạo và đủ dữ liệu giao |
| Post goods issue | **40 chiếc** | **Đã post**; giả định giá vốn **180.000 VND/chiếc** |
| Billing document B-100 | **40 chiếc = 12.000.000 VND** trước thuế | **Đã tạo** |
| Accounting transfer của B-100 | Giá trị kỳ vọng **12.000.000 VND** trước thuế | **Lỗi account determination**, chưa có accounting document từ billing |

Giả sử company code **C200**, cùng một kỳ, không có return, cancellation, thuế hoặc revenue recognition đặc thù. Theo giả định định giá, PGI đã làm giảm tồn và ghi giá vốn:

\[
\text{COGS}=40 \times 180.000=7.200.000\ \text{VND}
\]

Số lượng chưa giao thuộc sales order là:

\[
50-40=10\ \text{chiếc}
\]

Doanh thu/AR tương ứng **40 chiếc đã billing** là **12.000.000 VND** theo giá giả định, nhưng **chưa được xác nhận đã post vào FI**. Không lấy tổng giá trị SO 50 × 300.000 = **15.000.000 VND** làm khoản AR thiếu: trong bài chỉ **40 chiếc được billing**.

### 8.2. Tìm đúng bước lỗi

1. Từ SO-100 trong VA03, kiểm ordered 50, delivery 40 và phần open 10; không gộp phần open vào lỗi FI.
2. Trong VL03N, xác minh D-100 đã PGI đủ 40, có material document và hạch toán kho/COGS theo giả định.
3. Trong VF03, xác minh B-100 tồn tại, giá trị billing **12.000.000**, trạng thái **not transferred to accounting**.
4. Từ accounting status/log, xác định **account determination** thiếu hoặc sai là thông điệp xác thực của ví dụ; kiểm configuration/data khiến G/L không được xác định.
5. Sau khi sửa đúng quyền, xử lý chuyển FI cho **B-100 hiện hữu** theo công cụ được triển khai; kiểm **FI document mới**, C200, posting date, AR/revenue/tax và dấu vết chuyển.
6. Xác minh không có **billing B-101 trùng** do tạo lại không kiểm reference; retest các billing item khác dùng chung rule nếu sửa customizing.

**Kết luận:** lỗi nằm ở cạnh **Billing → FI**, không phải ở SO → delivery và cũng không phải do 10 chiếc SO chưa giao. Mặc dù số lượng billing là 40 và PGI 40 khớp, **chưa thể đóng giao dịch về mặt kế toán** khi billing transfer còn lỗi.

## 9. Tình huống C — STO trên đường không phải “mất hàng”

Giả định stock transport giữa plant nguồn **P300** và plant nhận **P301**, có STO hai bước với delivery. Nguồn đã **PGI 75 chiếc**; bên nhận mới **GR 70 chiếc**, không có return, reversal hay điều chỉnh khác.

\[
Q_{\text{chưa nhận/chưa đối chiếu}}=75-70=5\ \text{chiếc}
\]

Tại cùng cut-off, **5 chiếc có thể là stock in transit hợp lệ**, chứ chưa chắc là hàng bị mất hoặc GR sai. Truy STO/PO history, delivery, GI/GR, vận đơn, batch, movement và ngày nhận dự kiến. Sau đó đối chiếu:

- Cùng company code hay **cross-company**? Nếu khác company code, còn phải kiểm hóa đơn/công nợ nội bộ và định giá ở hai bên.
- Có **GR chậm** do thời điểm giao hàng, vật tư ở stock type khác, tài liệu GR chưa post hoặc luồng return/correction không?
- Có **split delivery**, chuyển UoM, batch hoặc posting date khác kỳ không?
- Báo cáo stock in transit đang chọn đúng item, plant và ngày chốt chưa?

Chỉ khi chứng cứ vận chuyển/kiểm nhận xác nhận thiếu hàng thực tế mới đi theo quy trình tổn thất, claim hoặc điều chỉnh có phê duyệt. Không tạo GR 5 chiếc giả để làm hai bên cân.

## 10. Phương pháp tìm nguyên nhân gốc theo “mắt xích đầu tiên”

Để tránh sửa triệu chứng, dùng thứ tự:

~~~mermaid
flowchart TD
    A[Chốt giao dịch gốc, item và cut-off] --> B[Đọc luồng nghiệp vụ kỳ vọng]
    B --> C[Truy chứng từ thực và trạng thái từng bước]
    C --> D{Bước đầu tiên lệch expected?}
    D -- Chưa có --> E[Kiểm timing, final status và báo cáo]
    D -- Có --> F{Bước đó có bắt buộc lúc này?}
    F -- Không --> G[Phân loại open hợp lệ và theo dõi]
    F -- Có --> H[Phân loại nguồn: dữ liệu, cấu hình, quyền, kỳ, interface]
    H --> I[Đối chiếu quantity, value, accounting và log]
    I --> J[Khắc phục theo đúng chứng từ có phê duyệt]
    J --> K[Retest và đối chiếu lại luồng]
    K --> L{Tài liệu và số dư đúng?}
    L -- Không --> H
    L -- Có --> M[Đóng ngoại lệ, lưu evidence]
    E --> N[Ghi nhận không đủ điều kiện kết luận lỗi nếu chưa có bằng chứng]
~~~

### 10.1. Nhóm nguyên nhân cần khoanh vùng

| Nhóm | Ví dụ | Bằng chứng xác định |
|---|---|---|
| **Dữ liệu chủ** | Thiếu customer/vendor/BP, material plant data, valuation/account assignment, tax hoặc batch | Trường dữ liệu và log/validation chỉ rõ điều kiện thiếu |
| **Cấu hình** | Account determination, item category, movement, copy control, tolerance, billing relevance | Quy tắc cấu hình đang hiệu lực và transaction test |
| **Quyền & workflow** | PO chờ duyệt, PGI bị giới hạn quyền, invoice bị chặn | Trạng thái approval, authorization error, người xử lý |
| **Cut-off / kỳ** | PGI ngày cuối kỳ, GR sang kỳ sau; kỳ FI đóng | Posting date, fiscal period, thời điểm chạy báo cáo |
| **Logistics thực tế** | Hàng chưa tới, chưa picking, nhận một phần, batch sai | Delivery, vận đơn, physical count, stock type |
| **Giá trị & tiền tệ** | Giá invoice khác PO, currency/tax, price difference, tỷ giá | PO/GR/invoice/FI line items, pricing và rate |
| **Interface** | Message nhận nhưng chưa post, mapping lỗi, retry trùng | Message/job ID, application error, tài liệu đích |
| **Đảo/hủy** | GR đảo 102, billing cancellation, FI reversal | Cặp tài liệu gốc/đảo, quantity/value theo dấu |
| **Sai thiết kế test/report** | Người kiểm chọn sai PO item hoặc lọc khác cut-off | Selection parameters, test requirement và nguồn truy vấn |

Không được sửa dữ liệu chủ/cấu hình ngay khi thấy một lỗi bề mặt: có thể cùng rule đang đúng cho các giao dịch khác. Trước hết cần tìm điều kiện cụ thể kích hoạt sai; sau khi thay đổi, retest lỗi và chạy regression các luồng cùng chịu tác động.

### 10.2. Chứng minh lỗi và chứng minh đã sửa

**Trước sửa:** lưu số tài liệu gốc, item, trạng thái và thông điệp, expected vs actual, ảnh/log, tài khoản/kỳ và lượng/giá trị.  
**Sau sửa:** đọc lại trạng thái bước đã lỗi; xác minh **tài liệu downstream mới có đúng reference và không trùng**, đối chiếu FI/CO và báo cáo trong cùng phạm vi/cut-off phù hợp, sau đó ghi run/test evidence.

Nếu kế toán dùng **reversal, credit memo, return hoặc correction**, phải giữ cả chuỗi điều chỉnh; không xóa chứng từ gốc để làm mất dấu vết audit. Với chứng từ đã post khác kỳ, tuân thủ chính sách khóa sổ và phê duyệt thay vì đổi ngày hạch toán để “làm sạch” báo cáo.

## 11. Những công cụ tra cứu thường gặp trên SAP

| Mục tiêu | SAP GUI thường gặp hoặc ứng dụng tương đương | Cần lấy gì? |
|---|---|---|
| Hiển thị PO và history | **ME23N** | PO/item, GR/IR history, lượng, giá trị, reference, reversal |
| Hiển thị material movement | **MIGO** (hiển thị) hoặc danh sách chứng từ vật tư theo hệ thống | Movement, material document/year/item, plant, posting date, stock type |
| Xem stock theo material | **MMBE** hoặc stock overview | Unrestricted/quality/blocked/in-transit tùy luồng |
| Hiển thị logistics invoice | **MIR4** | Header/item, trạng thái posted/parked, payment block, accounting link |
| Xử lý invoice payment block | **MRBR** khi chức năng được dùng và đủ quyền | Block reason, tolerance và trạng thái sau release |
| Xem sales order | **VA03** | Document flow, schedule line, order/delivery/billing status |
| Xem outbound delivery | **VL03N** | Picking/PGI, lượng giao, material document, batch |
| Xem billing | **VF03** | Billing item, accounting status, reference, cancellation |
| Kiểm billing chưa chuyển FI | **VFX3** nếu có hoặc ứng dụng tương đương | Error log, blocking reason, accounting transfer status |
| Xem tài liệu kế toán | **FB03** hoặc Journal Entry apps | Company code, fiscal year, FI document, G/L, AR/AP, reversal |
| Kiểm stock in transit | **MB5T** nếu có hoặc báo cáo logistics phù hợp | STO/item, lượng chưa GR, selection date |
| Theo dõi integration | Monitoring IDoc/API/AIF/job theo triển khai | Message ID, technical và business status, target reference |

Những mã trên không bảo đảm có trong mọi phiên bản/edition SAP và không phải danh sách bắt buộc. Chọn công cụ được triển khai và quyền xem phù hợp. Với **PO history**, thực hiện drill-down chứng từ để xác nhận FI; với **SD document flow**, xem trạng thái và dữ liệu accounting của billing; với **interface**, phân biệt technical acknowledgment với business posting.

## 12. Ma trận kiểm thử chẩn đoán sai lệch

| Mã test | Dữ liệu/triệu chứng | Điểm lỗi hoặc kết luận kỳ vọng |
|---|---|---|
| **D01 — PO còn mở** | PO 100, GR thuần 90, invoice 90, chưa final delivery | Còn 10 chưa nhận; không tự báo lỗi FI hoặc invoice thiếu |
| **D02 — GR reversal** | GR 60 + 40, đảo 40, nhận lại 30 | GR thuần **90**, không phải 130; reference 102 đúng |
| **D03 — Invoice parked** | GR đã post, invoice chỉ parked | Tồn/GR/IR có thể đã post; AP invoice chưa post theo trạng thái |
| **D04 — Invoice payment blocked** | Invoice đã post FI, payment block | AP có thể đã hiện hữu; lỗi ở bước payment, không phải invoice → FI |
| **D05 — Invoice quantity mismatch** | GR 90, invoice 100 | Chênh 10 chiếc/2 triệu theo giá ví dụ; xử lý tùy tolerance và GR-based IV |
| **D06 — SO open** | SO 50, PGI và billing 40 | Open sales quantity 10; không lấy SO value 50 làm AR thiếu |
| **D07 — SD billing not transferred** | Billing 40 × 300.000, account determination lỗi | Bước lỗi billing → FI; missing billing FI 12 triệu trước thuế |
| **D08 — Delivery chưa PGI** | Delivery tạo, PGI status chưa post | Không tuyên bố xuất kho hoàn tất; kiểm picking, stock, authorization, period |
| **D09 — Billing cancellation** | Bản gốc và cancellation cùng tồn tại | Tính giá trị net và kỳ hạch toán; không cộng trùng |
| **D10 — STO in transit** | PGI 75, GR 70, không return/reversal | 5 chiếc chưa nhận cần truy logistics, chưa mặc định mất hàng |
| **D11 — Cross-period** | PGI tháng 11, billing tháng 12 | Phân loại timing/cut-off đúng, không cộng hai kỳ vào cùng trạng thái |
| **D12 — Duplicate retry** | API timeout, source đã tạo target document | Phát hiện document đích trước retry, không tạo trùng |
| **D13 — FI missing from report** | FI document có thật nhưng báo cáo không thấy | Kiểm filter, company code, fiscal period, ledger, reversal |
| **D14 — Sai valuation** | GR đúng số lượng nhưng vào sai tài khoản | Bước kho đúng lượng nhưng FI account sai; root cause từ valuation/account determination |
| **D15 — Authorized correction** | Có defect được sửa, cần post lại bước thiếu | Tài liệu mới đúng reference, quantity/value/net FI, không phát sinh duplicate |

**PASS của test chẩn đoán** là phát hiện **đúng nguyên nhân hoặc trạng thái hợp lệ**, không phải ép tất cả dòng chứng từ bằng nhau. Với lỗi cố ý, PASS khi hệ thống báo lỗi theo quy tắc và đội kiểm thử xác định đúng bước dừng.

## 13. Mẫu phiếu truy vết sai lệch

~~~text
Exception ID:        <mã phiếu>
Module / process:    MM P2P / SD O2C / STO / PP / FI / interface
System/client:      <môi trường được kiểm>
Cut-off / timestamp:<kỳ, giờ trích báo cáo và nguồn>

Root document:      <PO/SO/STO/order number + item>
Company / plant:    <company code, plant, storage location>
Material / UoM:     <material, batch nếu có, đơn vị>
Quantity:           ordered / GR / GI / delivered / billed / returned
Value / currency:   PO / material / invoice / billing / FI
References:         <material document, invoice, delivery, billing, FI>
Status by step:     <created / parked / posted / blocked / reversed / open>

Expected sequence:  <các bước theo design, điều kiện/đến hạn>
Actual sequence:    <số chứng từ và trạng thái từng bước>
First broken edge:  <ví dụ Billing B-100 -> FI posting>
Root cause:         <evidence: log, master, configuration, period, role>
Business impact:    <quantity, AP/AR, GR/IR, revenue, COGS, stock, CO>

Action:             <đề xuất có phê duyệt, owner, ngày xử lý>
Correction docs:    <reversal/credit/new posting/reference nếu có>
Retest:             <actual after fix, tài liệu FI/CO và net reconciled>
Regression scope:   <các luồng liên quan đến thay đổi>
Decision:           OPEN / RESOLVED / VALID OPEN ITEM / ACCEPTED EXCEPTION
Evidence / reviewer:<link log/ảnh/chứng từ và người xác nhận>
~~~

**Điều kiện đóng lỗi:** (1) luồng kỳ vọng đã được xác minh, (2) bước dừng thực sự được chứng minh bằng reference/status, (3) nguyên nhân và tác động được phân loại, (4) chứng từ sau sửa không trùng và số lượng/giá trị được hòa giải, (5) các tài liệu FI/CO nếu bắt buộc đã post đúng công ty và kỳ, (6) có người phê duyệt và bằng chứng kiểm lại. Với **open item hợp lệ**, không gọi “RESOLVED” theo nghĩa đã ghi bổ sung; ghi “VALID OPEN ITEM” và thời điểm theo dõi.

## 14. Những lỗi phân tích thường gặp

1. **Chỉ nhìn trạng thái header.** Một sales order có thể có nhiều item, một item đã giao hết, item khác còn open.
2. **Cộng mọi dòng lịch sử PO như cùng loại.** Invoice receipt không làm tăng GR quantity, reversal làm giảm GR net.
3. **Tìm FI từ PO chưa GR rồi kết luận lỗi.** Tại nhiều quy trình PO chưa phát sinh bút toán tồn/AP.
4. **Đồng nhất invoice payment block với invoice chưa post.** Có thể AP đã được ghi.
5. **Lấy delivery quantity thay PGI.** Delivery đã tạo không bảo đảm hàng đã xuất khỏi tồn.
6. **Lấy billing number làm bằng chứng có doanh thu FI.** Cần trạng thái accounting transfer và FI reference.
7. **Không phân biệt kỳ chứng từ.** PGI trước cut-off, GR/billing sau cut-off có thể tạo tồn đường hoặc khác kỳ cần giải thích.
8. **Quên cancellation/reversal/return.** Báo cáo số gross không phải net, có thể làm lệch gấp đôi.
9. **So số tiền nhưng bỏ qua material, plant, batch, tax, currency.** Giá trị bằng nhau không bảo đảm cùng giao dịch.
10. **Sửa master data hoặc post bổ sung trước khi truy reference.** Gây duplicate, sai lịch sử hoặc ảnh hưởng giao dịch khác.
11. **Dựa vào technical success của interface.** Phải tìm business document đích và accounting posting thực tế.
12. **Chỉ chữa lỗi hiện tại, không kiểm hồi quy.** Một rule account determination sửa cho vật tư A có thể ảnh hưởng nhiều material/plant khác.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** PO 100 chiếc có các dòng 101 +60, 101 +40, 102 −40 và 101 +30. GR thuần là bao nhiêu? Có nên cộng invoice 90 chiếc vào số GR không?

**Câu 2.** PO còn 10 chiếc chưa nhận, invoice đã post cho đúng 90 chiếc GR thuần và GR/IR của phần đã nhận bằng 0. Có thể khẳng định nhà cung cấp chưa xuất hóa đơn 10 chiếc là lỗi FI không?

**Câu 3.** SO 50 chiếc, PGI 40 chiếc, billing 40 chiếc × 300.000 VND đã tạo nhưng chưa chuyển accounting. Mắt xích đầu tiên cần điều tra là đâu? Giá trị AR từ billing chưa ghi FI theo giả định là bao nhiêu?

**Câu 4.** MM invoice đã post vào AP nhưng bị payment block. Cần tìm lỗi ở bước invoice → FI hay invoice → payment?

**Câu 5.** STO đã PGI 75 chiếc, GR 70 chiếc, không có reversal và return. Có thể khẳng định mất 5 chiếc không?

**Câu 6.** Một interface bị timeout nhưng có khả năng đã tạo accounting document. Trước khi retry, cần đối chiếu thông tin nào?

**Đáp án tự đối chiếu:**

1. **90 chiếc** = 60 + 40 − 40 + 30. **Không** cộng lượng invoice vào GR vì đây là hai loại cập nhật khác nhau.
2. **Không.** PO có thể còn open 10 chiếc hợp lệ, chưa giao/nhận; AP/invoice đang khớp 90 chiếc đã nhận. Kiểm lịch giao và final indicator.
3. **Billing → accounting transfer**; giá trị billing đã tạo nhưng chưa FI-post là **40 × 300.000 = 12.000.000 VND** trước thuế. Phần SO còn open 10 chiếc là vấn đề khác.
4. **Invoice posted → payment**, vì FI/AP có thể đã hạch toán đầy đủ. Kiểm payment block reason, due date, quy trình release.
5. **Không.** 5 chiếc có thể đang vận chuyển hoặc chờ GR; kiểm stock in transit, chứng từ nhận và cut-off.
6. Kiểm **business reference/idempotency key, source message ID, log kỹ thuật và business, target document, company code, fiscal year, amount, timestamp, reversal và trạng thái posting**, tránh tạo trùng.

**Ghi nhớ khi làm SAP Functional:** chẩn đoán sai lệch hiệu quả là **khóa chứng từ gốc và cut-off → truy item/reference qua PO history hoặc SD document flow → xác nhận trạng thái post/blocked/reversed → đối chiếu lượng và tiền → xác định cạnh đầu tiên lệch expected → sửa có phê duyệt → đọc lại FI/CO và số dư**. Không coi “chưa thấy trong báo cáo” là bằng chứng đầy đủ rằng giao dịch chưa phát sinh.
