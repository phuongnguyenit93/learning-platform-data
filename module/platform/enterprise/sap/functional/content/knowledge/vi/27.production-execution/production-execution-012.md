# Truy dòng đơn bán qua lệnh sản xuất theo đơn đến tồn riêng và kiểm tra khi giao nhầm cho đơn khác

## 1. Vấn đề nghiệp vụ: có hàng trong kho nhưng không được giao cho dòng đơn này

Trong quy trình **Make-to-Order (MTO, sản xuất theo đơn bán)**, một nhà máy có thể sản xuất cùng kiểu hàng cho hai dòng đơn nhưng **không được tự ý hoán đổi tồn dành riêng** giữa các dòng. Khi người dùng nhìn thấy 5 bộ thành phẩm trong kho và cần giao gấp 4 bộ cho một dòng khác, câu hỏi không chỉ là “kho có đủ 4 bộ không?” mà còn là:

- 5 bộ đó được sản xuất cho **sales order item** nào?
- Chúng thuộc **sales-order stock/special stock** nào, đang ở plant, storage location, stock type và trạng thái chất lượng nào?
- Lệnh sản xuất nào đã tạo ra hàng và ghi nhận chi phí cho đúng dòng đơn?
- Delivery item đang tham chiếu **dòng đơn bán nào**, và khi post goods issue (PGI) có tiêu thụ đúng tồn riêng của dòng đó không?
- Giá vốn, doanh thu, công nợ và đối tượng nhận chi phí có khớp chính xác với chứng từ thực hiện không?

Đây là bài thuộc chương **Thực hiện sản xuất** của **SAP_FUNCTIONAL**, tập trung cấu hình và kiểm chứng quy trình SAP ở MM, PP, SD, FI/CO và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để phát hiện sai lệch.

Bài sử dụng tình huống thực hành **PRACTICE_CONTEXT_ID=nha-may**, nhánh **“Lắp ráp theo đơn bán”** của ca **NM-06** tại nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Đây là **nhánh độc lập** với lệnh lắp ráp **MO-06**, mẻ phối trộn **ME-20**, lập lịch máy và bảo trì. Không cộng số lượng, giá thành, chi phí hoặc chứng từ của các nhánh đó vào **SO-M6**.

Sau bài học, người học có thể:

1. Truy từ **SO-M6/item 10 hoặc item 20** đến nhu cầu riêng, planned/production order, chứng từ nhập thành phẩm vào tồn riêng, delivery, PGI, billing và FI/CO.
2. Phân biệt **tồn kho tự do**, **tồn theo sales order item** và **tồn theo WBS/dự án**; kiểm tra đúng loại tồn theo cấu hình SAP hiện hành.
3. Xác định tác động của thay đổi BOM/chi phí do khách hàng duyệt thêm linh kiện, giới hạn vật tư và lịch giao chia đợt.
4. Phát hiện và ngăn hành vi **lấy hàng đã dành cho item 20 để giao item 10** khi chưa có quy trình phân bổ lại hợp lệ.
5. Tính, giải thích và đối chiếu doanh thu, giá vốn và lãi gộp **theo từng dòng đơn** ở cuối ngày 24/06 và 25/06.
6. Thiết kế test dương, test âm, audit trail, cách phục hồi sai sót và tiêu chí nghiệm thu end-to-end.

> **Nguyên tắc:** Trong thiết kế MTO dùng **individual sales-order stock**, khóa quản lý không chỉ là *material + plant* mà còn gồm **sales order + item**. Một số lượng tồn của item 20 không tự trở thành lượng available to promise hoặc stock có thể PGI cho item 10, dù hàng được để trong cùng kho vật lý.

## 2. Phân biệt sales order, production order và tồn riêng

| Đối tượng | Vai trò | Khóa/bằng chứng cần truy |
|---|---|---|
| **Sales order** | Yêu cầu bán hàng cho khách, có từng dòng, số lượng, hạn, giá | Sales document **SO-M6**, item **10/20**, customer **KH-M** |
| **Individual requirement** | Nhu cầu phát sinh riêng từ từng dòng bán theo strategy/requirements setup | Sales order/item, material, plant, requirement date/quantity |
| **Planned order** | Đề xuất cung ứng do MRP/PP/DS xác định khi được dùng | Planned-order ID và reference đến nhu cầu SO item |
| **Production order** | Lệnh thực thi sản xuất, nhận vật tư, ghi nhận hoạt động và thành phẩm | **MO-M10**, **MO-M20**, link về đúng SO-M6 item |
| **Sales-order stock** | Thành phẩm đã sản xuất/nhập vào tồn theo nhu cầu riêng, nếu thiết kế sử dụng | Material, plant, stock type, **special stock E** khi áp dụng, **sales order/item** |
| **Delivery/PGI** | Giao và xuất hàng; trừ stock theo item nguồn khi post thành công | Delivery item, sales-order reference, picking, material document |
| **Billing** | Ghi nhận doanh thu, thuế/công nợ nếu cấu hình và thời điểm đáp ứng | Billing item → SO item/delivery, FI document |
| **Cost/valuation object** | Nơi tập hợp chi phí, giá trị tồn, COGS và kết quả theo thiết kế | Production order, sales-order item/cost object, FI/CO documents |

Một dòng đơn bán **không phải** một production order; nhiều cấu hình cho phép một dòng tách nhiều lệnh hoặc nhiều lần GR. Ngược lại, một production order có thể liên quan một nhu cầu cụ thể hoặc không, tùy chiến lược. **Trong tình huống NM-06** đã cho, item 10 gắn với **MO-M10**, item 20 gắn với **MO-M20** và có **hai phần tồn riêng**.

### 2.1. MTO không mặc nhiên giống mọi hình thức tồn theo đơn

| Cách thiết kế | Đặc điểm cần kiểm tra |
|---|---|
| **MTO với sales-order stock** | Stock có thể được quản lý theo sales order/item, thường thông qua **special stock indicator E** trong quy trình phù hợp |
| **MTO với stock có định giá tại sales order** | Giá trị tồn ở stock được định giá theo thiết kế; phải kiểm tra accounting documents, cost estimate, valuation class/price và bút toán PGI |
| **MTO với sales-order stock không định giá** | Vật tư có thể theo dõi quantity theo SO item, nhưng chi phí được tập hợp/settle qua order hoặc sales-order cost object; không giả định tồn FI và COGS đi theo đường giống trường hợp được định giá |
| **Make-to-Stock (MTS)** | Hàng thường được cấp từ stock chung nếu không có ràng buộc đặc biệt; không dùng kết quả kiểm thử MTS để chứng minh cách ly tồn MTO |
| **Project/WBS stock** | Stock có thể quản lý theo WBS, thường dùng special stock **Q** nếu áp dụng; không phải khóa **SO item** của ví dụ này |

**Bài tập chọn mô hình quản lý từng dòng đơn bán và tồn riêng.** Khi triển khai lên SAP, đội Functional phải **ghi rõ strategy group/requirements type/class, account assignment và phương pháp định giá tồn MTO** thực tế; không được chỉ ghi “MTO” rồi mặc định mọi công ty sẽ hạch toán giống nhau.

## 3. Khóa truy vết bắt buộc và quan hệ giữa các phân hệ

Một bản ghi truy xuất không nên chỉ lưu **SO-M6**. Phải giữ đủ **item** vì hai dòng có kế hoạch sản xuất, giá vốn và hạn giao khác nhau.

~~~text
SO-M6 / item 10 → individual requirement item 10
               → MO-M10 → thành phẩm dành cho SO-M6 / 10
               → delivery item tham chiếu SO-M6 / 10
               → PGI stock item 10 → billing item 10 → FI/CO

SO-M6 / item 20 → individual requirement item 20
               → MO-M20 → thành phẩm dành cho SO-M6 / 20
               → delivery item tham chiếu SO-M6 / 20
               → PGI stock item 20 → billing item 20 → FI/CO
~~~

~~~mermaid
flowchart TD
    SO["SO-M6 của KH-M"] --> I10["Sales order item 10: 10 bộ"]
    SO --> I20["Sales order item 20: 5 bộ"]
    I10 --> R10["Nhu cầu riêng item 10"]
    I20 --> R20["Nhu cầu riêng item 20"]
    R10 --> P10["MO-M10 và linh kiện X"]
    R20 --> P20["MO-M20"]
    P10 --> S10["GR → stock riêng SO-M6/10"]
    P20 --> S20["GR → stock riêng SO-M6/20"]
    S10 --> D10["Delivery/PGI item 10: 6 + 4 bộ"]
    S20 --> D20["Delivery/PGI item 20: 5 bộ"]
    D10 --> B10["Billing/COGS item 10"]
    D20 --> B20["Billing/COGS item 20"]
    S20 -. "Không tự dùng 4 bộ này cho item 10" .-> D10
~~~

**Giữ khóa riêng qua từng điểm chuyển:** có thể có document number khác nhau cho planned order, production order, material document, outbound delivery, billing và FI document; chúng liên kết bằng **reference fields và document flow**, chứ không có một số chứng từ duy nhất xuất hiện ở tất cả các phân hệ.

### 3.1. Các chiều cần có trong phiếu đối soát

| Nhóm khóa | Trường cần lưu | Lỗi sẽ bị bỏ sót nếu thiếu |
|---|---|---|
| **Nguồn nhu cầu** | Sales order + **item**, customer, material, quantity, due date | Giao hàng cho đúng khách nhưng sai dòng |
| **Tổ chức** | Company code, plant, storage location, sales area, currency, posting period | Lẫn chứng từ giữa plants hoặc ledgers |
| **Đối tượng cung ứng** | Planned order và production order + reference item, version/BOM | Thành phẩm từ lệnh của item 20 bị tính vào item 10 |
| **Tồn riêng** | Special stock indicator, sales order/item, stock type, batch khi có | Số tổng plant khớp nhưng phân bổ sai |
| **Giao hàng** | Delivery/item, reference SO/item, picking/bin/HU khi có, PGI status | Xuất từ sai stock/đơn mà số lượng tổng vẫn đúng |
| **Kế toán** | Cost object, giá trị GR/GI, billing item, FI/CO docs, currency | Doanh thu đúng nhưng COGS bị gán nhầm item |
| **Thời gian** | Ngày thay đổi yêu cầu, ngày vật tư về, GR/PGI/billing dates, cutoff | Tính sai số sẵn giao ở ngày 24 so với 25 |

## 4. Bộ dữ liệu NM-06: hai dòng của SO-M6

Tình huống **SO-M6** do khách hàng **KH-M** đặt cho nhà máy **NM01**. Giả định dữ liệu đã xác minh của nhánh này: tất cả số tiền là **đồng**, **không thuế**; dùng **sản lượng đạt**, **không có phế** và **không có chênh lệch giá**. Giá vốn mẫu bằng chi phí của số đã giao. **Doanh thu được ghi khi giao và lập hóa đơn cùng ngày** theo quy ước bài tập.

| Dòng SO-M6 | Lệnh sản xuất | Nhu cầu | Đơn giá bán | Chi phí ban đầu/bộ | Chi phí cuối/bộ |
|---|---|---:|---:|---:|---:|
| **10** | **MO-M10** | **10 bộ** | **150.000 đồng** | **90.000 đồng** | **100.000 đồng** |
| **20** | **MO-M20** | **5 bộ** | **140.000 đồng** | **80.000 đồng** | **80.000 đồng** |

Khách hàng đã duyệt **bổ sung một linh kiện X cho mỗi bộ của item 10**, giá **10.000 đồng/X**, giá bán item 10 **không đổi**. Để hoàn thành **10 bộ item 10** cần **10 X**, nhưng ban đầu **chỉ có 6 X**, còn **4 X về ngày 25/06**.

Khách muốn đẩy hạn giao đủ của item 10 từ **26/06 lên 24/06**. Sau khi kiểm tra thiếu linh kiện, hai bên đồng ý giao chia đợt:

- **24/06:** giao **6 bộ item 10**.
- **25/06:** giao nốt **4 bộ item 10** khi bốn linh kiện X đã về.
- **Item 20:** đủ **5 bộ từ ngày 23/06**, giữ tồn riêng cho **SO-M6/20** và **giao hết 5 bộ ngày 25/06**.
- **Test âm:** thử lấy **4 bộ đã dành cho item 20** để hoàn tất item 10 vào ngày **24/06**; thao tác phải bị từ chối trong kịch bản dùng tồn riêng và quy tắc không cho chuyển trái phép.

### 4.1. Những giả định không được tự bổ sung

- Không có **mã company code, material number, storage location, batch hoặc stock valuation strategy cụ thể** trong dữ kiện. Khi vận hành SAP, các trường này phải được thu từ **môi trường kiểm thử** chứ không tự gán như sự thật của NM-06.
- Không khẳng định item 10 và item 20 là **cùng một material**; dù giống về tính chất sản phẩm, chúng vẫn là hai dòng/đối tượng tồn riêng theo đề bài.
- Không tính thêm **VAT, vận chuyển, FX, scrap, chi phí bảo trì** hoặc chi phí từ lệnh MO-06 vào SO-M6.
- Không khẳng định mọi lệnh hoặc tất cả 10 bộ của item 10 đã nhập kho trước 24/06: dữ kiện chỉ cho biết **6 bộ giao được ngày 24** và **4 bộ còn phải sản xuất** tại cuối ngày đó.
- Không dùng cách tính giá vốn tại tài liệu khác để thay **100.000 đồng/bộ cho item 10** hoặc **80.000 đồng/bộ cho item 20** đã được chốt cho bài tập.

## 5. Sự thay đổi yêu cầu và ảnh hưởng riêng tới item 10

### 5.1. Nhu cầu sau khi bổ sung linh kiện X

~~~text
Sales order item 10                        = 10 bộ
X bổ sung cho mỗi bộ                        = 1 X
Tổng X cần                                 = 10 × 1 = 10 X
X sẵn có ban đầu                           = 6 X
X thiếu                                    = 10 − 6 = 4 X
X còn thiếu chỉ đến ngày                   = 25/06/2026
~~~

Nếu không được chấp thuận phương án thay vật tư hoặc sửa thiết kế, item 10 **không đủ điều kiện hoàn tất cả 10 bộ vào ngày 24/06**. Việc khách xin rút hạn từ 26/06 về 24/06 **không làm xuất hiện bốn X còn thiếu**.

Số liệu sau khi hai bên duyệt lịch giao:

| Mốc | X có thể dùng cho item 10 | Bộ có thể hoàn tất từ dữ kiện X | Phương án giao |
|---|---:|---:|---|
| Trước khi 4 X đến | **6 X** | **6 bộ** | Giao 6 bộ ngày 24/06 |
| Khi 4 X đến ngày 25/06 | **10 X tổng cộng**, trong đó 6 đã dùng | Hoàn tất thêm **4 bộ** | Giao 4 bộ còn lại ngày 25/06 |

Đây là **ràng buộc vật tư**; nếu số giờ máy lại là vấn đề ở một ca khác, phải phân tích công suất riêng. **Không trộn bài lập lịch MX-01** của nhánh khác để suy ra nguyên nhân thiếu 4 bộ trong SO-M6.

### 5.2. Cost change theo từng bộ

~~~text
Item 10, chi phí ban đầu mỗi bộ             = 90.000 đồng
Linh kiện X bổ sung mỗi bộ                  = 10.000 đồng
Chi phí cuối mỗi bộ                         = 100.000 đồng

10 bộ × 90.000 (dự toán gốc)                = 900.000 đồng
10 X × 10.000                               = 100.000 đồng
Chi phí cuối toàn item 10                   = 1.000.000 đồng

Lãi gộp item 10 dự toán ban đầu:
10 × (150.000 − 90.000)                     = 600.000 đồng

Lãi gộp item 10 sau thay đổi:
10 × (150.000 − 100.000)                    = 500.000 đồng

Lãi gộp giảm                                = 100.000 đồng
~~~

**Tránh ghi nhận hai lần linh kiện X:** trong quy trình sản xuất, linh kiện có thể được issue vào production order, sau đó đi vào **giá thành thành phẩm/COGS** qua cơ chế định giá hoặc settlement. Nếu giá vốn của 10 bộ đã phản ánh **100.000 đồng/bộ**, **không trừ thêm 100.000 đồng chi phí X** vào lãi gộp sau khi đã tính 1.000.000 đồng cost.

### 5.3. Kiểm tra thay đổi kỹ thuật và dữ liệu chủ

Trong SAP, cần kiểm tra thay đổi X được ghi đúng cách qua **BOM/version/change control**, khả năng áp dụng cho **MO-M10**, số lượng dependent requirements và component availability. Việc bổ sung linh kiện vào một lệnh **đã phát hành** có thể cần quy trình thay đổi được duyệt, cập nhật order components và cost estimate.

Không được tự thay BOM của item 20 chỉ vì item 10 thay đổi, hoặc giả định item 20 cũng cần X. **MO-M20 giữ chi phí 80.000 đồng/bộ** theo dữ kiện.

## 6. Chiến lược MTO và cấu hình cần kiểm chứng trên SAP

### 6.1. Nguồn tạo nhu cầu

Sales order item 10/20 cần tạo nhu cầu phù hợp với thiết kế **individual requirements**, nếu doanh nghiệp yêu cầu sản xuất và stock dành riêng theo từng item. Các điều kiện liên quan thường gồm:

- **Strategy group** trong material master, requirements type và requirements class.
- Quy tắc xác định **individual vs collective requirements** và cách account assignment về sales order/item.
- Sales document **item category**, schedule line category và transfer of requirements.
- Plant, MRP area khi áp dụng, ngày yêu cầu và quy tắc xác định nguồn cung.
- Production version, routing/BOM, kiểm soát component availability và sản lượng nhập kho.

Không suy ra một mã strategy cố định là đúng cho mọi bản SAP. Trong nhiều hệ thống, các strategy thường được gọi bằng số nhưng tính năng cụ thể phụ thuộc cấu hình. Cần lập **mapping thiết kế thực tế → hành vi được kiểm thử** và lưu màn hình/cấu hình.

### 6.2. Sales-order stock và valuation

Trong SAP MM, hàng thành phẩm dành riêng cho sales order thường có thể được biểu diễn bằng **special stock E** cùng khóa **sales order/item**. Tuy nhiên cách nó được **định giá** tùy cấu hình:

| Thiết kế | Kết quả mong đợi khi GR/PGI | Điều cần kiểm chứng |
|---|---|---|
| **Tồn E được định giá** | GR cập nhật stock value theo cơ chế định giá; PGI có thể tạo stock/COGS postings phù hợp | Value per SO item, valuation class, price/control, FI postings và differences |
| **Tồn E không được định giá** | Quantity theo item vẫn được tách; chi phí có thể nằm ở sales-order cost object/production order đến khi settlement/COGS theo thiết kế | Không áp cứng BSX/COGS tại cùng điểm như tồn định giá; đối chiếu CO settlement và tài khoản thực |
| **Không cấu hình tách stock theo SO item** | Có thể quản lý hàng từ stock chung hoặc tách demand theo cách khác | Không lấy nghiệp vụ hàng chung làm bằng chứng kiểm thử yêu cầu “tồn riêng” của NM-06 |

**Số liệu giá vốn 100.000 và 80.000 đồng/bộ là expected business values của NM-06.** Nếu muốn kiểm đúng từng FI line, nhóm thực hiện phải xác định **valuation variant, cost estimate/standard price, settlement profile, sales-order stock valuation và account determination** trong môi trường đang dùng. **Không tự hạch toán vào G/L** để ép ví dụ kế toán trùng ngay khi chưa hiểu luồng giá.

### 6.3. Kiểm tra tập lệnh tại đúng sales order item

| Item | Nguồn nhu cầu | Lệnh sản xuất | Nguồn tồn đích của GR | Delivery được phép |
|---|---|---|---|---|
| **SO-M6/10** | 10 bộ và bổ sung 10 X | **MO-M10** | **Stock riêng của SO-M6/10** | Giao **6 + 4** bộ cho item 10 |
| **SO-M6/20** | 5 bộ theo giá/định mức riêng | **MO-M20** | **Stock riêng của SO-M6/20** | Giao **5** bộ cho item 20 |

Nếu production order **MO-M10** bị gán nhầm account assignment hoặc sales order item thành **20**, việc GR có thể đưa hàng vào **tồn item 20**; nhìn tổng tồn plant sẽ không phát hiện được. Vì vậy phải kiểm tra **order assignment ngay trước khi GR**.

## 7. Document flow: truy từ yêu cầu bán tới nhập kho thành phẩm

### 7.1. Truy item 10

1. Mở **SO-M6 item 10**, xác nhận quantity **10**, đơn giá **150.000 đồng**, lịch giao được chấp thuận **6 bộ ngày 24/06 và 4 bộ ngày 25/06**.
2. Kiểm tra yêu cầu MRP/individual demand gắn **item 10**, không chỉ xem một số tồn tổng plant.
3. Mở **MO-M10** và production-order account assignment: đúng reference **SO-M6/10**.
4. Kiểm tra component X: **10 cần**, **6 có** trước 25/06, **4 đến ngày 25/06**.
5. Trước đợt giao 24/06, chứng minh có **6 bộ đạt đã nhập vào stock riêng item 10** bằng material document/stock view thích hợp. Dữ kiện không cho số chứng từ GR cụ thể, phải lấy từ hệ thống test.
6. Ngày 25/06, xác minh **4 X còn lại đã nhận/cấp đúng**, hoàn tất và nhập **4 bộ còn lại** vào **SO-M6/10** trước khi PGI đợt hai.
7. Đối chiếu GI components, production confirmations, GR FG và đối tượng chi phí để bảo đảm phần X **được tính đúng một lần**.

**Lưu ý:** Một **confirmation** sản xuất không luôn đồng nghĩa thành phẩm đã nhập kho; tự động GR/backflush phụ thuộc cấu hình. Truy đúng **material documents và stock quantity** thay vì kết luận từ mỗi trạng thái confirmation.

### 7.2. Truy item 20

1. Mở **SO-M6 item 20**, quantity **5**, giá bán **140.000 đồng/bộ**.
2. Mở **MO-M20**, kiểm tra reference **SO-M6/20**.
3. Đến ngày **23/06**, đã có **5 bộ thành phẩm đạt** dành riêng cho item 20; giá trị kỳ vọng theo chi phí mẫu **5 × 80.000 = 400.000 đồng**.
4. Ngày **24/06**, 5 bộ này vẫn dành cho **item 20**, không được chuyển sang dòng 10 để đáp ứng thời hạn rút sớm.
5. Ngày **25/06**, giao hết **5 bộ item 20**; kỳ vọng tồn riêng và open delivery quantity của item 20 bằng **0** sau khi PGI/billing đầy đủ.

**Không** lấy chứng từ MO-M20, delivery item 20 hoặc stock SO-M6/20 để giải thích rằng item 10 đã được sản xuất đủ khi vẫn thiếu 4 X. Hai luồng phải được đối chiếu **theo item**, sau đó mới cộng lên toàn SO-M6.

## 8. Tồn theo từng dòng tại các mốc 23, 24 và 25/06

Để tránh suy diễn quá mức từ dữ kiện, phân biệt **số lượng đã sẵn sàng được nêu**, **tồn riêng đã nhập**, **số đã giao** và **số còn phải sản xuất**.

| Mốc nghiệp vụ | SO-M6/item 10 | SO-M6/item 20 | Bằng chứng phải truy |
|---|---|---|---|
| **23/06** | 4 X còn thiếu cho kế hoạch hoàn tất 10 bộ; không có dữ kiện để khẳng định chính xác tồn FG item 10 tại cuối ngày | **5 bộ đã đủ**, dành riêng cho item 20, giá trị mẫu **400.000 đồng** | Requirement, production order, GR vào stock đúng item |
| **24/06 sau giao** | **6 bộ đã PGI**, **4 bộ còn phải sản xuất/giao**; 6 bộ đã giao không còn là stock | **5 bộ tồn riêng** cho item 20, **chưa giao**, giá trị **400.000 đồng** | Delivery/PGI item 10, remaining quantity, stock E item 20 |
| **25/06 sau giao** | **10/10 bộ đã giao** (6 + 4), tồn riêng item 10 **0** | **5/5 bộ đã giao**, tồn riêng item 20 **0** | Hai item delivery/PGI, stock và billing/cost docs |

**Điểm mấu chốt ngày 24/06:** 5 bộ ở item 20 **không được tính** vào stock khả dụng của item 10. Nếu report chỉ hiển thị “5 bộ thành phẩm còn trong plant”, chưa đủ để quyết định giao item 10. Cần drill down theo **special stock → sales order/item → stock type**.

### 8.1. Cân đối quantity theo từng item

Với mỗi item \(i\):

\[
\text{Stock còn dành riêng}_{i}
= \text{Stock đầu}_{i}
+\text{GR hợp lệ}_{i}
-\text{PGI hợp lệ}_{i}
\pm\text{chuyển/điều chỉnh được phép}_{i}.
\]

Trong kịch bản không có stock đầu hoặc giao dịch khác của bài thực hành, sau khi đã nhập đủ sản lượng đạt:

~~~text
Item 10: GR FG cho item 10 = 6 + 4 = 10 bộ
         PGI item 10      = 6 + 4 = 10 bộ
         Stock cuối       = 10 − 10 = 0 bộ

Item 20: GR FG cho item 20 = 5 bộ
         PGI item 20      = 5 bộ
         Stock cuối       = 5 − 5 = 0 bộ

Tổng:    FG đã nhập = 15 bộ; FG đã PGI = 15 bộ
         Stock còn và open delivery quantity = 0 tại cuối 25/06
~~~

Nếu hệ thống test có dữ liệu opening stock hoặc movements ngoài case, phải **lọc chính xác số chứng từ và cutoff của case**; không được ép tổng tồn plant bằng 0 khi các test khác đang dùng chung material.

## 9. Test âm: cố giao 4 bộ của item 20 cho item 10

### 9.1. Điều gì khiến thao tác sai?

Ngày **24/06**, item 10 còn thiếu **4 bộ** chưa thể hoàn tất do **4 X về ngày 25/06**. Item 20 đã có **5 bộ sẵn sàng** trong stock dành riêng. Người vận hành thử chọn **4 bộ từ tồn SO-M6/20** để hoàn tất delivery **SO-M6/10**.

Trong thiết kế test **tồn theo dòng đơn được bảo vệ**, dự kiến hành động này **không được post thành công** như một PGI hợp lệ cho item 10. Hệ thống có thể chặn ở bước **stock determination, picking, warehouse allocation, availability check hoặc PGI**, tùy cấu hình. **Không tự bịa thông báo SAP hoặc điểm chặn cố định** khi chưa chạy hệ thống.

| Kiểm tra | Giá trị đúng | Hành vi thử sai |
|---|---|---|
| Delivery source | **SO-M6/10** | Vẫn đòi giao item 10 |
| Đối tượng stock được chọn | **SO-M6/10** | Cố lấy stock **SO-M6/20** |
| Quantity | Còn cần **4 bộ** item 10 | Lấy **4 trong 5 bộ** item 20 |
| Quyền phân bổ lại | **Không có phê duyệt/transfer hợp lệ** trong dữ kiện | Cố bỏ qua ranh giới tồn riêng |
| Expected result | **Không PGI thành công từ stock item 20 cho item 10** | Thao tác bị từ chối, giữ nguyên stock và chứng từ đã post |

### 9.2. Bằng chứng để chứng minh hệ thống đã chặn đúng

Trước khi thử:

- Chụp stock **SO-M6/20 = 5 bộ** và stock khả dụng cho item 10 trong đúng plant/stock type; ghi rõ special stock/category, không chỉ tổng material.
- Chụp yêu cầu item 10 **còn thiếu 4 bộ**, chứng từ MO-M10 và trạng thái của 4 X.
- Ghi delivery item/source order item, đối tượng stock mà người dùng cố chọn, user/role, timestamp và client.

Sau khi thử:

- Có **message/application log** chứng minh thao tác không được chấp nhận theo business rule.
- **Không có material document PGI hợp lệ tiêu thụ SO-M6/20 cho item 10**.
- **Stock SO-M6/20 vẫn 5 bộ**, không có bút toán FI/CO hoặc document flow sai.
- **Open quantity item 10 vẫn 4 bộ**; không đánh dấu “giao đủ” khi chưa nhận 4 X và sản xuất 4 bộ.

**Một negative test bị SAP chặn đúng là PASS của kiểm soát**, không phải lỗi sản phẩm. Nếu hệ thống cho phép giao nhầm, chưa nên kết luận nó chắc chắn bị lỗi chương trình: phải điều tra **requirements/strategy, special-stock assignment, delivery/picking mapping, stock transfer và authorization/configuration** xem cách ly có được thiết kế/triển khai đúng không.

### 9.3. Nếu thao tác nhầm đã được post thì xử lý ra sao?

Đây là **phương án điều tra**, không phải dữ kiện đã xảy ra trong NM-06:

1. **Dừng các bước downstream** (billing, gửi ASN hoặc xử lý bên ngoài khi thích hợp), khoanh incident theo delivery item và material document.
2. Truy **chứng từ thực tế**: stock nguồn nào bị trừ, document reference có trỏ sang SO-M6/20 không, goods issue đã post, hàng đã rời kho/đến khách chưa.
3. Nếu có thể và được duyệt, dùng **reversal/cancellation theo nghiệp vụ** và trạng thái chứng từ; không xóa trực tiếp material document hoặc FI journal.
4. Phục hồi chính xác stock/valuation của từng **SO item**, kiểm tra mọi accounting/CO impact, HU/batch và delivery status.
5. Nếu hàng đã ra ngoài hoặc billing đã phát hành, áp dụng **return/correction/credit-debit** phù hợp, có owner và audit trail; không giả định reversal kỹ thuật tự hoàn tác giao dịch bên ngoài.
6. Chỉ sau đó giao hàng đúng từ **item 10** khi đã hoàn tất 4 bộ với 4 X đến ngày 25/06.

**Không** tự dùng movement tùy ý để chuyển sales-order stock E giữa item 10 và 20 chỉ nhằm “cho phép PGI”. Chuyển đổi/reassignment có thể tồn tại trong một số cấu hình nhưng phải theo chính sách, lý do nghiệp vụ và phê duyệt; **dữ kiện bài yêu cầu thao tác đổi tồn trái phép bị từ chối**.

## 10. Giao hàng và billing theo đúng item

### 10.1. Ngày 24/06: giao một phần item 10

Theo phương án được **KH-M chấp thuận**, ngày **24/06** giao **6 bộ** item 10 với đơn giá bán **150.000 đồng/bộ**, giá vốn cuối **100.000 đồng/bộ**.

~~~text
SO-M6/item 10: nhu cầu                    = 10 bộ
PGI trong ngày 24/06                      =  6 bộ
Còn phải sản xuất/giao                    =  4 bộ

Doanh thu ngày 24/06 = 6 × 150.000        = 900.000 đồng
COGS ngày 24/06      = 6 × 100.000        = 600.000 đồng
Lãi gộp ngày 24/06   = 900.000 − 600.000  = 300.000 đồng
~~~

Item 20 vẫn có **5 bộ tồn riêng × 80.000 = 400.000 đồng**, **không bị trừ** để xử lý bốn bộ còn thiếu của item 10. Chưa có giao hàng/billing item 20 trong ngày 24/06 theo lịch được cho.

### 10.2. Ngày 25/06: hoàn tất cả hai dòng

Khi **4 X còn thiếu về**, MO-M10 sản xuất/hoàn tất thêm **4 bộ**; các bộ này được nhập đúng tồn riêng item 10 rồi giao **4 bộ**. Cùng ngày đó, item 20 giao **5 bộ** đã sẵn từ 23/06.

| Dòng và phần giao ngày 25/06 | Quantity | Doanh thu | COGS mẫu | Lãi gộp |
|---|---:|---:|---:|---:|
| **Item 10, đợt 2** | **4 bộ** | **600.000** | **400.000** | **200.000** |
| **Item 20, toàn bộ** | **5 bộ** | **700.000** | **400.000** | **300.000** |
| **Tổng phát sinh trong ngày 25/06** | **9 bộ** | **1.300.000** | **800.000** | **500.000** |

Đến **cuối 25/06**, báo cáo **lũy kế từ các giao hàng được mô tả trong case**:

| Dòng SO-M6 | Tổng giao | Doanh thu lũy kế | COGS lũy kế | Lãi gộp lũy kế |
|---|---:|---:|---:|---:|
| **10** | **10 bộ** | **1.500.000 đồng** | **1.000.000 đồng** | **500.000 đồng** |
| **20** | **5 bộ** | **700.000 đồng** | **400.000 đồng** | **300.000 đồng** |
| **SO-M6** | **15 bộ** | **2.200.000 đồng** | **1.400.000 đồng** | **800.000 đồng** |

Kiểm tra chéo:

~~~text
Doanh thu item 10  = 10 × 150.000 = 1.500.000 đồng
COGS item 10       = 10 × 100.000 = 1.000.000 đồng
Gross profit 10    = 1.500.000 − 1.000.000 = 500.000 đồng

Doanh thu item 20  = 5 × 140.000 = 700.000 đồng
COGS item 20       = 5 × 80.000  = 400.000 đồng
Gross profit 20    = 700.000 − 400.000 = 300.000 đồng

Total revenue      = 1.500.000 + 700.000 = 2.200.000 đồng
Total COGS         = 1.000.000 + 400.000 = 1.400.000 đồng
Total gross profit = 500.000 + 300.000   =   800.000 đồng
~~~

**Không cộng chi phí X lần thứ hai** vào COGS đã dùng đơn giá cuối 100.000 đồng/bộ. Không cộng **các bộ chưa hoàn thành** vào tồn thành phẩm item 10 tại cuối ngày 24/06.

### 10.3. Cầu kiểm tra theo ngày

~~~text
Cuối 24/06:
  Item 10: delivered 6/10; open 4; revenue 900.000;
           COGS 600.000; gross profit 300.000
  Item 20: stock riêng 5 bộ, trị giá mẫu 400.000;
           delivered 0/5

Riêng ngày 25/06:
  Item 10: delivered thêm 4; revenue +600.000;
           COGS +400.000; gross profit +200.000
  Item 20: delivered 5; revenue +700.000;
           COGS +400.000; gross profit +300.000

Lũy kế cuối 25/06:
  Delivered 15/15; revenue 2.200.000;
  COGS 1.400.000; gross profit 800.000;
  Tồn riêng item 10 = 0; item 20 = 0;
  Quantity còn phải giao item 10 = 0; item 20 = 0.
~~~

## 11. Điểm FI/CO cần đối chiếu và giới hạn của bút toán minh họa

### 11.1. Bản chất từng luồng giá trị

| Nghiệp vụ | Đối tượng/luồng giá trị | Tại sao phải xem chứng từ |
|---|---|---|
| **Cấp linh kiện X cho MO-M10** | Vật tư giảm, chi phí production order/cost object tăng theo thiết kế | Đảm bảo **10 X tổng cộng**, không có GI trùng hoặc phí X bị tính hai lần |
| **GR thành phẩm MO-M10/MO-M20** | Tăng đúng quantity stock theo SO item, valuation theo cấu hình | GR item 10 không được vào item 20 và ngược lại |
| **PGI item 10 ngày 24 và 25** | Giảm **6 + 4 bộ** đúng tồn riêng của item 10; ghi COGS/CO theo thiết kế | Đảm bảo giá vốn **600.000 + 400.000** khi sử dụng assumption bài |
| **PGI item 20 ngày 25** | Giảm **5 bộ** item 20 | Chi phí item 20 **400.000**, không lẫn vào item 10 |
| **Billing** | Doanh thu item 10 **900.000 + 600.000**, item 20 **700.000** | Revenue và AR theo reference, item, posting date và cấu hình |
| **Settlement/actual costing nếu có** | Kết chuyển chi phí hoặc chênh lệch theo object và kỳ | Không tự giả định mọi variance đã được phân bổ vào COGS |

Trong **một thiết kế có stock E được định giá**, material document GR có thể sinh accounting entries làm tăng inventory có định giá; PGI có thể làm giảm inventory và ghi giá vốn. Trong **thiết kế stock E không được định giá**, **COGS, inventory G/L và settlement** có thể hạch toán khác. Do đó phải đối chiếu đúng **cấu hình thực**, không bắt đầu bằng một bút toán Nợ/Có được tự tạo để khớp bài tập.

### 11.2. Nếu giá 90.000 vẫn hiện trong FI khi giá cuối là 100.000?

Dữ kiện nói **chi phí cuối item 10 là 100.000 đồng/bộ** sau khi thêm X. Điều này **không bảo đảm** material standard price tự động đổi từ 90.000 thành 100.000 tại đúng thời điểm PGI. Nếu SAP hạch toán PGI ban đầu với giá khác và sau đó có price difference, settlement hoặc actual costing:

1. Xác định **cost object và valuation method** của item 10.
2. Truy **GI linh kiện X**, order actual cost và GR thành phẩm.
3. Đối chiếu **PGI, account determination, COGS ban đầu** và các adjustment/settlement hợp lệ.
4. So **giá vốn cuối kỳ được báo cáo** theo cùng phạm vi với **1.000.000 đồng** giả định cho item 10, tránh ghi trực tiếp inventory/COGS để che một thiếu sót cấu hình.

Lợi nhuận giảm **100.000 đồng** là **tác động kinh tế của 10 linh kiện X** trong bài; nó có thể được phản ánh vào báo cáo ở những bước khác nhau theo chính sách kế toán đang dùng.

### 11.3. Không nhầm tổng SO với kết quả từng item

Nếu báo cáo FI/CO cho toàn SO-M6 có doanh thu **2.200.000** và COGS **1.400.000**, đó chỉ là **một lớp nghiệm thu**. Cần thêm:

- **Item 10:** doanh thu **1.500.000**, COGS **1.000.000**, lãi gộp **500.000**.
- **Item 20:** doanh thu **700.000**, COGS **400.000**, lãi gộp **300.000**.
- Cả hai item có **stock cuối 0** và **open delivery 0**, không có document nguồn thuộc item này bị ghi sang item kia.

Một bút toán COGS gán nhầm từ item 10 sang item 20 có thể giữ tổng SO bằng nhau nhưng vẫn là **sai kết quả theo item**; cần kiểm tra accounting assignment/profitability segment hoặc cost object phù hợp.

## 12. Quy trình kiểm chứng trên SAP

Các giao dịch dưới đây là **ví dụ tham khảo ở những hệ thống SAP GUI phù hợp**; tùy S/4HANA release/deployment có thể dùng ứng dụng Fiori hoặc công cụ tương đương. Không suy rằng một t-code hoặc bảng dữ liệu luôn tồn tại/được phép truy cập ở mọi môi trường.

### Bước 1. Xác định đúng hai dòng SO

Tại **VA03** hoặc ứng dụng hiển thị sales order:

- Mở **SO-M6**, phân biệt item **10** và item **20**.
- Ghi **material, plant, quantity, đơn giá, schedule line, requested/confirmed delivery dates**, document flow.
- Kiểm tra yêu cầu thêm **X** và phương án giao **6/4** ngày 24/25 đã được xác nhận.
- Xác định **requirements type/class**, account assignment/sales-order stock strategy theo thiết kế thực.

Không chỉ kiểm tra sales order header vì hai item cùng một khách **KH-M** nhưng khác lệnh, giá vốn và ngày hoàn tất.

### Bước 2. Kiểm tra nhu cầu và lệnh PP

Sử dụng **MD04**, các màn hình demand/supply hoặc ứng dụng planning tương ứng:

- Với item 10, kiểm tra nhu cầu riêng cho **10 bộ** và planned/order references.
- Với item 20, nhu cầu riêng **5 bộ**, không bị net chung một cách trái thiết kế.
- Truy **MO-M10/MO-M20** qua **CO03** hoặc production-order display phù hợp, kiểm tra sales-order item assignment.
- Kiểm tra **component X** ở MO-M10: cần 10, đã có 6, còn 4 đến 25/06; không gán sang MO-M20.

Nếu một planned order không giữ reference item đúng sau chuyển sang production order, cần phân loại **master strategy, requirements transfer, conversion/account assignment hoặc thao tác người dùng** trước khi post GR.

### Bước 3. Xác minh tồn riêng từ goods movements

Trong các hệ thống phù hợp có thể dùng **MMBE**, **MB51**, material-document display và báo cáo tồn riêng theo sales order:

| Khóa lọc | Expected NM-06 |
|---|---|
| **Sales order + item** | SO-M6/**10** hoặc SO-M6/**20**, không gộp |
| **Plant/valuation area** | Theo tổ chức thực tế của NM01 trong môi trường test |
| **Special stock** | **E** nếu chiến lược MTO được cấu hình theo sales-order stock |
| **Stock type** | Chỉ loại tồn thực sự có thể cấp cho giao, không coi QI/blocked là unrestricted |
| **Material document / movement** | GR thành phẩm và PGI phải có reference/account assignment phù hợp |
| **Quantity/value** | Item 20 có 5 bộ/400.000 đồng theo mô hình giá vốn bài vào 24/06; item 10 giao 6 rồi 4 |

**MB51 chỉ cung cấp dấu vết material movements**, không thay thế kiểm tra số dư sales-order stock theo ngày và loại tồn. Nếu dùng EWM/HU, phải kiểm tra cả **warehouse stock assignment, picking task và thông tin SO item** theo quy trình hệ thống; số lượng trong kho EWM và trong MM có thể ở các trạng thái khác nhau trước khi PGI.

### Bước 4. Kiểm tra outbound delivery và PGI

Trong **VL03N** hoặc ứng dụng delivery tương đương, kiểm tra:

- Delivery item tham chiếu đúng **SO-M6/10** hoặc **SO-M6/20**.
- Quantity picking và quantity PGI: **6 + 4** ở item 10; **5** ở item 20.
- Thời điểm thực tế của từng PGI theo ngày 24/25 và document status.
- Stock source phù hợp với **sales-order item**; không mượn stock E của item khác.
- Material document/reversal reference nếu có lỗi; không đếm cùng một GI hai lần.

**Picking confirmed không mặc nhiên là PGI**. Khi bài yêu cầu ghi doanh thu tại ngày giao và billing cùng ngày, phải xác minh **giao/PGI đã post** và **billing đã được lập/ghi sổ** theo quy trình SD được cấu hình.

### Bước 5. Kiểm tra billing, giá vốn và FI/CO

Từ **VF03** hoặc ứng dụng billing tương ứng:

- Billing item 10 đợt 24/06: **6 × 150.000 = 900.000 đồng**.
- Billing item 10 đợt 25/06: **4 × 150.000 = 600.000 đồng**.
- Billing item 20 đợt 25/06: **5 × 140.000 = 700.000 đồng**.
- Truy FI accounting docs và value flows đúng kỳ/company code, theo chính sách không thuế của case.
- Truy production order/cost object, CO reports, PGI COGS và settlement/valuation nếu sử dụng; phân bổ chi phí X đúng **item 10**.

Đừng xác nhận **“giá vốn đúng”** chỉ từ billing document nếu COGS phát sinh ở PGI hoặc kỳ quyết toán khác. Phải dùng **cùng cutoff và phương pháp giá cuối** để đối soát.

### Bước 6. Chạy lại test âm ở bản sao có kiểm soát

Trong QA/UAT, chuẩn bị lại trạng thái **trước PGI ngày 24/06** với item 20 có **5 bộ tồn riêng** và item 10 còn thiếu **4 bộ**. Thử chọn stock item 20 cho delivery item 10, lưu thông báo/trace, xác nhận **không có GI/COGS thực post sai**. Nếu test thất bại bất ngờ, phân loại **configuration vs data vs warehouse/picking vs authorization** và sửa theo change control rồi retest.

## 13. Phân loại nguyên nhân khi chuỗi item không khớp

| Triệu chứng | Giả thuyết chính | Bằng chứng cần xem |
|---|---|---|
| SO item 10 không tạo nhu cầu riêng | Requirements type/class hoặc transfer of requirements không đúng | SD item/schedule line, material strategy, MRP element |
| MO-M10 xuất hiện dưới item 20 | Sai account assignment khi tạo/chuyển production order | Production order header, assignment và MRP reference |
| GR MO-M10 tăng stock của item 20 | Sai sales-order stock key hoặc movement/valuation assignment | GR material doc, sales order/item field, trước/sau stock E |
| MMBE hiển thị tổng stock 5 nhưng item 10 không giao được | 5 bộ nằm ở stock riêng item 20, QI/blocked hoặc đúng plant nhưng sai item | Special stock/item, stock type, storage location |
| Item 10 được báo giao đủ 10 ngay 24/06 | Giao nhầm/override, dữ liệu X hoặc quantity status sai | X availability, MO-M10 status, delivery/PGI docs |
| Đã pick 4 bộ item 20 nhưng PGI không thành công | Picking chưa qua stock validation/PGI, hoặc giao sai ràng buộc | Warehouse task, delivery status, GI document |
| Báo cáo total SO đúng nhưng item 10/20 cost sai | CO object hoặc billing/PGI reference gán sai item | Order cost, FI/CO line, sales-order item/profitability segment |
| COGS item 10 thiếu 100.000 đồng | Linh kiện X chưa vào chi phí cuối hoặc cost adjustment chưa được phân bổ | X goods issue, cost estimate, settlement, COGS update |
| COGS item 10 thừa 100.000 đồng | Chi phí X bị ghi hai lần, ngoài 100.000/bộ đã gồm X | Component GI, cost calculation, duplicate postings |
| Stock E cuối ngày 25 vẫn dương | Có GR dư, PGI thiếu, return/cancellation hoặc lọc sai item | Stock movement bridge, delivery status, GI docs |
| Billing ngày 25 thiếu item 20 | Delivery/PGI, billing block, copy control hoặc chứng từ chưa tạo | Document flow, billing status, invoice items |
| Không có bút toán inventory kỳ vọng | MTO stock **non-valuated** theo thiết kế hoặc posting/report mismatch | Valuation method, FI/CO doc, period/ledger |

**Quy trình điều tra:** khóa **một item**, truy ngược **SO → requirement → order → GR/stock → delivery/PGI → billing → FI/CO**; xác định **chuyển tiếp đầu tiên sai**. Không sửa tay G/L hoặc điều chỉnh stock chung để che lỗi reference.

## 14. Ma trận kiểm thử end-to-end và tiêu chí nghiệm thu

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **MTO-P01** | SO-M6/10 tạo yêu cầu 10 bộ, thêm X theo phê duyệt | MO-M10 liên kết item 10, 10 X cần, 6 sẵn/4 đến 25/06 |
| **MTO-P02** | MO-M20 hoàn tất 5 bộ trước 24/06 | Có 5 bộ stock riêng **SO-M6/20**, giá trị mẫu 400.000 đồng |
| **MTO-P03** | Giao 6 bộ item 10 ngày 24/06 | SO/item đúng, PGI 6, revenue 900.000, COGS 600.000; open 4 |
| **MTO-N01** | Thử giao 4 bộ item 10 bằng stock item 20 ngày 24/06 | **Bị từ chối**, stock item 20 vẫn 5; item 10 còn 4 |
| **MTO-P04** | 4 X về 25/06; sản xuất/nhập 4 bộ item 10 | GR đúng stock SO-M6/10, cost X không trùng |
| **MTO-P05** | PGI 4 bộ còn lại item 10 ngày 25/06 | Total item 10 giao 10, revenue 1.500.000, COGS 1.000.000 |
| **MTO-P06** | Giao 5 bộ item 20 ngày 25/06 | Stock SO-M6/20 về 0, revenue 700.000, COGS 400.000 |
| **MTO-P07** | Đối chiếu SO-M6 cuối 25/06 | Delivered 15/15, revenue 2.200.000, COGS 1.400.000, GP 800.000 |
| **MTO-N02** | Report plant stock total thay thế cho stock E/item | **Không chấp nhận** làm chứng cứ giao item 10 nếu thiếu SO/item breakdown |
| **MTO-N03** | Đề nghị tự chuyển 4 bộ item 20 sang item 10 | Bị kiểm soát/phê duyệt theo policy; không được âm thầm chuyển |
| **MTO-R01** | Retest sau khi sửa account assignment/stock determination | Đúng cả source item, target item, quantity/value và không duplicate |

### 14.1. Phân biệt các trạng thái PASS

- **PASS kỹ thuật:** document được tạo/post như dự kiến.
- **PASS nghiệp vụ:** chứng từ đúng **SO item**, đúng stock type, đúng quantity/date và không vi phạm cách ly.
- **PASS tài chính:** doanh thu/COGS/lãi gộp theo item khớp cùng kỳ và chính sách giá.
- **PASS audit:** có reference chain và bằng chứng rõ ràng, không mất lịch sử reversal hoặc sửa đổi.

Một lần PGI thành công **không đủ điều kiện PASS** nếu hệ thống trừ hàng của item 20 rồi ghi nhận doanh thu item 10.

## 15. Bài thực hành NM-06: truy vết và thử giao nhầm

### Đề bài

Trong **PRACTICE_CONTEXT_ID=nha-may**, nhà máy **NM01** có đơn **SO-M6** của khách **KH-M**. Tình huống **sản xuất theo đơn bán** độc lập với MO-06 và các nhánh khác.

| SO item | Production order | Số bộ cần | Giá bán/bộ | Giá thành ban đầu/bộ | Giá thành cuối/bộ |
|---|---|---:|---:|---:|---:|
| **10** | **MO-M10** | **10** | **150.000 đồng** | **90.000 đồng** | **100.000 đồng** |
| **20** | **MO-M20** | **5** | **140.000 đồng** | **80.000 đồng** | **80.000 đồng** |

Khách đã duyệt **1 linh kiện X 10.000 đồng cho mỗi bộ item 10**, giá bán không đổi. Cần 10 X, ban đầu có 6, **4 X chỉ về ngày 25/06**. Khách đề nghị chuyển hạn giao đủ item 10 từ **26/06 lên 24/06**; hai bên đồng ý **giao 6 bộ item 10 ngày 24/06 và 4 bộ ngày 25/06**. Item 20 đã có **5 bộ trong tồn riêng từ 23/06**, giao hết **ngày 25/06**. Không có phế, thuế hay chênh lệch giá; **ghi doanh thu khi giao và billing cùng ngày**, dùng giá thành cuối cho số đã giao.

**Thử nghiệm lỗi:** ngày 24/06, người dùng cố dùng **4 bộ từ tồn riêng của SO-M6/20** để giao phần còn thiếu của **SO-M6/10**. Kịch bản yêu cầu bị chặn; không có phê duyệt chuyển tồn giữa items.

**Câu hỏi:**

1. Nêu tối thiểu **sáu điểm chứng từ/trường khóa** để truy từ SO-M6 item 10 và item 20 tới lệnh sản xuất, tồn riêng và billing. Vì sao chỉ dùng số SO-M6 là chưa đủ?
2. Tính số lượng **X cần, X thiếu**, sản lượng item 10 có thể hoàn tất trước 25/06 và lý do không thể giao đủ 10 bộ ngày 24/06 trong dữ kiện.
3. Cuối ngày 24/06, item 10 đã giao mấy bộ, còn phải sản xuất/giao mấy bộ, doanh thu và giá vốn là bao nhiêu? Tồn riêng item 20 còn bao nhiêu bộ và trị giá mẫu?
4. Khi cố lấy 4 bộ của item 20 để giao item 10, **expected business behavior** là gì? Cần chứng minh bằng những bằng chứng trước/sau nào?
5. Tính **doanh thu, COGS và lãi gộp** cho item 10, item 20 và toàn SO-M6 đến hết 25/06; tính lãi gộp item 10 giảm bao nhiêu so với dự toán ban đầu.
6. Giải thích hai mô hình **valuated** và **non-valuated sales-order stock** khác nhau thế nào khi đối chiếu FI/CO; điều gì không được tự giả định?
7. Nếu có một PGI sai item đã được post thật, nêu quy trình xử lý an toàn thay vì tạo chứng từ điều chỉnh tùy ý.

<details>
<summary><strong>Đáp án tự đối chiếu — nha-may / SO-M6</strong></summary>

**1.** Các điểm bắt buộc: SO-M6/**item 10 hoặc 20**; individual requirement/strategy; planned order nếu có; **MO-M10/MO-M20** và account assignment về SO item; GR material documents vào đúng sales-order stock; stock type/special stock E/item; outbound delivery item/PGI; billing item; FI/CO cost object. Chỉ SO-M6 không phân biệt hai yêu cầu, hai lệnh và hai tồn riêng.

**2.** Item 10 cần **10 X**, hiện có **6 X**, thiếu **4 X** đến 25/06. Với **1 X/bộ**, 6 X chỉ đáp ứng **6 bộ** trước 25/06. Bốn bộ còn lại không thể hoàn tất theo yêu cầu trước khi X đến; **giao đủ 10 bộ ngày 24/06** không khả thi theo dữ kiện. Thỏa thuận được duyệt là **6 ngày 24 và 4 ngày 25**.

**3.** Hết 24/06: item 10 đã giao **6**, còn **4** bộ phải sản xuất/giao; doanh thu **6×150.000=900.000 đồng**, COGS **6×100.000=600.000 đồng**, lãi gộp **300.000 đồng**. Item 20 giữ **5 bộ** trong stock riêng, giá trị theo chi phí mẫu **5×80.000=400.000 đồng**; chưa giao.

**4.** PGI item 10 **không được phép tiêu thụ stock SO-M6/20** nếu chưa có nghiệp vụ reassignment hợp lệ. Ghi stock item 20 **5 trước/sau**, delivery reference SO-M6/10, cố chọn SO-M6/20, message/trace và **không có material document/COGS sai**; open item 10 vẫn **4**. Trường hợp hệ thống thực tế cho phép, cần đánh giá thiết kế đặc biệt và cấu hình; chưa được tự xem đó là nghiệp vụ hợp lệ theo bài.

**5.** Item 10 cuối 25/06: doanh thu **10×150.000=1.500.000**, COGS **10×100.000=1.000.000**, lãi gộp **500.000 đồng**. Item 20: doanh thu **5×140.000=700.000**, COGS **5×80.000=400.000**, lãi gộp **300.000 đồng**. SO-M6: doanh thu **2.200.000**, COGS **1.400.000**, lãi gộp **800.000 đồng**. Dự toán item 10 ban đầu **10×(150.000−90.000)=600.000 đồng**; sau X còn **500.000**, giảm **100.000 đồng**. Cả hai item có stock còn **0**, open quantity **0** sau các PGI.

**6.** Trong stock E **valuated**, GR/PGI có thể đi qua stock value và FI inventory/COGS theo cấu hình. Trong **non-valuated E**, quantity vẫn theo SO item nhưng chi phí có thể được theo dõi và settle qua order/CO object; không mặc định FI bút toán/giá trị GR giống nhau. Bài cho **giá vốn kinh tế cuối cùng**, không tự quy định chuẩn account/ledger hoặc thời điểm revaluation.

**7.** Dừng downstream, truy document flow và stock nguồn thực bị trừ; kiểm tra hàng đã xuất khỏi kho/đã đến khách chưa; thực hiện **reversal/correction được phê duyệt** nếu hợp lệ, đối chiếu lại special stock cho hai items, FI/CO và billing nếu đã ghi; sau đó mới giao đúng 4 bộ item 10. Không xóa database hoặc nạp bù ảo số lượng để che một lần PGI sai.

</details>

## 16. Checklist nghiệm thu theo từng dòng SO-M6

- [ ] Đã khóa **PRACTICE_CONTEXT_ID=nha-may**, **NM01**, **SO-M6/KH-M**, item **10/20**, tháng **06/2026**, tiền **đồng** và giả định không thuế/phế/chênh giá.
- [ ] Đã xác định **MTO strategy, requirements class, account assignment và valuation method** thực tế; không suy rằng tất cả MTO đều hạch toán giống nhau.
- [ ] **MO-M10** liên kết item **10**, **MO-M20** liên kết item **20**; không lấy stock/lệnh hai items để giải thích lẫn nhau.
- [ ] Dữ liệu thay đổi item 10 có **1 X/bộ**, **10 X tổng**, **6 X sẵn ban đầu**, **4 X đến ngày 25/06**; giá thành cuối **100.000/bộ** đã gồm X.
- [ ] Customer chấp thuận giao item 10 **6 bộ ngày 24/06 + 4 bộ ngày 25/06**, không tự xem hạn đề nghị 24/06 cho đủ 10 bộ đã được thực hiện.
- [ ] Item 20 có **5 bộ tồn riêng từ 23/06**, trị giá mẫu **400.000 đồng**, chỉ giao **25/06**.
- [ ] Stock được truy theo **sales order/item**, special stock và stock type (nếu dùng E), không chỉ tổng plant/material.
- [ ] Test âm ngày 24/06 thử lấy **4 bộ item 20 cho item 10** bị chặn; stock item 20 vẫn **5**, item 10 còn open **4**, không có PGI sai.
- [ ] End of 24/06: item 10 giao **6**, doanh thu **900.000**, COGS **600.000**, lãi gộp **300.000 đồng**.
- [ ] End of 25/06: item 10 giao **10/10**, doanh thu **1.500.000**, COGS **1.000.000**, lãi **500.000**; item 20 giao **5/5**, doanh thu **700.000**, COGS **400.000**, lãi **300.000**.
- [ ] SO-M6 end of 25/06: doanh thu **2.200.000**, COGS **1.400.000**, lãi **800.000 đồng**; tổng delivered **15/15**, stock riêng và open delivery **0**.
- [ ] Có **sales order/item → order assignment → GR/stock → delivery/PGI → billing → FI/CO** kèm số chứng từ thực, posting dates và đối tượng nhận chi phí.
- [ ] Đã tách mô hình stock E **valuated/non-valuated** khi so tài khoản; không ghi COGS hoặc component X lặp.
- [ ] Mọi lỗi giao sai item được xử lý bằng **documented reversal/correction**, kiểm tra impacts tại kho, SD, FI/CO và bên ngoài.
- [ ] Bằng chứng kiểm thử, negative/positive results, owner và sign-off được lưu; không trộn SO-M6 với MO-06, ME-20 hoặc nhánh bảo trì.

**Kết luận nghiệp vụ:** Trong SAP Make-to-Order có tồn theo đơn, một con số tồn kho tổng không đủ chứng minh hàng có thể giao cho đúng dòng đơn. Ca **SO-M6** yêu cầu truy riêng **item 10 → MO-M10 → tồn dành cho item 10 → giao 6+4**, và **item 20 → MO-M20 → tồn riêng 5 → giao 25/06**. Việc lấy **4 bộ item 20** để giao bù item 10 vào ngày 24/06 phải bị chặn khi không có chuyển phân bổ hợp lệ. Đến cuối 25/06, đối chiếu chuẩn là **doanh thu 2.200.000 đồng, giá vốn 1.400.000 đồng, lãi gộp 800.000 đồng, stock riêng và lượng còn phải giao bằng 0**; muốn ký nghiệm thu phải chứng minh cả **chứng từ nguồn, item assignment, material movements, billing và FI/CO** chứ không chỉ số tổng của SO.
