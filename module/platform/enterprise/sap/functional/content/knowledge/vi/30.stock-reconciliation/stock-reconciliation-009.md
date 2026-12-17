# Kiểm chứng chênh lệch giữa tồn theo lô và tồn theo đơn vị đóng gói sau khi tách kiện

## 1. Bối cảnh và mục tiêu

Doanh nghiệp quản lý một thành phẩm theo **lô (batch)** để truy xuất nguồn gốc, hạn dùng và chất lượng; đồng thời đóng sản phẩm thành thùng, kiện hoặc **handling unit (HU)** để lưu trữ, vận chuyển và soạn hàng. Sau khi tách kiện, người kiểm kho có thể nhìn thấy **13 thùng nguyên** nhưng báo cáo tồn theo lô vẫn ghi **168 chiếc, tương đương 14 thùng**. Sự chênh lệch biểu kiến có thể đơn thuần do một thùng đã mở và 12 chiếc được đóng thành các kiện lẻ. Nó cũng có thể phản ánh lỗi quy đổi, thao tác chia HU chưa hoàn tất, hàng đã xuất khỏi kho hoặc thiếu hàng thực tế.

Trong phạm vi **SAP_FUNCTIONAL**, người phụ trách cấu hình và kiểm chứng các quy trình SAP về sản xuất, mua hàng, bán hàng, logistics, tài chính và kiểm soát chi phí cần xác định **đâu là số lượng tồn thực tế đã hạch toán, đâu là cách hàng đang được đóng gói**. Bài này thuộc chương **Đối chiếu tồn kho**, tập trung vào việc nối dữ liệu chủ và chứng từ giữa **Batch Management, MM-IM, Logistics Execution/Handling Unit Management, SAP EWM (nếu triển khai)** và các tác động **FI/CO**.

Kết thúc bài, người học có thể:

1. Phân biệt **batch**, **HU**, **đơn vị tính cơ sở (base UoM)**, **đơn vị đóng gói**, **stock type** và **stock item/quant**.
2. Lập công thức đối chiếu tồn theo lô với tổng lượng của các HU hoặc đơn vị hàng rời sau khi tách kiện.
3. Chứng minh khi nào thao tác chia/đóng gói lại chỉ thay đổi cấu trúc HU, và khi nào có biến động tồn kho hoặc giá trị kế toán.
4. Truy vết dữ liệu theo material–plant–storage location–batch–stock type–HU, xử lý các tình huống batch trộn, HU lồng nhau, chuyển kho hoặc hàng đang trong warehouse task.
5. Điều tra chênh lệch bằng chứng từ và kiểm kê, tránh tạo nhập kho/xuất kho điều chỉnh khi chưa xác nhận nguyên nhân.

> **Nguyên tắc:** Số **kiện/thùng còn nguyên** không phải phép đo đầy đủ của **số lượng tồn theo lô**. Trước khi kết luận thiếu hoặc dư, hãy quy về cùng **base UoM**, cùng phạm vi kho, loại tồn và thời điểm.

## 2. Mô hình dữ liệu: một lô có thể nằm trong nhiều kiện

| Đối tượng | Ý nghĩa trong SAP | Điều cần kiểm tra |
|---|---|---|
| **Material** | Mã vật tư và đơn vị tính cơ sở dùng để quản lý tồn | Mã, base UoM, alternative UoM, batch management, material type |
| **Batch (lô)** | Nhận diện nhóm hàng theo quy tắc batch-level của doanh nghiệp, thường phục vụ truy xuất và quản lý chất lượng | Material, batch number, plant nếu liên quan, ngày sản xuất/hạn dùng và trạng thái batch |
| **Handling unit – HU** | Đơn vị xử lý logistics có mã định danh, vật tư đóng gói và các dòng nội dung bên trong; có thể lồng HU | HU ID, packaging material, HU header, HU items, stock owner, số lượng, batch và vị trí |
| **Stock item / quant** | Lượng tồn thực tế ở một tổ hợp thuộc tính kho, có thể nằm trong HU | Material, batch, quantity, base UoM, stock type, bin, owner, entitled-to-dispose, HU reference |
| **Base UoM** | Đơn vị nền để cộng trừ tồn của vật tư | Chiếc (EA/PC), kg, lít… tùy material master |
| **Alternative UoM / pack specification** | Đơn vị quy đổi hoặc cấu trúc đóng gói: hộp, thùng, pallet | Hệ số quy đổi, hiệu lực, quy cách số sản phẩm trong kiện; cần phân biệt UoM với số HU thực tế |
| **Stock type** | Loại tồn như unrestricted-use, quality inspection, blocked hoặc stock category tương đương trong EWM | Quy tắc sử dụng và ánh xạ giữa hệ thống kho với MM-IM |

**Batch** trả lời câu hỏi *“sản phẩm thuộc lô nào?”*; **HU** trả lời *“sản phẩm đang được đóng trong đơn vị logistics nào?”*. Một batch có thể phân bố trên nhiều HU; một HU trong hệ thống cho phép **mixed HU** có thể chứa nhiều material hoặc nhiều batch dưới dạng **các HU item/stock item riêng biệt**. Do đó không thể suy ra “mỗi HU = một batch” hay “mỗi batch = một thùng”.

Ví dụ một mixed HU:

| HU | HU item | Material | Batch | Lượng (EA) |
|---|---|---|---|---:|
| HU-MIX01 | 10 | MAT-01 | B-A | 8 |
| HU-MIX01 | 20 | MAT-01 | B-B | 5 |
| HU-MIX01 | 30 | MAT-02 | B-Z | 6 |

Khi đối chiếu batch **B-A** của MAT-01, chỉ cộng **8 EA** ở item 10; không cộng toàn bộ 19 EA của HU-MIX01. Nếu HU chứa **HU con**, cũng không cộng lượng ghi tổng ở HU cha **và** toàn bộ lượng của HU con một lần nữa.

### 2.1. Thùng nguyên, thùng quy đổi và HU không phải một đại lượng

Giả sử material có **base UoM = EA** và alternative UoM là **BOX**, với **1 BOX = 12 EA**:

~~~text
Tồn theo base UoM         = 168 EA
Tồn quy đổi theo BOX      = 168 / 12 = 14 BOX-equivalent
Thùng nguyên còn niêm     = có thể chỉ 13 BOX
Phần lẻ                   = 12 EA đang nằm trong các gói/HU nhỏ hơn
Số HU thực tế             = tùy cách đóng gói; không bắt buộc bằng 14
~~~

**BOX-equivalent** là giá trị toán học tính từ đơn vị quy đổi, **không khẳng định đang tồn tại 14 thùng nguyên vẹn**. Khi thùng được mở và chia thành hai gói 7 EA và 5 EA, số thùng nguyên giảm 1, số HU có thể tăng, nhưng tổng lượng sản phẩm **không đổi**.

Nếu quy cách đóng gói vật lý thay đổi mà conversion của material master chưa cập nhật, hoặc vật tư được phép dùng **batch-specific units of measure**/quy đổi biến thiên theo cấu hình, phải xác minh hệ số đúng cho lô và giao dịch; không áp 1 BOX = 12 EA một cách máy móc cho mọi material.

## 3. Phạm vi so sánh phải thống nhất trước khi tính chênh lệch

Một kết quả đối chiếu chỉ có ý nghĩa khi hai phía cùng phạm vi:

| Chiều đối chiếu | Cách chọn thống nhất | Lỗi thường gặp |
|---|---|---|
| **Thời điểm** | Cùng thời điểm chốt số liệu hoặc cùng posting date/cutoff | Một báo cáo đã cập nhật xuất hàng, báo cáo còn lại chưa |
| **Material / batch** | Đúng material, đúng batch theo quy tắc batch-level | Cùng batch number nhưng material/plant khác; mixed HU bị cộng trọn |
| **Plant / storage location / warehouse** | Đúng kho quản lý và ánh xạ IM–EWM | So tồn plant tổng với chỉ một storage location hoặc một storage bin |
| **Stock type / category** | Unrestricted, QI, blocked, returns, special stock… được phân tích đúng loại | So toàn bộ tồn batch với chỉ tồn khả dụng để pick |
| **Owner / entitled / special stock** | Cùng chủ sở hữu hàng, đối tượng được quyền định đoạt và loại tồn đặc biệt | Hàng ký gửi, sales order stock hoặc project stock bị lẫn với tồn công ty |
| **UoM** | Chuyển mọi lượng về base UoM bằng conversion phù hợp | Đọc “10 BOX” là “10 EA”, hoặc làm tròn kiện lẻ |
| **Trạng thái nghiệp vụ** | Phân biệt thực post/confirmed với đề xuất/draft/open warehouse task | Cộng stock nguồn và stock đích của một lệnh chuyển đang mở |

Trong EWM, **physical stock**, **available stock**, **stock in warehouse tasks** và báo cáo **warehouse HU contents** có thể khác nhau do cách hệ thống phân loại hoặc khóa sử dụng. Không lấy báo cáo *available-to-pick* thay cho tổng tồn vật lý khi đối chiếu với **MM-IM on-hand**.

### 3.1. Phương trình đối chiếu

Chọn một **material–plant–storage location–batch–stock category** và cùng thời điểm \(t\). Khi dữ liệu kho đã đồng bộ, không có hàng ở các trạng thái trung gian cần điều chỉnh và các HU/stock item được đếm duy nhất:

\[
Q_{\text{batch, IM}}(t)
= \sum Q_{\text{stock item trong HU}}(t)
+ \sum Q_{\text{stock item không gắn HU}}(t)
\]

Các số lượng đều tính bằng **base UoM**. Phần “không gắn HU” chỉ có mặt nếu mô hình kho cho phép và thực sự có stock như vậy; **HU header, packing material, empty HU và HU cha không phải một lượng hàng bổ sung**.

Khi hai hệ thống không cùng trạng thái đồng bộ, lập một **bảng cầu đối chiếu** cho các khoản đang xử lý, chẳng hạn goods movement đã post ở MM nhưng giao diện EWM chưa xử lý, stock nằm trong inbound/outbound process, open warehouse tasks hoặc sai khác stock category mapping. Mỗi khoản cầu phải có **chứng từ tham chiếu**, thời điểm và điều kiện kết thúc rõ ràng; không tự thêm một số “hàng đang chuyển” để ép tổng khớp.

Quy ước chênh lệch:

~~~text
Chênh lệch số lượng (base UoM)
    = Lượng batch trong phạm vi đối chiếu
    - Tổng stock items theo HU và hàng không gắn HU trong đúng phạm vi

Nếu chênh lệch = 0: dữ liệu số lượng cân đối ở thời điểm/phạm vi đã chọn.
Nếu chênh lệch != 0: kiểm tra phạm vi, UoM, trạng thái chứng từ và đồng bộ
                       trước khi xác nhận thiếu/dư vật lý.
~~~

**Không** áp phép cộng của phương trình này cho các báo cáo có định nghĩa khác nhau (ví dụ tổng stock IM một storage location so với stock khả dụng EWM chỉ trong một storage type) khi chưa lọc và đối chiếu ánh xạ.

## 4. Tách kiện thực sự thay đổi những gì?

| Hành động | Cấu trúc kiện/HU | Lượng batch trên sổ tồn | Có nhất thiết phát sinh material document / FI? |
|---|---|---|---|
| Chuyển 24 EA từ HU-A sang HU-B, **cùng material, batch, plant, stock type và đối tượng định giá** | HU-A giảm, HU-B tăng | **Không đổi** | Repack thuần túy thường chỉ ghi nhận thay đổi HU/warehouse task; không mặc nhiên sinh material document MM hay FI |
| Mở 1 BOX 12 EA, đóng 7 EA và 5 EA sang hai HU nhỏ | Số BOX nguyên giảm, HU/gói lẻ tăng | **Không đổi** | Không có tăng/giảm tồn chỉ vì đổi quy cách đóng gói |
| Chuyển stock giữa storage bin cùng phạm vi stock | Vị trí HU hoặc stock item thay đổi | **Không đổi** ở cấp plant/batch | Thường có warehouse task trong EWM; không nhất thiết có chuyển giá trị FI |
| Chuyển sang **storage location, stock type, owner, special stock hoặc valuation area** khác | Có thể thay HU và thuộc tính kho | **Có thể đổi** ở phạm vi đang so; tổng plant hoặc công ty có thể vẫn không đổi | Cần kiểm tra vật tư/chứng từ chuyển kho, stock posting và valuation thực tế |
| Goods issue cho outbound delivery được post | HU có thể rời kho, stock item giảm | **Giảm** on-hand tương ứng | Thường có material document, hạch toán giá trị/COGS theo nguồn hàng và cấu hình |
| Inventory difference / scrap được phê duyệt và post | Giảm hoặc tăng stock item tương ứng | **Thay đổi** | Với tồn được định giá thường có ảnh hưởng FI; tài khoản tùy nghiệp vụ và cấu hình |
| Đổi batch gán cho hàng | Stock được phân loại lại theo batch | **Batch cũ giảm, batch mới tăng** nếu được thực hiện bằng nghiệp vụ chuyển phù hợp | Không thể giải quyết chỉ bằng đổi tên HU; phải có quy trình chuyển batch và chứng từ được phép |

Điểm quan trọng: **tách kiện** là sự kiện đóng gói, còn **biến động tồn** phụ thuộc loại nghiệp vụ được ghi nhận. Một thao tác trong EWM có thể cần **warehouse task** và xác nhận trước khi HU contents phản ánh đích đến. Ngược lại, việc tháo một màng co vật lý không tạo giao dịch SAP cho đến khi người dùng hoặc tích hợp cập nhật trạng thái đóng gói.

~~~mermaid
flowchart TD
    A["Stock của batch B trong kho"] --> B["HU-01: 48 EA"]
    A --> C["HU-02: 60 EA"]
    A --> D["HU-03: 60 EA"]
    C --> E["Tách 24 EA sang HU-04"]
    E --> F["HU-02: 36 EA"]
    E --> G["HU-04: 24 EA"]
    D --> H["Mở 1 BOX 12 EA, chia thành 7 + 5"]
    H --> I["HU-03: 48 EA"]
    H --> J["HU-05: 7 EA"]
    H --> K["HU-06: 5 EA"]
    B --> L["Tổng batch vẫn 168 EA"]
    F --> L
    G --> L
    I --> L
    J --> L
    K --> L
~~~

## 5. Ví dụ xuyên suốt: số kiện giảm nhưng batch không thiếu hàng

Một doanh nghiệp lưu trữ thành phẩm **FG-500** thuộc **batch B-2612**, tại **plant 1000**, **storage location 0001**, cùng stock type **unrestricted-use**. Kho có quản lý HU và một quy trình đóng gói/repack được ghi nhận trong hệ thống kho. Mọi lượng bên dưới tính theo **EA (chiếc)**, và quy cách tham khảo **1 BOX = 12 EA**.

Để phép tính có thể tự kiểm, giả định:

- Không có goods receipt, goods issue, chuyển plant/storage location, thay đổi batch, scrap hay kiểm kê điều chỉnh trong suốt hai thao tác tách.
- Cả sáu HU cuối cùng nằm trong **cùng phạm vi đối chiếu**; không còn stock item chưa gắn HU, HU lồng nhau, mixed batch hoặc warehouse task đang mở.
- Hệ số 1 BOX = 12 EA đúng cho material và lô này; không có serial management làm thay đổi yêu cầu truy vết.
- Giá tiêu chuẩn phục vụ minh họa giá trị, nếu cần, là **250.000 VND/EA**, không đổi trong khoảng xét.

### 5.1. Trạng thái trước tách kiện

| HU ban đầu | Số BOX nguyên | Số lượng EA | Batch |
|---|---:|---:|---|
| HU-01 | 4 | 48 | B-2612 |
| HU-02 | 5 | 60 | B-2612 |
| HU-03 | 5 | 60 | B-2612 |
| **Tổng** | **14** | **168** | **B-2612** |

Tồn theo batch nhìn trong báo cáo MM-IM: **168 EA**. Tổng số lượng nội dung của ba HU: **48 + 60 + 60 = 168 EA**. Trước khi tách, hai góc nhìn cân bằng.

### 5.2. Hai thao tác tách kiện

**Thao tác 1: chia HU-02.** Từ HU-02 có 5 BOX = 60 EA, chuyển **2 BOX = 24 EA** sang **HU-04** mới. HU-02 còn **3 BOX = 36 EA**. Batch không đổi vì đây là repack trong cùng phạm vi.

**Thao tác 2: mở một BOX ở HU-03.** HU-03 từ **5 BOX = 60 EA** còn **4 BOX nguyên = 48 EA**. Mười hai chiếc của BOX vừa mở được chia thành **HU-05 chứa 7 EA** và **HU-06 chứa 5 EA**. Hai HU này lưu hàng lẻ; chúng **không phải một BOX nguyên**.

### 5.3. Trạng thái sau tách và đối chiếu

| HU cuối | BOX nguyên thực tế | Hàng lẻ (EA) | Tổng EA trong HU |
|---|---:|---:|---:|
| HU-01 | 4 | 0 | 48 |
| HU-02 | 3 | 0 | 36 |
| HU-03 | 4 | 0 | 48 |
| HU-04 | 2 | 0 | 24 |
| HU-05 | 0 | 7 | 7 |
| HU-06 | 0 | 5 | 5 |
| **Tổng** | **13 BOX nguyên** | **12 EA lẻ** | **168 EA** |

~~~text
Tồn batch theo MM-IM                  = 168 EA
Tổng stock items theo sáu HU           = 48 + 36 + 48 + 24 + 7 + 5
                                      = 168 EA
Chênh lệch số lượng                    = 168 - 168 = 0 EA

Số BOX nguyên sau khi mở kiện          = 4 + 3 + 4 + 2 = 13 BOX
Số EA trong BOX nguyên                 = 13 x 12 = 156 EA
Số EA lẻ                               = 7 + 5 = 12 EA
Tổng EA                                = 156 + 12 = 168 EA
Tổng BOX-equivalent                    = 168 / 12 = 14 BOX-equivalent
~~~

Nếu người kiểm kho chỉ nhân **13 BOX × 12 = 156 EA** rồi so với **168 EA** theo batch, họ thấy thiếu **12 EA**. Đây là **chênh lệch do phương pháp đếm bao bì**, không phải thiếu hàng thật: 12 EA đang nằm trong HU-05 và HU-06. Số lượng HU cũng tăng từ **3 lên 6**, nhưng không có hàng nhập mới.

### 5.4. Đối chiếu giá trị tồn kho

Với giá tiêu chuẩn **250.000 VND/EA** và giả định không có biến động định giá:

~~~text
Giá trị batch trước tách  = 168 x 250.000 = 42.000.000 VND
Giá trị batch sau tách    = 168 x 250.000 = 42.000.000 VND
Biến động giá trị do repack thuần túy     = 0 VND
~~~

Việc số BOX nguyên giảm 14 → 13 **không tạo lỗ hủy hàng 3.000.000 VND** (12 × 250.000). Muốn ghi nhận hao hụt thực tế phải có bằng chứng thiếu hàng và nghiệp vụ điều chỉnh kho được phê duyệt. Nếu **vật tư bao bì** có tồn kho hoặc chi phí riêng, việc tiêu hao/hủy bao bì có thể là nghiệp vụ khác; không được trộn giá trị bao bì vào số lượng thành phẩm FG-500.

### 5.5. Nếu sau đó có goods issue thực sự

Đây là **mốc mới sau hai thao tác**, không được trộn với ảnh chụp trước tách. Giả sử doanh nghiệp sau đó xuất **toàn bộ 24 EA của HU-04** cho một outbound delivery và đã **post goods issue (PGI)** thành công:

~~~text
Tồn batch on-hand sau PGI          = 168 - 24 = 144 EA
Stock HU còn on-hand               = HU-01 48 + HU-02 36 + HU-03 48
                                  + HU-05 7 + HU-06 5
                                  = 144 EA
Giá trị tồn giảm (giả định S)       = 24 x 250.000 = 6.000.000 VND
Giá trị tồn sau PGI                = 42.000.000 - 6.000.000
                                  = 36.000.000 VND
~~~

Sau PGI, nếu một báo cáo HU vẫn đưa **HU-04 đã xuất** vào tổng on-hand nhưng báo cáo batch chỉ còn **144 EA**, chênh lệch 24 EA là do **khác phạm vi hoặc trạng thái chứng từ**. Kiểm tra stock đã PGI, staging/shipping HU, warehouse task và mốc đồng bộ; **không** post thêm một lần goods issue để ép báo cáo khớp.

## 6. Đọc và đối chiếu dữ liệu trên SAP

### Bước 1. Ghi nhận khóa đối chiếu và ảnh chụp thời điểm

Lập hồ sơ kiểm tra với **material, batch, plant, storage location, warehouse number, stock type, special stock/owner, base UoM, ngày giờ chốt**. Nếu là hàng sản xuất hoặc mua vào, ghi cả **production order/PO**, receipt material document và các lần chuyển kho có liên quan. Với batch managed material, xác minh mã batch theo cách đánh số và cấp batch của hệ thống; không suy luận dựa trên tên giống nhau.

### Bước 2. Kiểm tra material master và quy đổi đóng gói

Trong **MM03** hoặc ứng dụng material/product master tương đương, kiểm tra:

- Base UoM, các alternative UoM và tỷ lệ quy đổi; lưu cả **hệ số** và **chiều** quy đổi.
- Chỉ báo **batch management** và các thuộc tính quản lý batch liên quan.
- Packaging unit hoặc packaging specification được bộ phận kho dùng để tạo kiện; phân biệt **thông số đóng gói vật lý** với **UoM trong master**.
- Loại định giá, valuation area, price control nếu sau đó cần phân tích tác động FI.

Lỗi phổ biến: thao tác viên nhập **2 BOX** nhưng hệ thống diễn giải thành **2 EA** do chọn sai đơn vị; hoặc hiển thị **12 EA** trong hai HU lẻ như thể đó là **2 BOX**. Muốn tính đúng, chuyển **từng dòng HU item** sang base UoM trước khi cộng, giữ lượng chính xác phù hợp độ thập phân cho phép của material.

### Bước 3. Lấy tồn theo batch trong MM-IM

Có thể dùng **MMBE** để xem stock overview theo material/plant/storage location và batch, hoặc **MB52** để xem danh sách tồn theo kho tùy hệ thống. Khi cần số dư tại một **ngày quá khứ**, dùng báo cáo phù hợp như **MB5B** (nếu được triển khai) và đối chiếu chứng từ phát sinh đến kỳ đó. Lưu:

| Dữ liệu tối thiểu | Ý nghĩa |
|---|---|
| Material, plant, storage location, batch | Khóa so sánh |
| Stock type/stock category | Phân biệt unrestricted, QI, blocked… |
| Unrestricted quantity và các lượng tồn khác | Không nhầm tổng tồn với available-to-pick |
| Base UoM và thời điểm số liệu | Phục vụ tính toán đúng |
| Special stock/valuation type nếu có | Tránh cộng lẫn tài sản của chủ thể khác |

**MMBE thường không thể hiện toàn bộ cấu trúc HU, HU lồng nhau và packaging contents.** Báo cáo theo batch và báo cáo theo HU là hai góc nhìn khác nhau; phải lấy cả hai mới đối chiếu được.

### Bước 4. Lấy HU contents ở hệ thống quản lý kho thực tế

Với **LE-HU / Handling Unit Management** truyền thống, có thể xem HU qua **HU03** và thực hiện các thao tác quản lý phù hợp qua **HU02** hoặc chức năng packing trong delivery. Với kho dùng **SAP EWM**, xem **/SCWM/MON** (Warehouse Monitor) để truy HU, stock items và vị trí/bin; thao tác đóng gói/repack tại work center có thể qua **/SCWM/PACK** hoặc ứng dụng tương đương.

**Không mặc định dùng cùng giao dịch HU02 cho mọi kho EWM.** Cần xác định hệ thống nào là nguồn ghi nhận stock và packing chính thức: IM/LE-HU, embedded EWM hay decentralized EWM; chọn ứng dụng đúng theo mô hình đã triển khai.

Trong mỗi HU, cần đối chiếu các trường:

| Trường HU / stock item | Mục đích |
|---|---|
| HU ID, HU cha/con nếu có | Nhận diện kiện và loại trừ việc đếm lặp |
| Material và batch trên **từng dòng nội dung** | Đúng sản phẩm và lô trong mixed HU |
| Stock quantity, stock UoM/base UoM | Quy đổi về EA/kg… để cộng |
| Warehouse number, storage type/bin | Đảm bảo không lọc mất hàng ở staging hoặc work center |
| Stock type/category, owner, entitled-to-dispose, special stock | Cùng phạm vi với IM sau ánh xạ |
| Packaging material / pack specification | Giải thích thùng nguyên, thùng mở và bao bì lẻ |
| HU/warehouse task status, outbound/inbound reference | Phân biệt lượng đang xử lý, đã confirmed hoặc đã PGI |

Với **nested HU**, hãy tính tổng dựa trên **stock item duy nhất**; HU cha chỉ là lớp đóng gói, không tạo thêm 1 lượng thành phẩm. Với **mixed HU**, cộng theo đúng batch item. Với **empty HU**, chỉ có bao bì, không thêm stock của thành phẩm.

### Bước 5. Truy thao tác tách/đóng gói lại

Đối chiếu dấu vết giao dịch của:

1. **HU nguồn** trước thao tác: batch, stock item, quantity, unit, bin và trạng thái.
2. **HU đích** dự kiến: HU ID, material/batch, số lượng chuyển.
3. **Warehouse task hoặc packing action**: số tham chiếu, trạng thái open/confirmed, người thao tác và thời điểm.
4. **HU contents sau thao tác**: quantity còn ở nguồn và quantity đã được ghi ở đích.
5. **Các nghiệp vụ phát sinh song song**: inbound GR, goods issue, chuyển stock type, inventory difference hoặc thay đổi special stock.

Đối với repack thuần túy, phép kiểm tra tối thiểu là:

~~~text
HU nguồn trước tách = HU nguồn sau tách + tổng quantity thực nhận tại HU đích
Ví dụ: 60 EA        = 36 EA               + 24 EA
~~~

Nếu nguồn đã trừ 24 EA nhưng đích chưa tăng, kiểm tra **warehouse task/packing status**, queue hoặc vị trí stock trung gian. Nếu màn hình nguồn và đích được lấy tại hai thời điểm khác nhau, lấy lại một ảnh chụp đồng nhất trước khi kết luận lỗi. **Không tự nhân đôi 24 EA ở cả nguồn và đích** khi cộng stock theo giao dịch chưa xác nhận.

### Bước 6. Kiểm tra chứng từ MM và tích hợp IM–EWM

Dùng **MB51** hoặc ứng dụng hiển thị material documents để xem GR, GI, transfer posting và điều chỉnh đã được hạch toán. Trong EWM, đối chiếu warehouse tasks, delivery/packing documents, queue/tích hợp nếu có. Quan sát:

- **Cùng phạm vi IM, chỉ đổi HU:** thường không có thay đổi **MM-IM batch quantity** hoặc tổng giá trị FI.
- **Đã post PGI:** batch on-hand thường giảm theo số lượng xuất thực tế.
- **Thay đổi stock category/owner/storage location:** kết quả ở một phạm vi có thể giảm trong khi phạm vi khác tăng; cần xác định tài liệu chuyển tương ứng.
- **Stock kiểm định, blocked hoặc dự trữ:** có thể được báo cáo khác stock unrestricted và chưa sẵn cho picking.

Không suy ra chênh lệch chỉ từ số lượng material documents: một hoạt động repack có thể không tạo MM document, còn một stock transfer có thể tạo tài liệu kho mà không tạo tăng/giảm tổng lượng trong plant.

### Bước 7. Kiểm kê vật lý nếu sai lệch vẫn tồn tại

Nếu sau khi quy đổi và giải thích trạng thái giao dịch vẫn còn chênh:

- Kiểm đếm **từng kiện nguyên**, **kiện đã mở**, **HU lẻ** và **hàng chưa đóng gói** tại vị trí thực tế; có nhân chứng/quy tắc kiểm soát theo quy trình.
- So **HU labels/scans** với stock item, kiểm tra batch label, SLED và dấu niêm phong nếu có.
- Kiểm tra có hàng bị bỏ sót ở packing work center, staging bin, hàng đang kiểm định hoặc hàng đã chuyển cho đơn xuất.
- Sử dụng **physical inventory document/procedure** thích hợp cho MM-IM hoặc EWM; chỉ **post inventory difference** sau khi chênh lệch được xác minh và phê duyệt.

Các nghiệp vụ kiểm kê hoặc điều chỉnh có thể phát sinh **material document** và **FI document** đối với hàng được định giá. Movement type, GL, cost center và quy tắc hạch toán phải dựa vào **loại kiểm kê, cấu hình warehouse và account determination thực tế**, không lấy một mã cố định áp cho mọi kho.

## 7. Các nguyên nhân chênh lệch và dấu hiệu phân biệt

| Triệu chứng | Nguyên nhân có thể xảy ra | Cách xác minh |
|---|---|---|
| Báo cáo batch nhiều hơn báo cáo “số thùng nguyên × quy cách” | Thùng đã mở, hàng lẻ được đóng HU nhỏ hoặc chưa đóng gói | Đếm EA của HU lẻ, đối chiếu tổng stock item theo base UoM |
| HU list có nhiều đơn vị nhưng số lượng batch không đổi | Repack làm tăng số HU, không tăng stock | So before/after HU contents và số lượng từng stock item |
| Batch và HU đều tính theo EA nhưng vẫn lệch đúng một lô chuyển | Warehouse task còn open, chụp số ở hai thời điểm khác nhau hoặc queue chưa đồng bộ | Kiểm tra xác nhận WT, packing action, thời điểm và giao diện IM–EWM |
| HU report nhiều hơn batch stock | HU đã PGI còn xuất hiện ở shipping history, dữ liệu in-transit bị cộng hai lần hoặc nested HU trùng | Lọc đúng on-hand, bỏ lịch sử HU và dòng tổng của HU cha |
| Batch stock nhiều hơn tổng các HU đang xét | Hàng rời, thiếu storage type/bin, special stock, HU ở work center hoặc HU lọc sai | Mở rộng đến toàn bộ stock items trong phạm vi và xác minh vật tư không gắn HU |
| Một HU chứa hàng của hai batch nhưng chỉ một batch “gánh” toàn bộ HU | Báo cáo nhóm ở HU header thay vì HU items | Phân tích từng HU stock item theo material/batch |
| Chênh theo kiện nhưng không chênh theo EA | UoM quy đổi, làm tròn BOX, partial BOX hoặc pack specification | So base UoM và số lượng thực, ghi riêng full BOX và loose EA |
| Chênh cả EA sau khi confirmed repack và đồng bộ hoàn tất | Stock item bị mất bản ghi/ghi trùng, sai batch hoặc sai số lượng thực tế | Truy HU source/destination, WT, stock quant, audit log và kiểm kê |
| Tồn batch trên MMBE khác available stock của EWM | Khác cách phân loại stock availability, reservation, warehouse status | So physical stock cùng stock category và ánh xạ IM–EWM, không so available với on-hand |
| Báo cáo batch có tồn QI nhưng HU report chỉ lấy unrestricted | Khác stock type hoặc loại tồn | Lấy stock type đầy đủ, xác minh lot QM, chuyển stock khi được phép |
| Hàng lẻ thực tế ít hơn hệ thống 1 EA | Thiếu vật lý chưa được phản ánh trong SAP | Kiểm kê, chứng từ xác nhận thiếu và điều chỉnh theo quy trình |
| Số lượng không đổi nhưng giá trị kế toán biến động | Điều chỉnh giá, Material Ledger, chuyển valuation area hoặc nghiệp vụ không liên quan repack | Truy material/accounting documents, price changes, posting date, valuation type |

Một báo cáo “số pallet” cũng thường sai nếu mỗi pallet không chứa cùng số thùng: **HU count** là số mã logistics; chỉ khi các pallet có số lượng giống nhau và không có mở/tách mới có thể suy lượng bằng cách nhân số pallet với định mức.

## 8. Tác động tài chính: khi nào phải kiểm chứng FI/CO?

Trong trường hợp **repack thuần túy** của mục 5, stock vẫn là **168 EA cùng batch, plant, valuation area và stock type**, không có nghiệp vụ hàng hóa làm thay đổi số lượng hoặc giá trị. Giá trị thành phẩm theo giả định S vẫn là **42.000.000 VND**. Tách HU không phải sự kiện ghi nhận **doanh thu, giá vốn hay chi phí hao hụt** chỉ vì số kiện thay đổi.

Trái lại, nếu phát hiện **thiếu hàng vật lý** và được hạch toán chênh lệch kiểm kê, tổng lượng tồn có thể giảm, dẫn đến biến động giá trị đối với vật tư được định giá. Ví dụ độc lập: phát hiện và phê duyệt thiếu **1 EA**, đơn giá áp dụng **250.000 VND/EA**, không có điều chỉnh giá khác. Biến động minh họa:

~~~text
Tồn SAP trước điều chỉnh = 168 EA
Số kiểm kê thực tế        = 167 EA
Chênh lệch thiếu          = 1 EA
Giá trị tồn giảm giả định = 1 x 250.000 = 250.000 VND
Tồn sau posting chênh     = 167 EA
~~~

| Bút toán minh họa sau khi post chênh lệch kiểm kê | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí chênh lệch kiểm kê/hao hụt theo tài khoản xác định | 250.000 | — |
| Tài khoản tồn kho thành phẩm được định giá | — | 250.000 |
| **Tổng** | **250.000** | **250.000** |

Số tiền và tài khoản thực tế có thể khác theo price control **S/V**, Material Ledger, tồn âm, valuation area, cách hạch toán khác biệt và cấu hình tự động xác định tài khoản. Không dùng ví dụ này để **tự phát sinh bút toán** khi chưa có physical inventory document và xác nhận thiếu hàng.

Nếu chênh lệch đến từ **batch sai** nhưng tổng lượng material không đổi, có thể phải xử lý phân loại/chuyển batch bằng nghiệp vụ có chứng từ; tác động giá trị phụ thuộc batch-specific valuation hoặc split valuation, **không** được coi mặc định là một bút toán lãi/lỗ kiểm kê.

## 9. Kiểm soát khi có EWM, nhiều lớp HU hoặc nhiều hệ thống

### 9.1. EWM và MM-IM có mức chi tiết khác nhau

MM-IM thường trả lời “**tồn tại material–plant–storage location–batch–stock type** là bao nhiêu?”. EWM thường trả lời thêm “**stock nằm trong HU nào, storage type/bin nào, owner nào, trạng thái warehouse task nào?**”. Đối chiếu cross-system cần xác nhận **warehouse mapping**, **stock category mapping** và thời điểm interface/queue đã xử lý.

Ví dụ một **warehouse task** chuyển 24 EA từ HU-02 sang HU-04 đang **open**. Stock có thể vẫn được ghi nhận ở nguồn, trong khi màn hình công việc ở đích hiển thị kế hoạch chuyển 24. Nếu cộng **60 EA nguồn + 24 EA planned đích** như hai lượng tồn đã xác nhận, sẽ tạo dư 24 EA trên báo cáo thủ công. Chỉ dùng **actual confirmed stock**, hoặc ghi rõ phần đang chuyển trong bảng cầu nếu mô hình hiển thị trạng thái trung gian.

### 9.2. HU lồng nhau và pallet tổng

Giả sử pallet **HU-P** chứa hai HU con **HU-C1: 12 EA** và **HU-C2: 24 EA**. Nếu báo cáo HU-P cho tổng **36 EA**, không cộng **36 + 12 + 24 = 72 EA**. Tồn thành phẩm thực chỉ là **36 EA**. Đếm các **stock items** hoặc các HU lá, bảo đảm một stock item không được truy hai lần qua quan hệ parent–child.

### 9.3. Batch trộn, stock đặc biệt và định danh owner

Trong mixed HU, mỗi dòng có thể thuộc batch khác. Trường hợp sales order stock, project stock hoặc consignment có thể mang chủ thể/special stock khác; nhiều warehouse EWM còn có **stock owner** và **entitled to dispose**. Hai HU ở cùng bin không đồng nghĩa thuộc cùng tài sản tồn kho. Tách kiện cũng không cấp quyền sở hữu mới: nếu thuộc tính stock item đổi, cần xác định nghiệp vụ và chứng từ tương ứng.

### 9.4. Batch, hạn sử dụng và traceability

Đối với hàng có batch/SLED quản lý chặt, thao tác tách phải duy trì **batch identifier**, hạn dùng và nhãn đủ để truy xuất từng gói lẻ. Mất nhãn vật lý có thể gây rủi ro kiểm soát dù tổng lượng SAP vẫn đúng. Nếu phải đổi batch thực sự, cần quy trình xử lý được phê duyệt; không đổi tùy tiện ở giao diện HU để che sai lệch batch.

## 10. Quy trình xử lý sai lệch có thể kiểm toán

~~~mermaid
flowchart TD
    A["Phát hiện lệch: batch stock so với HU/kiện"] --> B["Khóa material, batch, plant, sloc, stock type và mốc thời gian"]
    B --> C["Quy đổi toàn bộ về base UoM"]
    C --> D{"Cộng đủ HU items, hàng rời và loại trùng HU cha?"}
    D -->|Chưa| E["Bổ sung stock items và kiểm tra mixed/nested HU"]
    E --> D
    D -->|Rồi| F{"Chênh lệch = 0?"}
    F -->|Có| G["Giải thích chênh số kiện nguyên / BOX-equivalent, lưu bằng chứng"]
    F -->|Không| H["Truy WT, packing, GR/GI, stock type, queue và trạng thái giao diện"]
    H --> I{"Giải thích được bằng nghiệp vụ/đồng bộ?"}
    I -->|Có| J["Đồng bộ/chốt nghiệp vụ hợp lệ rồi lấy lại snapshot"]
    J --> C
    I -->|Không| K["Kiểm kê vật lý theo HU, batch, gói lẻ"]
    K --> L{"Thực sự thiếu/dư?"}
    L -->|Không| M["Sửa dữ liệu báo cáo/cấu hình quy đổi hoặc sai phạm vi"]
    L -->|Có| N["Phê duyệt và post inventory difference đúng quy trình"]
    N --> O["Đối chiếu stock, material document và FI/CO"]
~~~

Quy trình trên tách hai loại kết luận:

- **Lệch biểu kiến:** hết lệch khi cộng đúng EA, lấy đủ hàng lẻ và loại lặp HU; không có chứng từ tăng/giảm tồn cần sinh thêm.
- **Lệch thực tế:** sau khi thống nhất phạm vi và trạng thái, kiểm kê chứng minh số lượng hệ thống khác số thực; cần nghiệp vụ điều chỉnh có thẩm quyền, chứng từ và đối chiếu FI/CO khi có ảnh hưởng định giá.

### Mẫu bảng cầu đối chiếu

| Nguồn / bước kiểm | Material–batch–scope | Số lượng (EA) | Chứng từ, trạng thái và thời điểm |
|---|---|---:|---|
| MM-IM stock tại cutoff | FG-500 / B-2612 / 1000 / 0001 / unrestricted | 168 | Snapshot sau tách, trước PGI |
| HU item on-hand đã confirmed | Cùng phạm vi | 168 | HU-01…HU-06, không tính lặp |
| Hàng không gắn HU | Cùng phạm vi | 0 | Đã xác minh không tồn |
| Khoản chuyển đang mở ảnh hưởng cutoff | Cùng phạm vi | 0 | Không có open WT/integration pending trong ví dụ |
| **Chênh số lượng sau chuẩn hóa** | | **0** | Không cần điều chỉnh |
| **Chênh số BOX nguyên so với BOX-equivalent** | | **1 BOX** | 13 BOX nguyên + 12 EA lẻ = 14 BOX-equivalent |

Khi có open WT hoặc material documents chưa đồng bộ, ghi **từng khoản riêng cùng reference**, không mặc định cộng tất cả “đang chuyển” vào tồn. Bảng cầu phải phản ánh đúng stock đang ở phía nào tại cutoff.

## 11. Bài thực hành: phân biệt chênh đóng gói với thiếu hàng thật

**Bối cảnh độc lập:** Material **FG-700**, batch **B-7001**, plant **1000**, storage location **0002**, cùng một stock type unrestricted và cùng một valuation area. Base UoM là **EA**, quy cách **1 BOX = 12 EA**. Ban đầu tồn theo batch là **132 EA**, tương đương 11 BOX nguyên. Tồn được quản lý trong ba HU:

| HU | Hàng trước tách | Tương đương EA |
|---|---|---:|
| HU-11 | 4 BOX | 48 |
| HU-12 | 5 BOX | 60 |
| HU-13 | 2 BOX | 24 |

Kho thực hiện các thao tác đã xác nhận trong hệ thống:

1. Chuyển **2 BOX** từ HU-12 sang **HU-14** mới.
2. Mở **1 BOX** từ HU-13, chia thành hai HU lẻ **HU-15: 8 EA** và **HU-16: 4 EA**. HU-13 vẫn giữ BOX nguyên còn lại.
3. Không có GR/GI, thay đổi batch, chuyển stock type, HU lồng nhau hoặc stock item ngoài sáu HU. Các báo cáo được chụp cùng thời điểm sau khi cả hai thao tác hoàn tất.
4. FG-700 đang được định giá theo **standard price 180.000 VND/EA**, không đổi trong kỳ.

**Yêu cầu:**

1. Tính lượng EA cuối của từng HU và đối chiếu tổng với tồn batch **132 EA**.
2. Tính số **BOX nguyên**, số EA lẻ và **BOX-equivalent** sau tách. Nếu báo cáo chỉ đếm BOX nguyên, sẽ xuất hiện “thiếu” bao nhiêu EA?
3. Giải thích vì sao hai thao tác trên không tự tạo chênh lệch FI về giá trị tồn kho.
4. Giả sử kiểm kê sau đó phát hiện **HU-16 chỉ còn 3 EA vật lý**, trong khi HU contents trên hệ thống là 4 EA; các HU khác đúng. Tính tồn vật lý toàn batch và **mức thiếu thực tế**, rồi cho biết bước nghiệp vụ cần thực hiện trước khi chỉnh tồn.
5. Nếu chênh lệch thiếu 1 EA đã được phê duyệt và post hợp lệ, tính **giá trị tồn giảm giả định** và giá trị tồn cuối, biết giá tiêu chuẩn không đổi. Nêu ít nhất bốn bằng chứng SAP cần lưu.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

1. HU-11 **48 EA**; HU-12 còn **36 EA**; HU-13 còn **12 EA**; HU-14 mới **24 EA**; HU-15 **8 EA**; HU-16 **4 EA**. Tổng = 48 + 36 + 12 + 24 + 8 + 4 = **132 EA**. Chênh với batch = **0 EA**.
2. BOX nguyên: HU-11 **4**, HU-12 **3**, HU-13 **1**, HU-14 **2**, tổng **10 BOX**. Lẻ = 8 + 4 = **12 EA**. Tổng quy đổi = 10 × 12 + 12 = **132 EA = 11 BOX-equivalent**. Báo cáo chỉ đếm 10 BOX nguyên cho ra 120 EA, nên “thiếu” biểu kiến **12 EA**.
3. Repack cùng material, batch, plant, stock type và valuation area chỉ đổi cách đóng gói. Lượng tồn vẫn 132 EA, giá trị tồn theo giá tiêu chuẩn vẫn **132 × 180.000 = 23.760.000 VND**. Không được ghi hao hụt chỉ vì mất một BOX nguyên.
4. Nếu HU-16 thực chỉ có **3 EA**, lượng thực của toàn batch = 48 + 36 + 12 + 24 + 8 + 3 = **131 EA**. So với SAP 132 EA, **thiếu thực tế 1 EA**. Trước khi post phải xác minh cutoff, warehouse task, vị trí hàng lẻ, đếm lại theo thủ tục kiểm kê, lập chứng từ và lấy phê duyệt phù hợp.
5. Giá trị giảm giả định = 1 × 180.000 = **180.000 VND**; giá trị tồn sau posting = 131 × 180.000 = **23.580.000 VND**. Cần lưu ít nhất: material/batch/plant/sloc và UoM; HU-16 stock item; lịch sử repack/WTs đã confirmed; biên bản/physical inventory document; material document ghi chênh lệch và posting date; accounting document/GL nếu có bút toán FI.

</details>

## 12. Checklist hoàn tất một ca đối chiếu

- [ ] Chốt **material, batch, plant, storage location, stock type, owner/special stock** và thời điểm.
- [ ] Xác minh **base UoM**, alternative UoM, tỷ lệ quy đổi và quy cách đóng gói.
- [ ] Ghi số **batch stock** từ nguồn MM-IM đúng phạm vi; phân biệt on-hand và available.
- [ ] Lấy **HU contents** đầy đủ, cộng từng stock item; xử lý mixed HU, nested HU và empty HU.
- [ ] Đếm riêng **BOX nguyên**, **EA lẻ** và **BOX-equivalent**; không dùng số HU thay cho lượng.
- [ ] Đối chiếu thao tác **tách kiện/repack** theo source–destination và trạng thái warehouse task.
- [ ] Kiểm tra GR, GI, transfer posting, stock category và các giao dịch open/in transit ở đúng cutoff.
- [ ] Nếu kho EWM tích hợp với IM, kiểm tra **stock mapping, queue/interface và trạng thái đồng bộ**.
- [ ] Nếu vẫn lệch EA, thực hiện **kiểm kê vật lý** theo quy trình và xác minh bằng chứng trước khi điều chỉnh.
- [ ] Chỉ sau posting hợp lệ mới đối chiếu **material document, stock, accounting document và FI/CO** khi có tác động giá trị.
- [ ] Lưu kết luận rõ đó là **lệch do bao bì, lệch dữ liệu/trạng thái hay thiếu/dư thực tế**, cùng người chịu trách nhiệm xử lý tiếp.

**Kết luận nghiệp vụ:** Một lô vẫn có thể giữ nguyên **168 EA** sau khi từ 14 thùng nguyên chuyển thành 13 thùng nguyên và hai gói 7 + 5 EA. Tách kiện chỉ gây thiếu hàng khi có bằng chứng rằng **stock item thực tế bị mất hoặc đã rời phạm vi tồn**, không phải khi số lượng kiện giảm. Người làm SAP Functional phải truy vết cùng lúc **batch quantity**, **HU stock items và đơn vị quy đổi**, **warehouse tasks/chứng từ IM**, rồi mới quyết định có cần kiểm kê hoặc ghi nhận chênh lệch FI/CO hay không.
