# Phân biệt nhu cầu độc lập, nhu cầu phụ thuộc và chiến lược đáp ứng

## 1. Mục tiêu học tập và vị trí trong quy trình SAP

Trong **hoạch định sản xuất**, câu hỏi đầu tiên không phải “cần chạy MRP vào lúc nào?” mà là **nhu cầu đến từ đâu, có nên dự báo sản phẩm này, và doanh nghiệp đáp ứng nhu cầu bằng tồn kho hay theo đơn khách hàng?** Trả lời sai sẽ dẫn đến dự báo bị tính hai lần, thiếu linh kiện, sản xuất thừa thành phẩm hoặc giao hàng trễ.

Bài học thuộc **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Ở đây, trọng tâm là mối liên hệ giữa **demand management, sales order (SD), BOM, MRP, kế hoạch sản xuất (PP), cung ứng vật tư (MM) và tồn kho**. Các con số trong ví dụ là dữ liệu mô phỏng phục vụ học tập.

Sau bài này, người học cần có khả năng:

1. Xác định một nhu cầu là **độc lập** hay **phụ thuộc**, nhận biết Planned Independent Requirements (PIR), customer requirements, dependent requirements và dependent reservations trong SAP.
2. Phân biệt **make-to-stock (MTS)**, **make-to-order (MTO)**, **assemble-to-order (ATO)** và các cách đáp ứng lai theo điểm tách nhu cầu dự báo với đơn hàng thực tế.
3. Giải thích tác động của planning strategy, **PIR consumption**, BOM explosion và MRP đến lượng, thời điểm và đối tượng được lập kế hoạch.
4. Đọc dữ liệu chủ và danh sách stock/requirements để kiểm chứng một kết quả MRP; xác định khi nào số lượng thiếu do dữ liệu, do cấu hình hoặc do hiểu sai loại nhu cầu.
5. Áp dụng phép đối chiếu định lượng giữa dự báo, đơn khách, nguồn cung thành phẩm và nhu cầu linh kiện, tránh cộng trùng hoặc tính thiếu.

## 2. Hai loại nhu cầu khác nhau ở nguồn gốc

### 2.1. Nhu cầu độc lập (independent demand)

**Nhu cầu độc lập** là nhu cầu đối với một vật tư/sản phẩm **không được tính trực tiếp bằng phép nhân định mức từ nhu cầu của một vật tư cấp trên**. Nó xuất phát từ thị trường, dự báo, kế hoạch bán hàng hoặc đơn đặt hàng của khách. “Độc lập” nói về **nguồn gốc nhu cầu**, không có nghĩa số lượng phải hoàn toàn ngẫu nhiên hay không chịu ràng buộc bởi các đơn hàng khác.

Hai biểu hiện thường gặp:

- **Planned Independent Requirements (PIR):** lượng dự kiến cần cung ứng trong kỳ, do dự báo hoặc kế hoạch S&OP truyền sang demand management; ví dụ tháng 12 dự kiến tiêu thụ 100 máy.
- **Customer requirements:** nhu cầu thực tế phát sinh từ sales order; ví dụ khách đặt 70 máy và muốn nhận vào một ngày xác định. Về nguồn gốc kinh doanh, đây cũng là nhu cầu độc lập, nhưng cách nó **tham gia MRP và tiêu thụ PIR** phụ thuộc planning strategy và requirement type/class.

Không nên mặc định **“độc lập = PIR”** hay **“đơn khách hàng = phụ thuộc”**. Sales order không phải nhu cầu phụ thuộc của thành phẩm chỉ vì nó xuất hiện trong document flow SD.

### 2.2. Nhu cầu phụ thuộc (dependent demand)

**Nhu cầu phụ thuộc** là lượng cần dùng của vật tư hoặc cụm lắp ráp cấp dưới, **được tính từ nhu cầu sản xuất vật tư cấp trên** dựa vào BOM, lượng lệnh, định mức hao hụt và thời điểm cần linh kiện.

Ví dụ: mỗi bộ thành phẩm **FG-01** cần **2** linh kiện **COMP-A** và **1** linh kiện **COMP-B**. Khi hệ thống tạo một planned order sản xuất **60 FG-01**, phép nổ BOM có thể phát sinh nhu cầu phụ thuộc **120 COMP-A** và **60 COMP-B**, trước khi xét tồn kho hoặc các nguồn cung của chính hai linh kiện.

Trong SAP PP, khi còn ở **planned order**, các nhu cầu thành phần thường hiển thị là *dependent requirements*. Khi planned order được chuyển thành **production order**, nhu cầu linh kiện có thể được quản lý dưới dạng **reservations/dependent reservations** gắn với lệnh, tùy tiến trình và cấu hình. Điểm mấu chốt: nhu cầu này phản ánh **cần linh kiện để sản xuất**; nó chưa đồng nghĩa đã mua, đã nhập kho hay đã xuất dùng.

### 2.3. Bảng phân biệt để đọc chứng từ

| Tiêu chí | Nhu cầu độc lập | Nhu cầu phụ thuộc |
| --- | --- | --- |
| Tại sao phát sinh? | Dự báo/thị trường hoặc khách đặt hàng | Kế hoạch/lệnh sản xuất vật tư cấp trên và cấu trúc BOM |
| Vật tư điển hình | Thành phẩm bán ra; cũng có thể là bán thành phẩm bán trực tiếp | Bán thành phẩm, linh kiện, nguyên vật liệu dùng trong sản xuất |
| Dữ liệu SAP thường gặp | PIR; sales order/customer requirement | Dependent requirement từ planned order; reservation khi chuyển sang production order |
| Người chịu trách nhiệm chủ yếu | S&OP, sales planning, demand planner | PP/MRP, kỹ thuật BOM, cung ứng/kho |
| Cách tính lượng | Forecast, kế hoạch bán hoặc số khách đặt | Lượng cấp trên × định mức BOM, có xét đơn vị, yield/scrap khi áp dụng |
| Thời điểm cần | Ngày/kỳ PIR hoặc yêu cầu giao hàng | Ngày cần cho công đoạn/lệnh cấp trên, sau tính tiến độ |
| Rủi ro thường gặp | PIR bị đếm trùng với sales order, forecast sai kỳ | BOM sai phiên bản, hệ số, ngày hiệu lực, hao hụt hoặc thiếu lead time |

Một vật tư **không bị gắn nhãn vĩnh viễn** là “độc lập” hay “phụ thuộc”: ví dụ COMP-A vừa được bán như phụ tùng cho khách (nhu cầu độc lập), vừa được sử dụng để lắp FG-01 (nhu cầu phụ thuộc). MRP phải tính **tổng nhu cầu hợp lệ** của vật tư sau khi phân đoạn và đối chiếu đúng các nguồn cung.

## 3. Đường đi từ nhu cầu đến đề xuất cung ứng

```mermaid
flowchart TD
    A["Dự báo / S&OP"] --> B["PIR theo vật tư, plant và kỳ"]
    C["Sales order khách hàng"] --> D["Customer requirements"]
    B --> E{"Planning strategy:<br/>có consumption không?"}
    D --> E
    E --> F["Nhu cầu thành phẩm đưa vào MRP<br/>theo quy tắc chiến lược"]
    F --> G["Net requirements planning<br/>tồn kho, nguồn cung, safety stock"]
    G --> H["Planned order / purchase requisition<br/>đề xuất đủ lượng và thời điểm"]
    H --> I["BOM explosion nếu sản xuất nội bộ"]
    I --> J["Dependent requirements<br/>cho linh kiện / bán thành phẩm"]
    J --> K["MRP cấp dưới và đề xuất mua/sản xuất"]
    H --> L["Chuyển lệnh / thực hiện sản xuất"]
    L --> M["Reservations, xác nhận, nhập kho<br/>và xuất linh kiện"]
```

Sơ đồ là mô hình giải thích, không khẳng định sales order luôn tiêu thụ PIR. **Chiến lược hoạch định** quyết định nhu cầu nào tham gia MRP, nhu cầu nào có thể tiêu thụ/giảm PIR, có lập kế hoạch lắp ráp cuối từ dự báo không, và nhu cầu được gom ở tồn kho chung hay theo từng đơn khách.

Phân biệt ba phép biến đổi:

1. **PIR consumption (tiêu thụ dự báo):** ghép nhu cầu thực tế của sales order vào một phần PIR theo thời gian và quy tắc của strategy. Đây là **đối chiếu hai nguồn nhu cầu độc lập**, không phải trừ tồn kho và không phải nổ BOM.
2. **Net requirements calculation (tính nhu cầu ròng):** sau khi đã xác định nhu cầu MRP hữu hiệu, đối chiếu với tồn kho, nguồn cung được tính, safety stock và các quy tắc lot sizing để xác định lượng còn phải mua/sản xuất.
3. **BOM explosion (nổ định mức):** khi có nhu cầu sản xuất ở cấp trên, tính lượng linh kiện/bán thành phẩm cần dùng. Nhu cầu phụ thuộc mới tiếp tục được MRP đối chiếu với tồn kho/nguồn cung của **từng linh kiện**.

Do đó **100 thành phẩm được dự báo** không đồng nghĩa lập tức có một production order 100 chiếc; và **200 linh kiện theo BOM** không đồng nghĩa phải mua mới 200 chiếc.

## 4. Chiến lược đáp ứng nhu cầu: MTS, MTO, ATO và biến thể

Cần tách hai lớp khái niệm:

- **Mô hình kinh doanh/điểm tách đơn hàng:** sản xuất trước để có hàng bán (MTS), chỉ sản xuất sau đơn khách (MTO), chuẩn bị module trước rồi lắp khi có đơn (ATO), hoặc thiết kế kỹ thuật theo dự án/đơn riêng (ETO).
- **Planning strategy trong SAP:** tập quy tắc kỹ thuật về PIR, customer requirement, consumption, planning và tồn kho. Strategy được xác định qua dữ liệu master/cấu hình; một mô hình kinh doanh có thể được triển khai bằng nhiều chiến lược và quy trình tùy doanh nghiệp.

### 4.1. So sánh các hướng đáp ứng

| Hướng đáp ứng | Dự báo trước điều gì? | Khi có đơn khách | Điểm mạnh | Rủi ro/đánh đổi |
| --- | --- | --- | --- | --- |
| **MTS – make-to-stock** | Thành phẩm để trữ kho, thường dựa PIR | Xác nhận và giao từ tồn kho khả dụng; bổ sung kho theo kế hoạch | Giao nhanh, ổn định cho hàng tiêu chuẩn | Hàng tồn, lỗi thời, dự báo lệch |
| **MTO – make-to-order** | Thường không cần PIR thành phẩm cho cùng luồng đơn; có thể hoạch định năng lực/vật tư chung | Phát sinh nhu cầu/lệnh gắn với sales order | Giảm thành phẩm tồn, dễ theo yêu cầu riêng | Lead time giao dài; biến động năng lực |
| **ATO – assemble-to-order** | Linh kiện hoặc module chuẩn/khả năng lắp ráp | Lắp cấu hình cuối theo đơn khi linh kiện sẵn có | Cân bằng tốc độ và đa dạng cấu hình | Thiếu một linh kiện có thể chậm toàn bộ đơn |
| **ETO – engineer-to-order** | Năng lực thiết kế và tài nguyên dự án; vật tư dài hạn có thể dự trữ | Thiết kế/BOM/route có thể phát triển theo từng hợp đồng | Hỗ trợ sản phẩm tùy biến cao | Rủi ro thay đổi thiết kế, giá thành, tiến độ |

**ATO và ETO là cách tổ chức nghiệp vụ**, không đồng nhất với một mã planning strategy duy nhất. Khi tư vấn SAP, phải xác định rõ thành phẩm, module, linh kiện và từng plant đang hoạch định theo cách nào.

### 4.2. Một số planning strategy SAP thường gặp

| Strategy chuẩn thường gặp | Ý tưởng chính | Nhu cầu dự báo và đơn khách | Tình huống phù hợp |
| --- | --- | --- | --- |
| **10 – Make-to-stock production / net requirements planning** | Sản xuất để bổ sung kho từ nhu cầu kế hoạch | PIR định hướng lập kế hoạch; sales order không nhất thiết tiêu thụ PIR ngay khi nhận đơn như strategy 40; việc giảm PIR thường gắn với xuất hàng/giảm kế hoạch theo cấu hình | Sản phẩm ổn định, dự báo là nguồn hoạch định chính |
| **40 – Planning with final assembly** | Dự báo đủ thành phẩm trước, giao theo đơn phát sinh | Sales order có thể **consume PIR** theo quy tắc/khung thời gian; MRP lập kế hoạch từ nhu cầu còn hiệu lực | MTS có đơn bán thực tế thay thế dự báo, tránh cộng trùng |
| **20 – Make-to-order production** | Lập kế hoạch sản xuất theo từng đơn khách | Customer requirement dẫn dắt MRP, thường phân đoạn theo sales order; không lập theo PIR thành phẩm theo cách MTS thông thường | Hàng riêng cho khách, ít trữ thành phẩm chung |
| **50 – Planning without final assembly** | Dự báo tạo điều kiện chuẩn bị cấp dưới, lắp ráp cuối đợi đơn | PIR dùng để chuẩn bị thành phần theo quy tắc strategy; final assembly thường được kích hoạt bởi sales order | Hàng cấu hình/lắp theo đơn, linh kiện có lead time dài |

**Lưu ý triển khai:** đây là diễn giải các strategy thường gặp trong SAP PP; tên, requirement type/class, cách consumption và stock segment phải kiểm tra trong cấu hình của **phiên bản và plant thực tế**. Strategy 40 cũng là một dạng sản xuất cho tồn kho; không được suy rằng “MTS chỉ có strategy 10” hoặc “MTO chỉ có strategy 20”. Có thể tồn tại planning strategy riêng của dự án hoặc mixed/hybrid planning.

### 4.3. Hai cách lập kế hoạch cùng một sản phẩm

Giả sử một sản phẩm tiêu chuẩn có nhu cầu bán tương đối đều. Khi doanh nghiệp chủ động trữ thành phẩm để giao trong ngày, **MTS** hợp lý; một strategy có consumption như **40** giúp điều hòa forecast và sales orders.

Nếu sản phẩm có màu, thông số hoặc đơn giá riêng cho từng khách và không muốn tồn kho thành phẩm, **MTO** có thể phù hợp. Sales order thường tạo demand segment riêng; hệ thống theo dõi nhu cầu, nguồn cung và tồn kho liên quan riêng cho đơn khi thiết kế sử dụng individual customer stock (ví dụ special stock **E**). **Không tự lấy tồn kho unrestricted-use chung để bù** cho nhu cầu MTO nếu cấu hình đang quản lý stock theo đơn. Ngược lại, vật tư cấp dưới có thể được hoạch định chung hoặc riêng tùy thiết lập individual/collective requirements.

Nếu sản phẩm có nhiều biến thể nhưng dùng chung 80% linh kiện, nên cân nhắc **ATO/hoạch định không có lắp ráp cuối**: dự báo linh kiện/module chung và chờ đơn khách chốt cấu hình cuối. Khi đó cần xem lead time linh kiện và điểm decoupling, thay vì cố dự báo chính xác từng SKU cấu hình cuối.

## 5. Dữ liệu và cấu hình quyết định kết quả trên SAP

Planning strategy chỉ là một phần. Kết quả MRP phụ thuộc các dữ liệu chủ và quy tắc sau:

| Thành phần cần kiểm | Ý nghĩa khi triển khai/điều tra | Rủi ro nếu sai |
| --- | --- | --- |
| **Material master, plant, MRP area** | MRP type (ví dụ PD), MRP controller, lot size, safety stock, procurement type, thời gian sản xuất/mua, nguồn cung | Không lập kế hoạch, sai lượng hoặc sai ngày |
| **Strategy group / requirements** | Thường được khai báo trong MRP 3 hoặc cấu hình tương ứng; liên kết requirement type/class của PIR và customer order | SO không consume PIR như mong muốn, sai phân đoạn MTS/MTO |
| **Consumption mode, backward/forward periods** | Quy tắc sales order được ghép vào PIR ở ngày/kỳ nào | PIR và SO cùng tồn tại dù đáng lẽ ghép; hoặc ghép ngoài kỳ dự kiến |
| **PIR version, ngày và plant** | Số forecast thực sự active/được tính trong MRP | Không thấy forecast hoặc tính nhầm forecast nhiều kỳ |
| **BOM: thành phần, số lượng cơ sở, UoM, scrap, valid-from, alternative** | Tính dependent requirement đúng loại và lượng | Nổ sai linh kiện/định mức, thiếu thành phần |
| **Production version, routing/recipe, work center, lead time** | Chọn phương án sản xuất, tính lịch và năng lực phù hợp | Đề xuất quá muộn, sai ngày cần linh kiện hoặc chưa khả thi |
| **Individual/collective requirements, special stock** | Tách hay gom nhu cầu và nguồn cung ở cấp dưới, nhất là MTO | Tồn kho có nhưng không bù được do nằm sai segment |
| **Tồn kho và nguồn cung được tính** | On-hand, open PO/PR, planned orders, production orders, lịch receipt, chất lượng và trạng thái khả dụng | Nhìn tổng kho tưởng đủ nhưng không đủ vào ngày cần hoặc không thuộc segment |
| **MRP run parameters / planning file** | Phạm vi chạy, ngày hoạch định, dữ liệu thay đổi, loại proposal | Kết quả cũ hoặc thiếu vật tư, cần chạy lại MRP đúng phạm vi |

**Công cụ thực hành thường gặp** (tùy ECC/S/4HANA, phân quyền và ứng dụng được triển khai):

- **MD61/MD62/MD63:** tạo/sửa/xem PIR; kiểm tra vật tư, plant, version và kỳ hoạch định.
- **MD04:** xem danh sách stock/requirements hiện tại; nhận biết PIR, sales requirements, planned orders, production orders, dependent requirements/reservations, receipts và thời điểm của chúng. Đây là nơi quan trọng để truy vết quan hệ.
- **MD05:** xem MRP list dạng kết quả lần chạy nếu hệ thống/quy trình có sử dụng; tránh nhầm ảnh chụp MRP list với số liệu hiện thời trên MD04.
- **MD01N / ứng dụng MRP Live**, hoặc giao dịch classic MRP như **MD02** ở môi trường phù hợp: chạy/tái lập kế hoạch theo dữ liệu đã kiểm tra.
- **MM03, CS03, MD13, CO03** hoặc ứng dụng Fiori tương ứng: lần lượt kiểm material master, BOM, planned order và production order.

Các giao dịch trên chỉ là **đường tra cứu gợi ý**; thao tác cập nhật/chạy MRP trên môi trường thật cần đúng quyền và quy trình vận hành. Giao diện, tên nhãn phần tử và phạm vi của MRP Live có thể khác classic MRP, đặc biệt khi đọc dữ liệu thời gian thực và các phân hệ mở rộng.

## 6. Ví dụ xuyên suốt: forecast, sales order và BOM được nối thế nào?

### 6.1. Giả định và dữ kiện

Một plant hoạch định sản phẩm **FG-100** trong một kỳ. Đơn vị tính đều là **chiếc**. Doanh nghiệp sử dụng kiểu lập kế hoạch **tương tự strategy 40**: sales order hợp lệ **tiêu thụ PIR trong cùng cửa sổ consumption**. Không có scrap, safety stock, nhu cầu bổ sung khác hoặc thay đổi định mức; lot size là *lot-for-lot*; nguồn cung và tồn kho được giả định đến **trước ngày cần**.

| Dữ liệu thành phẩm FG-100 | Số lượng (chiếc) |
| --- | ---: |
| PIR còn hiệu lực của kỳ trước consumption | 100 |
| Sales order hợp lệ cần giao trong cửa sổ consumption | 70 |
| Tồn kho thành phẩm khả dụng cho đúng plant/segment | 15 |
| Nguồn cung thành phẩm đã được xác nhận và đến đúng hạn | 25 |

BOM có hiệu lực cho **1 FG-100**:

| Thành phần | Định mức | Tồn kho khả dụng | Nguồn cung thành phần đến đúng hạn |
| --- | ---: | ---: | ---: |
| **COMP-A** | 2 chiếc / FG-100 | 20 | 30 |
| **COMP-B** | 1 chiếc / FG-100 | 10 | 0 |

### 6.2. Bước 1 — Consumption: không cộng trùng 100 và 70

Nếu sales order **70** tiêu thụ được PIR **100** cùng kỳ, phần PIR còn chưa tiêu thụ là **30**. Tổng nhu cầu thành phẩm hữu hiệu trong mô hình đơn giản:

**70 customer requirements + 30 PIR còn lại = 100 FG-100**, **không phải 170**.

Từ góc độ người hoạch định, số đặt thực tế thay thế một phần dự báo đã có. SAP vẫn có thể hiển thị cả dòng customer requirement và PIR phần còn lại trong MD04; cách hiển thị, logic phân đoạn và thời điểm cần phụ thuộc cấu hình consumption.

Hai trường hợp đối chứng:

- Nếu sales order trong cửa sổ là **120** và PIR là **100**, phần vượt dự báo **20** vẫn phải được đáp ứng: tổng nhu cầu thông thường là **120**, trong các giả định đã nêu.
- Nếu sales order **70** nằm **ngoài** khoảng cho phép consume PIR, không được tự lấy 70 trừ PIR 100. Trong kỳ/horizon đang xét, hai yêu cầu có thể còn đồng thời; phải đọc lại ngày và consumption parameters trước khi tính tổng.

**Consumption giảm nhu cầu dự báo còn lại; nó không tự tạo tồn kho hay chứng từ nhập hàng.**

### 6.3. Bước 2 — Tính nhu cầu ròng thành phẩm

Tổng nhu cầu hữu hiệu **100** trừ tồn kho khả dụng **15** và receipt đúng hạn **25**, còn **60 FG-100** phải được bổ sung.

```text
PIR ban đầu                              100
Sales order consume PIR                  -70
PIR còn lại                               30
Nhu cầu MRP hữu hiệu = SO 70 + PIR 30    100
Tồn kho FG sử dụng được                  -15
Nguồn cung FG đến đúng hạn               -25
Nhu cầu mới cần đáp ứng                   60
```

Nếu sản xuất nội bộ, MRP có thể đề xuất **planned order 60** theo lot-for-lot trong ví dụ. Trong thực tế, kết quả còn bị ảnh hưởng bởi lot-size rounding, thời điểm của từng receipt/demand, planned time fence, firming, scrap, safety stock và các quy tắc khác. **Không chạy phép trừ tổng theo tháng để thay việc kiểm tra thiếu hụt theo ngày**.

### 6.4. Bước 3 — Nổ BOM từ lượng thực sự cần sản xuất mới

Planned order mới **60 FG-100** tạo nhu cầu phụ thuộc:

- **COMP-A: 60 × 2 = 120 chiếc.**
- **COMP-B: 60 × 1 = 60 chiếc.**

Sau đó MRP riêng cho linh kiện tính nhu cầu ròng:

| Linh kiện | Dependent requirements từ planned order mới | Tồn kho | Receipt | Thiếu cần đề xuất bổ sung |
| --- | ---: | ---: | ---: | ---: |
| COMP-A | 120 | 20 | 30 | **70** |
| COMP-B | 60 | 10 | 0 | **50** |

Đây là phép tính minh họa theo **phạm vi planned order mới 60 chiếc**. Nếu receipt FG **25** đến từ một production order đã tồn tại, production order đó có thể **đã tạo reservations/nhu cầu linh kiện riêng**. Phải xem chúng trong MD04 của từng thành phần; không gộp nhu cầu từ tất cả lệnh rồi lại nhân thêm 100 FG theo BOM. Trong dữ liệu thật, có thể còn nhu cầu độc lập của COMP-A nếu được bán như phụ tùng.

### 6.5. Bước 4 — Đổi chiến lược thì kết quả có thể đổi

Giả sử thay vì MTS/strategy 40, doanh nghiệp nhận **sales order 70 FG-100 theo MTO**, không dùng PIR 100 của ví dụ MTS để lập thành phẩm, và yêu cầu/nguồn cung được quản lý **theo segment của sales order**. Khi đó nhu cầu đặt hàng riêng **70** có thể tạo đề xuất sản xuất **70**, dù tồn kho unrestricted-use chung của plant là **15** và receipt chung là **25**, vì chúng không mặc nhiên thuộc cùng segment. BOM mới có thể cần **140 COMP-A** và **70 COMP-B**, trước khi xét liệu linh kiện được hoạch định chung hay riêng và những nguồn cung có thể dùng.

Vậy cùng mã sản phẩm và cùng số khách đặt **70**, lượng planned order có thể khác nhau vì **strategy + demand segment + nguồn cung khả dụng**. Không được đổi strategy để “làm đẹp” con số MRP mà không xác minh mục tiêu tồn kho, lead time và quy tắc cấp phát theo đơn.

## 7. Cách lần từ kết quả MRP về nguyên nhân

Khi doanh nghiệp báo “MRP tạo quá nhiều planned orders” hoặc “thiếu linh kiện dù có dự báo”, điều tra theo thứ tự:

1. **Chọn đúng vật tư, plant, MRP area và kỳ:** đối chiếu PIR active, version, material master và ngày nhu cầu; tránh so báo cáo nhiều plant như cùng một kho.
2. **Tìm nhu cầu độc lập:** xem PIR và các sales order/customer requirements còn hiệu lực; đọc ngày, quantity, requirement type và segment.
3. **Kiểm tra strategy và consumption:** nếu forecast 100 + SO 70 đang thành 170, xác minh SO có được phép consume PIR không, có cùng consumption window không, hay đó là hành vi có chủ đích theo strategy đã chọn.
4. **Đọc net requirements trên MD04:** xác minh tồn kho khả dụng đúng loại và các receipt đến **trước thời điểm cần**; phân biệt planned order chưa firm với production order và PO đã xác nhận.
5. **Xem planned/production orders và BOM explosion:** kiểm tra quantity, ngày, production version/BOM alternative và thành phần theo mỗi lệnh.
6. **Vào từng component:** kiểm tra nhu cầu phụ thuộc, reservation, tồn kho/PO theo thời gian; rà soát cả nhu cầu linh kiện từ đơn khác và nhu cầu độc lập bán phụ tùng.
7. **Đối chiếu tác động các phân hệ:** kế hoạch PP → purchase requisition/PO bên MM, tiến độ sản xuất, goods movements và xác nhận giao hàng bên SD/logistics. Trạng thái “đủ lượng trên giấy” chưa chứng minh khả thi về năng lực hoặc thời điểm.

### Các dấu hiệu sai lệch thường gặp

| Hiện tượng | Cần kiểm trước | Diễn giải có thể có |
| --- | --- | --- |
| PIR 100, SO 70, kết quả như 170 | Strategy group, requirement type, consumption window và ngày | SO không consume PIR; forecast không đúng version/kỳ; hoặc strategy cố ý lập theo hai nguồn |
| Không có planned order dù có dự báo | MRP type, PIR active, material/plant, stock/receipt | Nhu cầu không vào MRP, nguồn cung đã đủ, chưa chạy đúng phạm vi hoặc dữ liệu MRP chưa cập nhật |
| Planned order thành phẩm đúng, component thiếu nhiều | BOM version, quantity/UoM, scrap, ngày hiệu lực | Nổ BOM sai, đổi định mức, nhiều requirement khác, receipt linh kiện đến muộn |
| BOM có thành phần nhưng MD04 không thấy DepReq như kỳ vọng | Planned order, BOM selection, procurement/phantom/special logic | Chưa nổ BOM, dùng BOM/production version khác, cách hoạch định đặc biệt |
| Tồn kho FG có nhưng MTO vẫn tạo planned order | Sales order segment, stock E, individual/collective settings | Tồn kho chung không được tính cho nhu cầu theo đơn |
| Một SO tạo nhiều đề xuất | Schedule lines, partial supply, lot sizing, ngày thiếu | Tách đề xuất hợp lệ theo hạn/lot; cũng có thể do dữ liệu nguồn bị trùng |
| Linh kiện bị tính “x2” sau khi chuyển lệnh | Planned order, production order, dependent requirements và reservations | Double count cùng nhu cầu trước/sau conversion, hoặc báo cáo join trùng chứng từ |
| Cùng quantity nhưng giao trễ | Lead time, calendar, capacity, ATP, ngày receipt | Net quantity đủ nhưng không sẵn sàng đúng ngày khách cần |

**Nguyên tắc kiểm chứng:** trạng thái nguồn nhu cầu, stock/requirements list và loại nguồn cung phải nhất quán. Kết quả chỉ có thể được kết luận là thiếu/thừa khi đối chiếu **cùng vật tư, plant/segment, unit of measure và mốc thời gian**.

## 8. Những ngộ nhận cần loại bỏ

**“Independent demand luôn là dự báo.”** Sai: sales order của khách cũng là nhu cầu độc lập theo nguồn gốc; nó là nhu cầu thực tế chứ không phải con số forecast.

**“100 PIR + 70 sales order thì phải sản xuất 170.”** Không thể kết luận khi chưa biết planning strategy, consumption window và nguồn cung. Với strategy 40 và SO tiêu thụ hoàn toàn 70 PIR, nhu cầu hữu hiệu là 100.

**“BOM 2 A/FG, forecast 100 FG nên phải đặt mua 200 A.”** Đó chỉ là lượng lý thuyết cho 100 FG nếu tất cả đều cần sản xuất mới. MRP có thể chỉ đề xuất 60 FG sau netting, rồi tính DepReq 120 A từ planned order mới; còn phải trừ nguồn cung/tồn kho A và cộng các nhu cầu A khác.

**“MTO không thể dùng chung linh kiện.”** Không chính xác: thành phẩm thường gắn với sales order nhưng vật tư cấp dưới có thể hoạch định theo nhu cầu chung nếu cấu hình cho phép.

**“Có stock trên tổng kho nghĩa là đủ MRP.”** Không chắc: tồn kho có thể ở plant/MRP area/segment khác, chưa được phép dùng, hoặc receipt đến sau ngày cần. Với MTO, cần đặc biệt kiểm special stock theo sales order.

**“MRP tạo planned order tức đã đảm bảo giao hàng.”** Planned order là đề xuất kế hoạch; còn phải xét procurement, capacity, conversion, material availability, production execution và ATP/confirmation cho khách hàng.

**“Thấy số liệu thiếu thì sửa thủ công planned order.”** Chỉ nên sửa theo quy trình được phép sau khi xác định nguồn gốc: strategy, PIR, BOM, nhu cầu sales order, stock, receipt hoặc thời gian. Sửa lượng đề xuất đơn lẻ có thể che sai lệch và tái xuất hiện ở lần MRP sau.

## 9. Bài tập thực hành và đáp án tự đối chiếu

**Đề bài giả định:** Một plant dùng cơ chế tương tự **strategy 40**, với PIR **80** thành phẩm **FG-X** trong một kỳ. Sales order **55** FG-X nằm trong cửa sổ consumption và được phép consume PIR. Tồn kho FG-X khả dụng **8**, receipt FG-X đến đúng hạn **12**, không có nguồn nhu cầu/cung khác; safety stock và scrap bằng 0; lot-for-lot; tất cả nguồn cung tới trước ngày cần.

BOM: **1 FG-X cần 3 COMP-C và 1 COMP-D**. Ở thời điểm cần cho planned order mới, COMP-C có tồn kho **30** và receipt chắc chắn **40**; COMP-D có tồn kho **5**, không có receipt. Bỏ qua các dependent reservations của lệnh thành phẩm khác; mọi lượng đều tính theo **chiếc**.

Hãy tính và giải thích:

1. PIR còn lại sau consumption là bao nhiêu? Tổng nhu cầu FG-X hữu hiệu có phải **135** không?
2. MRP cần đề xuất bổ sung bao nhiêu FG-X nếu tính ròng theo các giả định?
3. Nhu cầu phụ thuộc COMP-C và COMP-D từ planned order mới là bao nhiêu? MRP linh kiện còn thiếu bao nhiêu?
4. Nếu sales order được tăng lên **90** trong cùng cửa sổ và các dữ kiện khác giữ nguyên, tổng nhu cầu FG-X và lượng mới cần bổ sung thay đổi thế nào?
5. Nếu chuyển sang MTO theo sales order, tại sao không được mặc định lấy tồn kho FG-X chung **8** để bù cho demand segment của khách?

### Đáp án tự đối chiếu

1. PIR còn lại = **80 − 55 = 25**; nhu cầu hữu hiệu = **55 SO + 25 PIR = 80**, không phải 135.
2. Planned order đề xuất thêm = **80 − 8 − 12 = 60 FG-X**.
3. DepReq từ **60 FG-X**: COMP-C = **60 × 3 = 180**; COMP-D = **60 × 1 = 60**. Thiếu COMP-C = **180 − 30 − 40 = 110**; thiếu COMP-D = **60 − 5 = 55**.
4. Với SO 90 consume hết PIR 80, nhu cầu hữu hiệu trong bài = **90 FG-X**; còn cần bổ sung **90 − 8 − 12 = 70 FG-X**. Phần vượt forecast là **10**.
5. Nếu cấu hình MTO tách nhu cầu/nguồn cung theo sales order (chẳng hạn special stock E), tồn kho unrestricted-use chung có thể **không thuộc segment hợp lệ**. Trước khi netting phải kiểm requirement class và stock segment; với không có receipt/stock trong segment riêng, đề xuất có thể bằng toàn bộ nhu cầu SO.

Các phép tính trên dùng **giả định tất cả demand/receipt cùng thời điểm hợp lệ**. Ở hệ thống thực, MRP sẽ xử lý theo ngày, thời gian lead time, lot sizing, planning time fence, trạng thái nguồn cung và điều kiện cấu hình cụ thể.

## 10. Checklist áp dụng cho tư vấn SAP Functional

Trước khi chốt tư vấn MRP cho một vật tư, hãy có bằng chứng trả lời được:

- **Nguồn nhu cầu:** vật tư đang có PIR, customer requirements, dependent requirements, reservations hay kết hợp nhiều loại? Mỗi dòng đến từ đâu?
- **Mô hình đáp ứng:** doanh nghiệp muốn giao từ stock chung, sản xuất theo đơn, chuẩn bị module rồi lắp cuối, hay sản phẩm kỹ thuật riêng? Điểm tách từ forecast sang customer order ở cấp BOM nào?
- **Cấu hình thực tế:** strategy group, requirement type/class, consumption mode/window, individual/collective requirements và stock segment có phù hợp mục tiêu trên không?
- **Dữ liệu chủ:** đúng material/plant/MRP area, UoM, BOM, production version, lead time, safety stock, lot size và procurement type chưa?
- **Số lượng:** có chứng minh được demand hữu hiệu sau consumption → net FG → planned order → dependent requirements → net components không?
- **Thời điểm và khả thi:** đã đối chiếu ngày cần, ngày receipt, năng lực sản xuất, nguồn cung ngoài và quy trình xác nhận với SD/MM chưa?
- **Chứng cứ:** có ảnh chụp/số liệu đối chiếu từ PIR, MD04, sales order, BOM và các đề xuất/lệnh liên quan, kèm lý do nếu kết quả sai lệch không?

Kết quả học tập đạt yêu cầu khi người học phân biệt đúng **nguồn nhu cầu**, chọn được **chiến lược đáp ứng** theo mục tiêu nghiệp vụ và giải thích được **từng con số MRP** từ thành phẩm xuống linh kiện, với thời điểm và đối tượng hoạch định rõ ràng.

