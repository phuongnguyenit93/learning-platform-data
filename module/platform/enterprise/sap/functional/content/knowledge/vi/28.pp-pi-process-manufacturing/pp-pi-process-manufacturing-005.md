# Tạo process order và xác minh các đầu ra dự kiến trước khi phát hành

> **Chương:** Sản xuất theo mẻ SAP PP-PI  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ nguồn và bút toán để xác định sai lệch.  
> **Tình huống thực hành:** **NM-06**, nhánh phối trộn **ME-20** tại nhà máy **NM01**, ngày **20/06/2026**, theo giờ Việt Nam. Nhánh này độc lập với các tình huống lắp ráp, thu hồi, lập lịch và bảo trì trong bộ thực hành.

## 1. Mục tiêu và điểm quyết định trước khi phát hành

Trong SAP PP-PI, **process order** là đối tượng điều hành sản xuất theo quy trình, gắn sản phẩm/mẻ, nguyên liệu, **master recipe**, các phase/resource, số lượng và thời điểm dự kiến. Sau khi tạo, người phụ trách cần kiểm tra rằng lệnh phản ánh **đúng công thức được phê duyệt và đầu ra mong đợi** trước khi cho phép thực hiện.

Sau bài này, người học có thể:

1. Chuẩn bị dữ liệu chủ và tạo **process order ở trạng thái chưa phát hành**, theo cách hệ thống đang hỗ trợ.
2. Chọn đúng công thức/master recipe hoặc production version, hiệu lực ngày, lô nguyên liệu, trạng thái kiểm nghiệm và hạn dùng.
3. Tính lại yêu cầu **hoạt chất, nguyên liệu và nước**, kiểm giới hạn thiết bị/bồn và **đơn vị tính g–kg**.
4. Đọc trước kế hoạch tạo **đồng sản phẩm**, **phụ phẩm** và **hao hụt**, xác định các điểm kiểm soát chất lượng và truy xuất lô.
5. Kiểm **phương án phân bổ chi phí chung** cho đồng sản phẩm và khoản thu hồi từ phụ phẩm; phân biệt **planned cost** với **actual posting**.
6. Dùng một **pre-release checklist/gate** có bằng chứng, người duyệt và tiêu chí GO/NO-GO; sửa lệnh có kiểm soát nếu chưa đạt.

**Thông điệp chính:** “Lệnh đã được tạo” chỉ xác nhận hệ thống có một đối tượng process order. Nó **không chứng minh** nguyên liệu được chọn đúng, tỷ lệ phối trộn đúng, kết quả đầu ra có thể cân bằng hoặc chi phí đã được phân bổ đúng. **Release** chỉ được thực hiện sau khi hoàn tất các kiểm tra cần thiết theo thiết kế và quyền của doanh nghiệp.

Trong bài, các tỷ lệ, số tiền và trạng thái kiểm nghiệm là dữ kiện giả lập của **ME-20**. Tên transaction, trường dữ liệu, cơ chế batch determination, cách ghi nhận phụ phẩm và luồng costing thực tế có thể khác nhau theo SAP ECC, SAP S/4HANA, cấu hình PP-PI, MM, QM và CO. Không coi ví dụ này là hướng dẫn ghi sổ hoặc phát hành lệnh trên production thật mà chưa phê duyệt.

## 2. Đề bài ME-20: công thức chuẩn và dữ liệu đầu vào

### 2.1. Thông số cần giữ nguyên

| Trường | Dữ liệu ME-20 |
|---|---|
| Nhà máy trong tình huống | **NM01**; ánh xạ tới plant SAP thực tế nếu triển khai |
| Ngày phối trộn | **20/06/2026** |
| Số lượng mẻ kế hoạch | **1.000 kg** |
| Công thức được chọn | **CT-02**, hiệu lực từ **18/06/2026** |
| Giới hạn bồn | **1.000 kg**; không vượt lượng cho phép |
| Công thức chuẩn | **200 kg nguyên liệu nồng độ 50% + 800 kg nước** |
| Hoạt chất mục tiêu | **100 kg** trong mẻ 1.000 kg |
| Nguyên liệu thực tế | Lô **NL-40**, nồng độ **40%** |
| Trạng thái NL-40 | Đã đạt kiểm nghiệm; còn hạn dùng đến **30/06/2026** |
| Lô loại trừ | **NL-39** hết hạn **19/06/2026**; **NL-41** chưa được duyệt |
| Phiếu cân | **250.000 g**, phải nhận diện là **250 kg** |

Không dùng công thức B1/B2, lệnh MO-06 hoặc các số liệu của nhánh lắp ráp để tính cho mẻ ME-20. Đối với SAP, người tạo lệnh phải xác minh **material master**, **recipe group/counter hoặc production version được chọn**, trạng thái hiệu lực, resource, thành phần và stock/batch theo thời điểm sản xuất; mã **CT-02** là tên công thức của bài tập, không phải cam kết rằng mọi hệ thống có master recipe key giống hệt.

### 2.2. Bài toán nồng độ: không thể chỉ dùng số lượng chuẩn

Công thức chuẩn đạt hoạt chất mục tiêu:

\[
200\ \mathrm{kg}\times 50\%=100\ \mathrm{kg\ hoạt\ chất}
\]

Nhưng lô thực tế **NL-40 chỉ có nồng độ 40%**. Nếu dùng nguyên **200 kg** như công thức chuẩn, hoạt chất chỉ là:

\[
200\times 40\%=80\ \mathrm{kg}
\]

Thiếu **20 kg hoạt chất** so với mục tiêu. Phải tính lại nguyên liệu để đạt **100 kg hoạt chất**:

\[
Q_{\mathrm{NL\!-\!40}}=\frac{100}{0,40}=\boxed{250\ \mathrm{kg}}
\]

Vì giới hạn mẻ và bồn là **1.000 kg**, lượng nước còn lại:

\[
Q_{\mathrm{nước}}=1.000-250=\boxed{750\ \mathrm{kg}}
\]

**Bản tính dự kiến trước phát hành:**

~~~text
Mục tiêu mẻ:                         1.000 kg
Hoạt chất mục tiêu:                    100 kg
Nồng độ lô NL-40:                      40 %
Nguyên liệu NL-40 = 100 / 0,40:        250 kg
Nước = 1.000 - 250:                    750 kg
Tổng nạp bồn:                        1.000 kg
Kiểm hoạt chất:           250 x 40 % = 100 kg
Phiếu cân:            250.000 g / 1.000 = 250 kg
~~~

Nếu lấy **250 kg NL-40 + 800 kg nước** thì lượng nạp bồn là **1.050 kg**, vượt giới hạn **50 kg**. Nếu lấy **200 kg NL-40 + 800 kg nước**, tổng khối lượng vẫn đủ 1.000 kg nhưng thiếu hoạt chất. Vì vậy cần **đồng thời** kiểm **nồng độ mục tiêu và tổng khối lượng**.

Việc đổi lượng nguyên liệu/nước phải theo **quy trình phê duyệt công thức và order change** đang áp dụng. Không được âm thầm ghi đè CT-02 chuẩn hoặc thay tỷ lệ theo nhận định cá nhân; cần lưu phiên bản tính lại, nguồn kết quả kiểm nghiệm của NL-40 và người chịu trách nhiệm duyệt điều chỉnh cho ME-20.

## 3. Tạo process order: từ dữ liệu chủ đến bản lệnh dự thảo

### 3.1. Những đối tượng cần sẵn sàng

| Đối tượng PP-PI liên quan | Nội dung cần kiểm trước khi tạo | Rủi ro nếu sai |
|---|---|---|
| **Material master** | Material đầu vào, nước, đồng sản phẩm SP-A/SP-B, phụ phẩm PP-20; UoM, plant, batch management, valuation và view cần thiết | Đơn vị tính sai, không tạo được material document hoặc sai định giá |
| **Master recipe / production version** | Chọn **CT-02** có hiệu lực **20/06**, đúng công đoạn, component và phương án tính lượng | Hệ thống chọn công thức cũ hoặc sai lượng nạp |
| **Resource/work center** | Resource/bồn có khả năng xử lý mẻ **1.000 kg**, lịch và điều kiện sử dụng phù hợp | Vượt tải bồn hoặc không có khả năng thực hiện |
| **BOM/material list** | Số lượng thành phần cho 1.000 kg và thay đổi được duyệt theo nồng độ thực tế | Thiếu hoạt chất hoặc vượt khối lượng mẻ |
| **Batch & QM** | NL-40 đã được chấp nhận, không hết hạn ở 20/06; loại NL-39 và NL-41 | Nguyên liệu hết hạn/chưa được phê duyệt bị cấp nhầm |
| **Co-products** | SP-A **600 kg** và SP-B **300 kg**, số lượng nhận dự kiến và quy tắc phân bổ | Không ghi nhận đủ sản lượng hoặc sai giá vốn từng sản phẩm |
| **By-product** | PP-20 **60 kg**, giá trị thu hồi **10.000 VND/kg** theo bài | Thiếu sản lượng phụ và khoản giảm chi phí |
| **Loss/scrap** | Hao hụt **40 kg** không nhập kho | Hạch toán hao hụt thành một vật tư tồn kho |
| **Controlling/costing** | Cost object, công thức phân bổ **3:1**, giá dự kiến và settlement/valuation setup | Cả mẻ cân chi phí nhưng SP-A/SP-B nhận sai |
| **Order status/authorization** | Tạo ở trạng thái phù hợp để review, người được phép REL | Lệnh tự động phát hành trước khi hoàn tất gate |

Theo giải pháp SAP, **COR1** thường là transaction tạo process order, **COR2** sửa và **COR3** hiển thị. Những hệ thống có Fiori có thể dùng ứng dụng khác. Có thể bật **automatic release** theo order type hoặc quy trình; nếu phải kiểm trước khi phát hành, người triển khai phải bảo đảm cấu hình/thao tác **không làm lệnh chuyển REL tự động ngoài ý muốn**. Nếu hệ thống chỉ tạo và phát hành cùng một hành động theo thiết kế hiện có, cần điều chỉnh quy trình hoặc kiểm soát thay đổi, không mô tả nhầm là đã có gate trước REL.

### 3.2. Trình tự tạo đề xuất

1. **Xác nhận đề nghị sản xuất:** ME-20, nhà máy NM01, ngày 20/06, số lượng **1.000 kg**. Ghi số order SAP được hệ thống sinh và tham chiếu đến bài thực hành.
2. **Chọn nguyên tắc công thức:** kiểm **CT-02** hiệu lực từ 18/06; xác minh không chọn nhầm recipe trước ngày hiệu lực.
3. **Ghi kế hoạch nguyên liệu theo lô thực tế:** NL-40 **250 kg**, nước **750 kg** theo bản tính được duyệt. Đối chiếu UoM phiếu cân.
4. **Kiểm nguồn nguyên liệu:** trạng thái NL-40, hạn 30/06; không lấy NL-39 hoặc NL-41 làm lô thay thế.
5. **Kiểm resource và phase:** bồn 1.000 kg, thời gian và trình tự sản xuất phù hợp với ngày thực hiện; xác nhận các phase/batch record/process instruction bắt buộc nếu giải pháp có dùng.
6. **Kiểm vật tư đầu ra:** SP-A **600 kg**, SP-B **300 kg**, PP-20 **60 kg**, hao hụt **40 kg**; kiểm đơn vị tính, cách dự kiến ghi nhận và yêu cầu QM.
7. **Kiểm chi phí kế hoạch:** chi phí mẻ **12.600.000**, phụ phẩm thu hồi **600.000**, phần phân bổ đồng sản phẩm **12.000.000 VND**, trọng số **3:1**.
8. **Lưu order chưa phát hành**, mở lại ở chế độ hiển thị và đối chiếu **header, material list, operations/phases, planned outputs, cost estimate và system status**.
9. **Phê duyệt tại pre-release gate**. Chỉ sau đó người có thẩm quyền mới thực hiện release theo quy trình.

Không coi thao tác “Save” hoặc “Create” là bằng chứng đã post **goods issue (GI)**, **goods receipt (GR)** hay FI/CO accounting; trước REL các giá trị chủ yếu là **planned/expected**. Phải đối chiếu lại sau thực hiện, confirmation và goods movement.

### 3.3. Trạng thái lệnh cần xác nhận

Trong các triển khai dùng system status truyền thống:

- **CRTD**: lệnh được tạo; cần kiểm các status bổ sung hoặc user status có chặn nghiệp vụ.
- **REL**: đã phát hành; có thể cho phép bước thực hiện tùy setting, nhưng không đồng nghĩa sản xuất hoàn thành.
- **PCNF/CNF**: phản ánh tình trạng xác nhận một phần/toàn bộ theo thiết kế.
- **PDLV/DLV**: liên quan trạng thái nhập giao thành phẩm; không thay cho quyết định QM về chất lượng.
- **TECO**: kết thúc kỹ thuật; không phải bằng chứng đã settlement và quyết toán hoàn chỉnh.

Tên/ý nghĩa chi tiết và cách các status kết hợp tùy cấu hình, quy trình SAP và ứng dụng. **Pre-release PASS** yêu cầu chưa có REL trái phép, chưa ghi tiêu hao/nhập kho không được phê duyệt và có evidence đầy đủ của kế hoạch.

## 4. Kiểm kế hoạch đầu ra: cân khối lượng mẻ

### 4.1. Đầu ra được giao trong nhánh ME-20

| Dòng đầu ra | Kế hoạch | Diễn giải ở bước nghiệm thu |
|---|---:|---|
| **SP-A** (đồng sản phẩm) | **600 kg** | **A1 400 kg đạt**, **A2 200 kg chờ kiểm** |
| **SP-B** (đồng sản phẩm) | **300 kg** | **B1 300 kg đạt** |
| **PP-20** (phụ phẩm) | **60 kg** | Có giá trị thu hồi **10.000 VND/kg** |
| **Hao hụt** | **40 kg** | Theo dõi riêng, **không nhập kho** |
| **Tổng** | **1.000 kg** | Phải khớp tổng nguyên liệu vào bồn theo giả định |

### 4.2. Kiểm tra cân khối lượng

\[
600+300+60+40=\boxed{1.000\ \mathrm{kg}}
\]

Đầu vào cũng bằng:

\[
250_{\mathrm{NL\!-\!40}}+750_{\mathrm{nước}}=\boxed{1.000\ \mathrm{kg}}
\]

Do đó, theo mô hình khối lượng đơn giản của bài, **tổng đầu vào = tổng đồng sản phẩm + phụ phẩm + hao hụt**. Hai cách tính cùng khớp **1.000 kg**, nhưng điều này mới là **planned mass balance**. Sau khi chạy thật, các quantity thực phải xác minh từ chứng từ cân, xác nhận phase và material movements; không dùng số kế hoạch để tự tạo chứng từ khi chưa sản xuất.

**Tình huống lỗi minh họa:** nếu bỏ quên dòng **PP-20 60 kg**, đầu ra được giải thích mới chỉ:

\[
600+300+40=940\ \mathrm{kg}
\]

Thiếu **60 kg** so với đầu vào; đồng thời thiếu khoản giá trị thu hồi **600.000 VND** trong phương pháp phân bổ đã giao. Không “sửa” lỗi bằng cách tăng SP-A lên **660 kg** hoặc tăng SP-B lên **360 kg** nếu không có sản lượng thực chứng minh; phải khôi phục **đúng chứng từ/dòng phụ phẩm** và kiểm không trùng.

### 4.3. Kiểm số lượng đạt so với số đã sản xuất

**SP-A có tổng sản lượng 600 kg**, nhưng ban đầu chỉ **400 kg A1 đạt**, còn **200 kg A2 chờ QM**. **SP-B 300 kg B1 đạt**. Vì vậy lượng **đồng sản phẩm khả dụng trước khi A2 được QM giải phóng** là:

\[
400_{\mathrm{A1}}+300_{\mathrm{B1}}=\boxed{700\ \mathrm{kg}}
\]

Khi **A2 200 kg** được duyệt đạt, lượng đồng sản phẩm khả dụng trở thành:

\[
400+200+300=\boxed{900\ \mathrm{kg}}
\]

**Lưu ý:** **900 kg** là tổng **đồng sản phẩm** SP-A + SP-B, không phải 1.000 kg tổng mọi dòng đầu ra. Phụ phẩm **PP-20 60 kg** có dòng riêng; tình huống không cấp trạng thái khả dụng của phụ phẩm nên không tự cộng nó vào “đồng sản phẩm khả dụng”. **Hao hụt 40 kg không có tồn kho**.

Khi **tạo order trước release**, các giá trị A1/A2/B1 là **kết quả dự kiến/tiêu chí kiểm thử của nhánh thực hành**, chưa phải batch stock thực tế. Nếu muốn tách các lô trên hệ thống, cần xác định cơ chế **batch creation, GR, inspection lot và usage decision** đang áp dụng. Không lập luận rằng cứ có dòng 600 kg SP-A trên material list thì cả 600 kg đều khả dụng.

## 5. Kiểm tra batch, chất lượng và truy xuất

### 5.1. Nguyên liệu đầu vào: đúng loại, đúng hạn, đúng trạng thái

| Lô được xét | Điều kiện theo thực hành tại 20/06/2026 | Quyết định kiểm soát |
|---|---|---|
| **NL-40** | Nồng độ **40%**, đã đạt kiểm nghiệm, hạn **30/06** | **Được chọn** cho công thức điều chỉnh 250 kg, nếu các kiểm soát khác đạt |
| **NL-39** | Hết hạn **19/06** | **Không chọn** cho mẻ 20/06 |
| **NL-41** | Chưa được duyệt | **Không chọn** dù có thể tồn tại về số lượng |

Không suy ra NL-40 được chọn chỉ vì hệ thống hiển thị đủ tồn. Cần kiểm **batch classification/characteristic nồng độ, quality status, shelf-life expiration date, stock type và kiểm soát cấp phát**. Nếu công thức hiệu lực nhưng batch không phù hợp, gate vẫn FAIL.

**Điểm kiểm âm quan trọng:**

- Batch determination trả NL-39: phát hiện **hết hạn trước ngày thực hiện**.
- Người vận hành cố chọn NL-41: phát hiện **chưa được QC phê duyệt**.
- Kết quả cân nạp là **250.000 g**: đối chiếu về **250 kg**, không diễn giải thành 250.000 kg.
- Kết quả tính nguyên liệu đúng nhưng nước giữ **800 kg**: chặn vì tổng **1.050 kg** vượt bồn.

Các biện pháp chặn/cho phép còn phụ thuộc điều kiện và giao dịch thực tế. Test yêu cầu **hành vi kiểm soát đúng theo thiết kế đã phê duyệt**, không khẳng định SAP tự động ngăn mọi trường hợp chỉ từ một cờ dữ liệu.

### 5.2. Đồng sản phẩm và QM

Với sản phẩm SP-A, cần theo dõi:

1. Lô **A1 400 kg**: được kiểm tra và đạt trong dữ liệu bài.
2. Lô **A2 200 kg**: **chờ kiểm** cho đến khi QM có quyết định phù hợp.
3. Lô **B1 300 kg**: đã đạt cho SP-B.

Trên SAP có thể có **inspection lot, quality inspection stock, usage decision, batch status** hoặc logic kiểm soát chất lượng khác. Cần kiểm đúng trạng thái **usable/unrestricted** và điều kiện xuất của từng lô, không thay bằng trạng thái tổng của process order.

Chỉ sau khi A2 đạt kiểm tra mới được tính **900 kg đồng sản phẩm khả dụng** theo tình huống. Nếu test phối trộn lại **50 kg A1 + 30 kg A2 = 80 kg A3** sau bước kiểm soát phù hợp, phải giữ liên kết **cả hai lô cha**, và số lượng còn:

| Lô SP-A | Trước phối A3 | Chuyển vào A3 | Sau phối |
|---|---:|---:|---:|
| **A1** | 400 kg | 50 kg | **350 kg** |
| **A2** | 200 kg | 30 kg | **170 kg** |
| **A3** | 0 kg | Nhận 80 kg | **80 kg** |
| **Tổng SP-A** | **600 kg** | Chuyển nội bộ | **600 kg** |

Đây là **biến thể truy xuất sau thực hiện**, không phải một bước phải hạch toán khi vừa tạo ME-20. Không đếm **80 kg A3 là sản lượng mới tăng thêm** của mẻ, và không lấy **A2 đang chờ QM** ra sử dụng ngoài quy trình cho phép.

Nếu 200 kg A2 bị nhập nhầm vào A1, phải **đảo đúng chứng từ sai rồi ghi lại vào A2** theo quyền, kiểm tổng SP-A vẫn **600 kg** và không nhân lô. Pre-release gate nên xác định từ đầu **cách định danh batch, người chịu trách nhiệm QM và phương án truy xuất** để tránh không có dữ liệu dòng dõi khi đã sản xuất.

## 6. Kiểm chi phí kế hoạch và phân bổ đồng sản phẩm

### 6.1. Dữ kiện chi phí của ME-20

Bài tập cho **chi phí chung của mẻ là 12.600.000 VND**. Đây là tổng chi phí dùng để **minh họa phân bổ**, không có bảng chi tiết giá mua NL-40, giá nước, công lao động hoặc chi phí máy. Vì vậy **không tự phân rã** 12.600.000 VND theo vật tư/công nếu nguồn không cung cấp.

Phụ phẩm **PP-20** có số lượng **60 kg**, giá trị thu hồi **10.000 VND/kg**:

\[
V_{\mathrm{PP\!-\!20}}=60\times 10.000=\boxed{600.000\ \mathrm{VND}}
\]

Chi phí còn lại cho đồng sản phẩm SP-A và SP-B theo phương pháp bài tập:

\[
C_{\mathrm{phân\ bổ}}=12.600.000-600.000
=\boxed{12.000.000\ \mathrm{VND}}
\]

Trọng số đã được duyệt **SP-A : SP-B = 3 : 1**, tức tổng **4 phần**:

\[
C_{\mathrm{SP\!-\!A}}=12.000.000\times\frac{3}{4}
=\boxed{9.000.000\ \mathrm{VND}}
\]

\[
C_{\mathrm{SP\!-\!B}}=12.000.000\times\frac{1}{4}
=\boxed{3.000.000\ \mathrm{VND}}
\]

Giá trị bình quân của từng đồng sản phẩm trên **lượng đã sản xuất**:

\[
c_{\mathrm{SP\!-\!A}}=\frac{9.000.000}{600}
=\boxed{15.000\ \mathrm{VND/kg}}
\]

\[
c_{\mathrm{SP\!-\!B}}=\frac{3.000.000}{300}
=\boxed{10.000\ \mathrm{VND/kg}}
\]

| Nhóm | Sản lượng | Giá trị theo mô hình | Giá trị trên kg |
|---|---:|---:|---:|
| SP-A đồng sản phẩm | **600 kg** | **9.000.000 VND** | **15.000 VND/kg** |
| SP-B đồng sản phẩm | **300 kg** | **3.000.000 VND** | **10.000 VND/kg** |
| PP-20 phụ phẩm | **60 kg** | **600.000 VND thu hồi/giảm chi phí** | **10.000 VND/kg** |
| **Tổng giá trị phân bổ và thu hồi** | — | **12.600.000 VND** | — |

**Không lấy 700 kg khả dụng trước QM làm mẫu số phân bổ** nếu đang áp dụng **quy tắc bài tập trên sản lượng đã sản xuất**. A2 vẫn đóng góp vào **600 kg SP-A** dùng cho kế hoạch costing, dù chưa được phép đưa ra sử dụng; cần tách **valuation và stock status** với **phương pháp phân bổ**.

### 6.2. Trọng số thay đổi: kiểm soát phiên bản và tác động

Trong **bản sao thử riêng**, nếu trọng số được phê duyệt đổi từ **3:1** sang **2:1**, nhưng tổng còn phân bổ vẫn **12.000.000 VND**:

| Phương án | SP-A | SP-B | Tổng |
|---|---:|---:|---:|
| **Đã duyệt 3:1** | **9.000.000** | **3.000.000** | **12.000.000** |
| **Biến thể 2:1** | **8.000.000** | **4.000.000** | **12.000.000** |
| **Tác động 2:1 so với 3:1** | **−1.000.000** | **+1.000.000** | **0** |

Mặc dù tổng chi phí không đổi, **giá trị từng đồng sản phẩm bị dịch chuyển 1.000.000 VND**. Do đó kiểm kết quả tổng mẻ **không đủ**: phải kiểm **equivalence number/apportionment**, item SP-A/SP-B và cost receiver/settlement rule theo cấu hình.

Không ghi trọng số **2:1** vào lệnh ME-20 chính nếu **3:1 là phương án được duyệt**. Đây là biến thể kiểm thử trên bản sao, không phải dữ liệu dùng cộng với số liệu chính.

### 6.3. Kế hoạch không phải bút toán thực tế

**Trước khi phát hành:** người tạo lệnh xác minh **planned quantities, planned costs, phương pháp phân bổ và điều kiện posting**. Dữ liệu trong màn hình order cost estimate hoặc thông tin dự kiến **chưa phải** chi phí đã phát sinh, tồn kho đã nhập hoặc phân bổ FI/CO đã ghi sổ.

**Sau khi thực hiện:** kiểm consumption/GI, actual phase confirmations, GR của đồng sản phẩm/phụ phẩm, cost line items và settlement/actual costing nếu được áp dụng. Giá trị ghi sổ thực tế có thể phụ thuộc standard/moving average price, ledger, costing, material ledger, valuation, batch, transaction và chính sách kế toán. Không mặc định **9.000.000 VND** và **3.000.000 VND** là số FI phát sinh tại thời điểm tạo lệnh.

**Phụ phẩm:** trong một số cấu hình, ghi nhận by-product tạo **khoản credit cho order**; trong cấu hình khác, cách tính giá trị và account determination có thể khác. Tình huống yêu cầu **giảm 600.000 VND** khỏi chi phí chung trước khi phân bổ, nên functional test phải chứng minh cơ chế thực tế đạt kết quả mong đợi, thay vì tự tạo một dòng “giảm chi phí” không tham chiếu nghiệp vụ.

## 7. Bảng kết quả dự kiến cần có trước release

Đây là bảng **acceptance baseline** để đối chiếu bản lệnh vừa tạo. Chỉ khi tất cả điều kiện bắt buộc đạt mới đề xuất phát hành.

| Kiểm tra | Kết quả dự kiến của ME-20 | Loại bằng chứng |
|---|---|---|
| Ngày, công thức | **20/06/2026**, **CT-02**, hiệu lực từ **18/06** | Order header, recipe/version và validity |
| Batch nguyên liệu | **NL-40** 40%, đạt QM, hạn **30/06** | Batch master, quality/stock status |
| Lô không dùng | **NL-39**, **NL-41** | Lý do loại trừ: hết hạn/chưa duyệt |
| Phiếu cân | **250.000 g = 250 kg** | Weight ticket và UoM conversion |
| Đầu vào | **250 kg NL-40 + 750 kg nước** | Order material list và bản tính nồng độ |
| Hoạt chất | **100 kg** | 250 × 40% |
| Giới hạn bồn | **1.000 kg**, không vượt | Resource capacity và tổng nạp |
| SP-A | **600 kg** (dự kiến A1 400 đạt/A2 200 chờ) | Product/material list, QM plan |
| SP-B | **300 kg** (B1 đạt) | Product/material list, QM plan |
| PP-20 | **60 kg** phụ phẩm, thu hồi **600.000 VND** | By-product planning, costing |
| Hao hụt | **40 kg** không nhập kho | Yield/loss plan và mass balance |
| Cân khối lượng | **250 + 750 = 600 + 300 + 60 + 40 = 1.000 kg** | Phiếu đối chiếu khối lượng |
| Trọng số cost | **3:1** đã duyệt | Costing/apportionment configuration |
| Kết quả cost | **12.600.000 − 600.000 = 12.000.000**; A 9 triệu/B 3 triệu | Planned cost/reconciliation |
| Quyền và trạng thái | Order lưu nhưng **chưa REL**, đủ evidence phê duyệt | Header/system/user status, approval record |

**Giới hạn quan sát:** nếu màn hình order chưa cho nhập riêng A1/A2 hoặc trạng thái QM chưa thể xuất hiện trước khi có GR thật, người học phải ghi chúng vào **bảng tiêu chí nghiệm thu sau thực hiện**, không tạo ra inspection lot hay batch stock giả chỉ để “đạt” gate. Lúc trước release, chỉ cần chứng minh thiết kế **cho phép kiểm được** các lô đầu ra khi chúng phát sinh.

## 8. Pre-release gate: GO hay giữ lệnh chờ?

### 8.1. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A[Tạo ME-20 ở trạng thái chưa REL] --> B{CT-02 hiệu lực 20/06?}
    B -- Không --> X[Giữ lệnh chờ và sửa recipe/version]
    B -- Có --> C{NL-40 đạt QM, còn hạn, có 250 kg?}
    C -- Không --> Y[Giữ lệnh chờ; kiểm batch/tồn và phê duyệt]
    C -- Có --> D{250 NL-40 + 750 nước = 1000 kg và 100 kg hoạt chất?}
    D -- Không --> Z[Giữ lệnh chờ và tính lại]
    D -- Có --> E{A 600 B 300 PP 60 loss 40 cân mẻ?}
    E -- Không --> W[Giữ lệnh chờ và sửa plan output]
    E -- Có --> F{Giảm PP 600k, phân bổ 3:1 đúng?}
    F -- Không --> V[Giữ lệnh chờ và sửa cost setup]
    F -- Có --> G{QM trace, status và approver đạt?}
    G -- Không --> U[Giữ lệnh chờ bổ sung evidence]
    G -- Có --> H[Phê duyệt GO; release theo quyền]
~~~

### 8.2. Điều kiện vào và điều kiện ra

**Điều kiện vào:** đã có yêu cầu mẻ 1.000 kg, recipe **CT-02**, dữ liệu batch/quality, xác nhận bồn và bản tính hiệu chỉnh **NL-40 250 kg / nước 750 kg**. Người tạo lệnh được cấp quyền, cấu hình cho phép **review trước REL**.

**PASS/GO** khi:

- Công thức và ngày hiệu lực phù hợp, không dùng nguyên liệu ngoài danh sách được chấp nhận.
- Nồng độ và khối lượng cân chính xác; bồn không vượt giới hạn.
- Các dòng **SP-A, SP-B, PP-20 và hao hụt** có quy tắc ghi nhận rõ; định nghĩa QM cho A2 có thể kiểm sau GR.
- Cost allocation **3:1** và khoản thu hồi phụ phẩm **600.000 VND** được kiểm trên cơ sở đúng.
- Không có lỗi critical về dữ liệu chủ, batch, resource, phiên bản công thức, quyền hoặc trạng thái auto-release.
- Có **người phê duyệt**, timestamp và bằng chứng bản lệnh trước phát hành.

**NO-GO/GIỮ CHỜ** khi thiếu một điều kiện bắt buộc. Không phát hành chỉ vì lệnh tạo được hoặc vì cần kịp lịch. Nếu dữ liệu mới (kết quả chất lượng, nồng độ) thay đổi, cập nhật bản tính và order qua change control, lưu **giá trị trước/sau**.

**Kết quả của gate không phải kết quả sản xuất:** lệnh mới ở trạng thái phù hợp để phát hành, không được đánh dấu thành phẩm đã nhập kho, sản lượng đã xác nhận hoặc settlement hoàn tất.

## 9. Sai lệch thường gặp và cách tìm bước gây lỗi

| Triệu chứng | Sai lệch | Nguyên nhân cần kiểm | Hướng khắc phục |
|---|---|---|---|
| Dùng **200 kg NL-40 + 800 kg nước** | Chỉ **80 kg hoạt chất**, thiếu 20 kg | Recipe standard chưa hiệu chỉnh theo assay 40% | Tính lại NL-40 250 kg, nước 750 kg; duyệt thay đổi |
| Dùng **250 kg NL-40 + 800 kg nước** | Tổng **1.050 kg**, vượt bồn 50 kg | Đổi nguyên liệu mà không trừ nước | Chặn release; sửa nước còn 750 kg |
| Phiếu cân **250.000 g** hiểu thành **250.000 kg** | Sai UoM cực lớn | Quy đổi g/kg và decimal separator | Chuẩn hóa **250 kg** và kiểm đơn vị của order |
| Chọn **NL-39** | Hết hạn từ **19/06** trước mẻ 20/06 | Batch determination không áp điều kiện SLED | Loại lô, xác minh NL-40 |
| Chọn **NL-41** | Lô chưa duyệt | Không kiểm QM/batch status | Giữ order; không tiêu hao lô chưa hợp lệ |
| Chọn công thức trước **CT-02** | Sai phiên bản có hiệu lực | Production version/master recipe selection | Kiểm validity từ 18/06, tạo/sửa đúng theo quyền |
| Thiếu **PP-20** trong đầu ra | Chỉ giải thích **940 kg** và thiếu **600.000 VND** thu hồi | By-product planning hoặc GR bị bỏ | Khôi phục dòng đúng, không tăng A/B tùy tiện |
| SP-A chỉ ghi **400 kg** vì A2 chờ kiểm | Thiếu **200 kg** sản lượng đã sản xuất theo giả định | Nhầm stock khả dụng với tổng output | Tách **600 kg produced** khỏi **400 kg available**, kiểm QM |
| A2 chờ QM nhưng được tính là unrestricted | Khả dụng bị thổi từ **700 lên 900 kg** trước duyệt | Bỏ qua inspection/usage decision | Sửa quyền/status và đối chiếu tồn theo lô |
| Cost allocation nhập **2:1** | A 8 triệu/B 4 triệu thay vì A 9/B 3 triệu | Sai trọng số phiên bản | Phục hồi **3:1** cho ME-20 chính |
| Tính giá thành trên **700 kg khả dụng** | Unit cost khác giả định dù output 900 kg | Nhầm dữ liệu QM với cơ sở phân bổ | Tính trên sản lượng **A600/B300** theo bài |
| Order **REL** ngay khi Save | Chưa qua pre-release gate | Auto-release hoặc thiếu status control | Kiểm cấu hình/quyền, dừng quy trình và xử lý theo approval |
| Có planned PP-20 nhưng actual thiếu GR | Cost credit và traceability chưa đủ sau thực hiện | Chưa post nghiệp vụ phụ phẩm | Kiểm movement/reference, nhập bù đúng phiếu, tránh duplicate |

Hãy tìm **mắt xích đầu tiên sai**: công thức → batch/assay → material quantity → resource/mass balance → product plan → costing → trạng thái/order approval. Không dùng bút toán FI thủ công để chữa một lỗi nồng độ hoặc số lượng chưa được khẳng định ở kế hoạch mẻ.

## 10. Ranh giới giữa pre-release và đối chiếu sau sản xuất

### 10.1. Những việc được kiểm trước phát hành

- Order tồn tại và vẫn trong trạng thái cho phép review.
- Bản kế hoạch đầu vào, output, co-/by-product, hao hụt và resource đã khớp.
- Batch đầu vào dự kiến phù hợp với hạn dùng, kiểm nghiệm và tính nồng độ.
- Các bước ghi nhận sau này (phase confirmation, PI sheet/process message, goods issue, goods receipt, QM inspection, settlement) có **đường chứng từ và owner rõ**.
- Chi phí **planned** và phương án allocation được duyệt.

### 10.2. Những việc chỉ được xác minh sau khi đã thực hiện

| Mốc sau release | Tài liệu/bằng chứng thực tế | Vì sao cần phân biệt |
|---|---|---|
| Cấp phát nguyên liệu | Phiếu cân, goods issue/material document, batch, quantity | Chỉ có reservation chưa có actual consumption |
| Xác nhận phase | Process/phase confirmation, thời gian và actual yield, message từ PCS/MES nếu có | Planned quantity chưa phải actual confirmation |
| Nhập đồng sản phẩm | GR/material documents của SP-A/SP-B, batch và valuation | Order planned outputs chưa làm tăng tồn |
| Nhập phụ phẩm | GR của PP-20, amount 600.000 theo phương án bài và posting thực tế | Nếu thiếu dòng, mass balance/cost credit sai |
| Ghi hao hụt | Chứng từ hoặc cách theo dõi loss/scrap theo design | Không tạo tồn cho 40 kg hao hụt |
| QM/usage decision | A1/A2/B1, inspection lot, kết quả và stock transfer khi cần | A2 200 kg chưa khả dụng trước khi đạt |
| CO/FI reconciliation | Material ledger/stock value, actual costs, allocation, settlement | Planned cost chưa phải số tài chính cuối kỳ |

**Ví dụ kiểm thiếu phụ phẩm sau thực hiện:** giả sử SP-A 600 kg, SP-B 300 kg, hao hụt 40 kg đã được ghi/giải thích, nhưng **PP-20 60 kg chưa nhập**. Báo cáo chỉ giải thích được **940 kg**; nếu thiết kế giá trị phụ phẩm đúng như đề, khoản giảm chi phí **600.000 VND** cũng chưa đủ. Khi tìm được phiếu hợp lệ, **nạp bù đúng PP-20 một lần**, không tăng A/B hay tạo hai lần GR. Sau đó đối chiếu lại quantity và cost.

**Ví dụ kiểm batch A2:** sau khi xử lý QM đạt, tổng đồng sản phẩm khả dụng tăng **700 → 900 kg** theo bài. Đây là thay đổi **stock status/availability**, không phải tự động tạo thêm 200 kg sản lượng mới.

## 11. Ma trận kiểm thử cho bài ME-20

| Test | Dữ kiện/điều kiện | Expected result |
|---|---|---|
| **PI-01 — Tạo dự thảo** | Tạo ME-20 ngày 20/06, 1.000 kg | Có số process order, đúng nhà máy, **chưa REL** trước gate |
| **PI-02 — Recipe validity** | CT-02 hiệu lực từ 18/06 | Chọn đúng CT-02 cho 20/06, tránh recipe cũ |
| **PI-03 — Assay** | NL-40 40%, cần 100 kg hoạt chất | Nguyên liệu phải **250 kg**, không giữ 200 kg chuẩn |
| **PI-04 — Water balance** | NL-40 250 kg, bồn 1.000 kg | Nước **750 kg**, tổng 1.000 kg |
| **PI-05 — Sai chuẩn** | Thử 200 kg NL-40 + 800 kg nước | Phát hiện chỉ có **80 kg hoạt chất**, không đạt |
| **PI-06 — Quá bồn** | Thử 250 kg NL-40 + 800 kg nước | Phát hiện **1.050 kg**, vượt 50 kg |
| **PI-07 — UoM** | Phiếu cân 250.000 g | Quy đổi **250 kg**, quantity trong order chuẩn |
| **PI-08 — Batch hợp lệ** | NL-40 còn hạn 30/06, đã đạt QM | Được chọn nếu đủ điều kiện stock/cấu hình |
| **PI-09 — Lô không hợp lệ** | NL-39 hết hạn; NL-41 chưa duyệt | Không chọn/không cấp trái quy tắc, lưu cảnh báo |
| **PI-10 — Planned output** | A 600, B 300, PP 60, hao 40 | Cân **1.000 kg**, PP-20 không bị bỏ sót |
| **PI-11 — QM availability** | A1 400 đạt, A2 200 chờ, B1 300 đạt | **700 kg** đồng sản phẩm khả dụng trước A2 pass |
| **PI-12 — QM release** | A2 200 kg đạt sau kiểm nghiệm | Khả dụng tăng lên **900 kg** đồng sản phẩm |
| **PI-13 — Cost & by-product** | Cost 12,6 triệu; PP 60 × 10.000 | Credit **0,6 triệu**, còn **12 triệu** cho A/B |
| **PI-14 — Allocation 3:1** | A 600 kg, B 300 kg | A **9 triệu/15.000 per kg**, B **3 triệu/10.000 per kg** |
| **PI-15 — Thử 2:1 riêng** | Bản sao thay tỷ trọng | A **8 triệu**, B **4 triệu**, tổng vẫn 12 triệu; không đổi lệnh chính |
| **PI-16 — Thiếu PP-20** | Không nhập 60 kg phụ phẩm khi thực hiện | Phát hiện tổng **940 kg** và thiếu credit **600.000 VND** |
| **PI-17 — Batch lineage** | Phối A1 50 kg + A2 30 kg sau đủ điều kiện | A3 **80 kg**, A1 còn 350, A2 còn 170; tổng A vẫn 600 |
| **PI-18 — Nhập sai batch** | A2 200 kg bị nhập nhầm A1 | Đảo đúng chứng từ và ghi lại A2, không tăng tổng SP-A |
| **PI-19 — Auto-release** | Order chuyển REL trước phê duyệt | Gate **FAIL**, xác định auto-release/status control và xử lý có quyền |
| **PI-20 — Không post sớm** | Trước REL kiểm material/FI/CO documents | Không có actual GI/GR hoặc journal sai thời điểm do tạo lệnh |

**Cách đọc ma trận:** PI-01 đến PI-10, PI-13 đến PI-15 và PI-19/20 chủ yếu kiểm **cấu hình/kế hoạch trước release**. PI-11/12, PI-16/17/18 còn có **điểm nghiệm thu sau sản xuất/QM**; ở thời điểm tạo lệnh chỉ chuẩn bị rule và expected result, **không giả mạo tài liệu đã post** để đánh dấu PASS. Mỗi test phải có environment, order/reference, planned vs actual, người kiểm, ảnh/log và trạng thái.

## 12. Mẫu biên bản pre-release sign-off

~~~text
PRACTICE_CONTEXT_ID: nha-may
Case / Order:        NM-06 / ME-20
Plant:               NM01 (SAP plant mapping: <mã thực tế>)
Planned date:        20/06/2026; Time zone: Asia/Ho_Chi_Minh
SAP Order ID:        <số do hệ thống sinh>
Status at review:    <CRTD / user status, chưa REL>
Recipe/version:      CT-02, valid from 18/06/2026

INPUT CONTROL
  Planned batch:     NL-40; 40 % assay; QM approved
  Expiry:            30/06/2026
  Excluded batches:  NL-39 expired 19/06; NL-41 not approved
  Ticket:            250.000 g = 250 kg
  Active target:     100 kg
  Ingredients:       NL-40 250 kg + water 750 kg
  Tank total/cap:    1.000 kg / 1.000 kg

EXPECTED OUTPUTS
  Co-product A:      600 kg (A1 400 pass; A2 200 pending QM)
  Co-product B:      300 kg (B1 300 pass)
  By-product PP-20:   60 kg
  Loss:               40 kg (not GR to stock)
  Mass balance:    1.000 = 600 + 300 + 60 + 40 kg

PLANNED COSTING (NOT ACTUAL FI POSTING)
  Shared cost:       12.600.000 VND
  By-product credit:    600.000 VND (60 x 10.000)
  Allocable:         12.000.000 VND
  Approved ratio:    A:B = 3:1
  SP-A:               9.000.000 VND / 600 kg = 15.000 VND/kg
  SP-B:               3.000.000 VND / 300 kg = 10.000 VND/kg

GATE
  Recipe/date:       PASS / EXCEPTION
  Batch/QM/SLED:     PASS / EXCEPTION
  Assay/quantity:    PASS / EXCEPTION
  Resource capacity: PASS / EXCEPTION
  Output/mass:       PASS / EXCEPTION
  Cost method:       PASS / EXCEPTION
  Status/role:       PASS / EXCEPTION
  Evidence:          <recipe, order screens, batch, calculation>
  Decision:          GO TO RELEASE / HOLD
  Prepared by:       <Functional/Production planner>
  Approved by:       <Production/Quality/Controlling owner>
  Sign-off time:     <timestamp và version>

POST-EXECUTION CHECK (KHÔNG ĐÁNH DẤU ĐÃ POST TẠI GATE)
  GI / actual mix:   <material document/phase confirmations>
  GR co/by-products: <document, batch and quantity>
  QM usage decision: <A1/A2/B1>
  CO/FI actual:      <actual cost and settlement references>
~~~

Biên bản nên được lưu cùng **version công thức**, dữ liệu kiểm nghiệm NL-40, bằng chứng đủ công suất bồn và bảng kiểm chi phí. Nếu có sửa order trước release, ghi **lý do, số lượng trước/sau và phê duyệt**. Khi phát hành thực sự, ghi trạng thái/timestamp và user đã chuyển REL; không ghi ngược ngày giờ phát hành.

## 13. Những sai lầm phổ biến

1. **Dùng định mức 200 kg nguyên liệu nồng độ 50% cho lô thực tế 40%.** Kết quả thiếu hoạt chất dù khối lượng mẻ vẫn đúng.
2. **Tăng nguyên liệu lên 250 kg nhưng giữ nước 800 kg.** Vượt giới hạn bồn 50 kg.
3. **Hiểu 250.000 g là 250.000 kg.** Sai hệ số 1.000 trong quy đổi UoM.
4. **Chọn batch chỉ theo số lượng còn trong kho.** NL-39 hết hạn và NL-41 chưa duyệt không phù hợp.
5. **Bỏ qua hiệu lực CT-02 từ 18/06.** Lệnh ngày 20/06 cần recipe/version đúng và điều chỉnh có quyền.
6. **Tính 600 + 300 + 40 = 940 rồi tăng tùy ý SP-A.** Dòng thiếu là phụ phẩm **PP-20 60 kg**, không phải sản lượng A mới.
7. **Đếm A2 200 kg chưa qua QM là hàng có thể sử dụng ngay.** Phải tách produced 900 kg đồng sản phẩm khỏi available 700 kg trước khi A2 đạt.
8. **Nhầm phụ phẩm với hao hụt.** PP-20 có số lượng và giá trị thu hồi; 40 kg hao hụt không nhập tồn.
9. **Dùng 700 kg available làm mẫu số costing.** Tình huống yêu cầu phân bổ trên sản lượng đã sản xuất SP-A 600 và SP-B 300.
10. **Lấy tỷ lệ khối lượng 600:300 thay trọng số cost 3:1.** Hai quy ước khác nhau: cơ sở phân bổ phải theo tỷ lệ đã duyệt.
11. **Đổi trọng số 2:1 trên lệnh chính chỉ vì tổng cost không đổi.** A và B đổi giá trị mỗi bên 1 triệu.
12. **Tưởng planned cost và planned output là actual postings.** Cần chứng từ GI, GR, QM, FI/CO sau sản xuất.
13. **Nhập PP-20 bù nhiều lần khi thấy report chưa cập nhật.** Phải kiểm reference/job trạng thái trước khi retry.
14. **Auto-release ngoài ý muốn.** Tạo order và phát hành lệnh là hai mốc có trách nhiệm phê duyệt khác nhau.
15. **Trộn dữ liệu lắp ráp, PP/DS hoặc bảo trì vào ME-20.** Các nhánh của NM-06 được thử độc lập; không cộng chi phí từ nhánh khác để cân mẻ phối trộn.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Với mục tiêu **100 kg hoạt chất** và lô NL-40 nồng độ **40%**, cần bao nhiêu kg NL-40? Nếu bồn giới hạn 1.000 kg thì nước còn bao nhiêu?

**Câu 2.** Nếu lấy 200 kg NL-40 40% và 800 kg nước, mẻ thiếu bao nhiêu kg hoạt chất? Nếu lấy 250 kg NL-40 và 800 kg nước thì vi phạm điều kiện nào?

**Câu 3.** Phiếu cân **250.000 g** tương đương bao nhiêu kg? Vì sao phải giữ UoM khi tạo process order?

**Câu 4.** Lô NL-39, NL-40 và NL-41 khác nhau ở điều kiện gì tại **20/06/2026**? Lô nào được chọn?

**Câu 5.** Đầu ra SP-A 600 kg, SP-B 300 kg, PP-20 60 kg, hao hụt 40 kg. Cân khối lượng thế nào? Nếu PP-20 thiếu, còn giải thích được bao nhiêu kg?

**Câu 6.** A1 400 kg đạt, A2 200 kg chờ kiểm và B1 300 kg đạt. Tổng **đồng sản phẩm có thể sử dụng** trước khi A2 được duyệt là bao nhiêu? Sau khi A2 đạt?

**Câu 7.** Mẻ có chi phí chung **12.600.000 VND** và phụ phẩm **60 kg × 10.000 VND**. Phần chi phí cho hai đồng sản phẩm là bao nhiêu? Phân bổ theo trọng số **3:1** thế nào?

**Câu 8.** Nếu đổi sang trọng số **2:1** trên một bản sao kiểm thử, tổng cost thay đổi không? SP-A và SP-B lần lượt nhận bao nhiêu?

**Câu 9.** Vì sao nhìn thấy planned costs 9 triệu cho SP-A và 3 triệu cho SP-B trước release chưa thể kết luận FI/CO đã hạch toán đúng?

**Câu 10.** Nếu A2 200 kg bị nhập nhầm vào A1, vì sao không nên đơn giản tạo thêm một phiếu nhập A2 200 kg?

### Đáp án tự đối chiếu

1. **250 kg NL-40** và **750 kg nước**; hoạt chất **250 × 40% = 100 kg**, tổng **1.000 kg**.
2. **80 kg** hoạt chất, thiếu **20 kg**; trường hợp **250 + 800 = 1.050 kg** vượt bồn **50 kg**.
3. **250 kg**; nếu lệch g/kg thì lệnh, reservation, cân và tiêu hao có thể sai hệ số 1.000.
4. **NL-40** được duyệt và còn hạn tới 30/06; **NL-39** hết hạn 19/06, **NL-41** chưa được QM duyệt.
5. **600 + 300 + 60 + 40 = 1.000 kg**; thiếu PP-20 chỉ còn giải thích **940 kg**, thiếu **60 kg**.
6. **700 kg** trước duyệt A2; **900 kg** sau duyệt. Đây là đồng sản phẩm SP-A + SP-B, không gồm phụ phẩm.
7. Phụ phẩm thu hồi **600.000**, còn **12.000.000**; SP-A **9.000.000/600 = 15.000 VND/kg**, SP-B **3.000.000/300 = 10.000 VND/kg**.
8. Tổng vẫn **12.000.000**; A **8.000.000**, B **4.000.000**. Đây là biến thể riêng, không ghi đè phương án 3:1 đã duyệt.
9. Vì **tạo lệnh/plan** chưa phải **GI/GR, confirmation, actual costing hoặc FI/CO journal**. Chỉ xác minh kế hoạch và phương án trước REL.
10. Tạo thêm phiếu mà không đảo sai có thể làm tăng SP-A thành **800 kg** và mất trace batch. Phải **đảo đúng chứng từ sai** và ghi lại **A2 200 kg**, xác minh tổng SP-A **600 kg**.

**Ghi nhớ khi làm SAP Functional:** tạo process order ME-20 là bước **thiết lập kế hoạch có kiểm soát**. Trước release phải chứng minh đúng **CT-02 – ngày 20/06 – NL-40 40% – 250 kg nguyên liệu + 750 kg nước – tổng 1.000 kg**, đồng thời kiểm **SP-A 600, SP-B 300, PP-20 60, hao hụt 40**, trạng thái QM và **chi phí 12,6 triệu trừ phụ phẩm 0,6 triệu, phân bổ 3:1**. Chỉ sau khi gate PASS mới phát hành; những số liệu actual và bút toán liên phân hệ phải được đối chiếu **sau khi sản xuất thật**.
