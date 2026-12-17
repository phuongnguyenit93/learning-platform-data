# Kiểm tra ảnh hưởng của post goods issue đến tồn kho và giá vốn

## 1. Mục tiêu và phạm vi kiểm tra

Post Goods Issue, viết tắt PGI, là điểm kiểm soát quan trọng giữa giao hàng, quản lý tồn kho và kế toán. Người làm SAP Functional cần chứng minh được một lần xuất hàng đã tác động đến **đúng lượng tồn, đúng giá trị tồn và đúng giá vốn**, thay vì chỉ xác nhận delivery có trạng thái hoàn tất.

Trong chương **Giao hàng và vận chuyển**, bài này tập trung vào cách kiểm chứng ảnh hưởng liên phân hệ của PGI. Picking và packing chỉ được nhắc ở mức điều kiện đầu vào. Trọng tâm là đi từ delivery đến chứng từ vật tư, chứng từ kế toán và dữ liệu phân tích giá vốn để tìm nguyên nhân khi số liệu không khớp.

Sau bài học, người học có thể:

- Xác định phạm vi đối chiếu theo vật tư, nguồn tồn, vùng định giá, ngày, ledger và tiền tệ.
- Phân biệt lượng delivery, lượng đã xuất theo GI và lượng xuất ròng sau reversal.
- Tính giá trị xuất từ giá định giá và price unit trong tình huống đào tạo.
- Kiểm tra quan hệ giữa giảm tồn và tăng giá vốn trong luồng bán hàng tồn kho được định giá.
- Giải thích sai lệch do giao dịch đồng thời, giá bình quân, split valuation, COGS split hoặc actual costing.
- Thu thập bằng chứng để phối hợp giữa SD, MM, WM/EWM và FI/CO.

Các tình huống trong bài độc lập với nhau, trừ khi có chỉ dẫn tiếp tục một ca. Mã vật tư, chứng từ và số tiền là dữ liệu đào tạo. Ca chính là bán hàng từ tồn kho thuộc sở hữu doanh nghiệp, có định giá, không có quy trình ghi nhận giá vốn đặc thù. Không áp bút toán minh họa cho mọi loại delivery, hàng không định giá, consignment, stock transfer hoặc quy trình theo dự án.

## 2. PGI thay đổi điều gì?

SAP mô tả outbound delivery là cơ sở của goods issue. Trong luồng bán hàng được minh họa, PGI cập nhật lượng và giá trị tồn, nhu cầu liên quan, chứng từ kế toán và document flow. Giá trị hạch toán căn cứ chi phí vật tư, không căn cứ giá bán trên đơn hàng. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9)

### 2.1. Ba lớp cần chứng minh

| Lớp kiểm tra | Câu hỏi cụ thể | Bằng chứng chính |
| --- | --- | --- |
| Số lượng | Vật tư nào, nguồn nào, lượng nào đã được xuất? | Material document item và dữ liệu tồn cùng phạm vi |
| Giá trị tồn | Giá trị hàng tồn đã giảm bao nhiêu, trong tiền tệ và ledger nào? | Dữ liệu định giá và dòng kế toán hàng tồn kho |
| Giá vốn | Chi phí của phần hàng xuất được ghi vào đâu, bao nhiêu và kỳ nào? | Dòng COGS, chứng từ split hoặc điều chỉnh liên quan nếu có |

Một kết quả đúng về lượng chưa chứng minh kết quả đúng về giá trị. Delivery xuất 80 EA có thể giảm tồn đúng 80 EA nhưng giá trị cần điều tra vì người kiểm tra dùng nhầm giá của plant khác hoặc quên chia price unit.

Một tổng giá vốn đúng cũng chưa chứng minh phân bổ đúng. Tổng 9.600.000 VND có thể được ghi nhận vào sai profit center hoặc sai nhóm tài khoản chi tiết. Kiểm tra tổng và kiểm tra chiều phân tích là hai phần bổ sung cho nhau.

### 2.2. Bút toán cơ sở trong ca đơn giản

Giả định bán hàng từ tồn được định giá và xuất 80 EA, chi phí 120.000 VND/EA:

~~~text
Nợ Giá vốn hàng bán:     9.600.000 VND
    Có Hàng tồn kho:    9.600.000 VND
~~~

Đây là mô hình để đọc chiều nghiệp vụ. Số tài khoản, loại chứng từ, đối tượng CO và việc tách giá vốn phụ thuộc thiết kế hệ thống. Không dùng số tài khoản của một quốc gia hoặc doanh nghiệp làm quy tắc mặc định cho mọi môi trường SAP.

### 2.3. Những sự kiện phải phân biệt

| Sự kiện | Ý nghĩa trong ca chính | Có tự chứng minh PGI không? |
| --- | --- | --- |
| Tạo sales order | Ghi nhận yêu cầu bán | Không |
| Tạo outbound delivery | Tạo cơ sở thực hiện giao hàng | Không |
| Pick hàng | Chuẩn bị hàng theo quy trình kho | Không |
| Pack hoặc load | Đóng gói hoặc xác nhận xếp hàng theo quy trình | Không |
| PGI thành công | Ghi nhận nghiệp vụ xuất theo delivery | Cần xác minh bằng kết quả chứng từ |
| Billing | Lập hóa đơn theo điều kiện quy trình | Không thay bằng chứng xuất tồn |
| Thu tiền | Ghi nhận thanh toán và xử lý công nợ | Không |

Trong ca chính, PGI chưa tạo hóa đơn và chưa có thanh toán. Không dùng một delivery đã GI để kết luận doanh thu hoặc dòng tiền đã được ghi nhận.

## 3. Đi theo chứng từ nguồn để kiểm tra ảnh hưởng

### 3.1. Chuỗi bằng chứng

~~~mermaid
flowchart LR
    A["Outbound delivery và item"] --> B["Goods issue / material document"]
    B --> C["Dòng thay đổi lượng tồn"]
    B --> D["Accounting document / journal entry"]
    D --> E["Dòng tài khoản tồn kho"]
    D --> F["Dòng giá vốn"]
    F --> G["COGS split nếu được cấu hình"]
    F --> H["Điều chỉnh actual costing nếu áp dụng"]
    B --> I["Chứng từ reversal nếu có"]
~~~

Sơ đồ mô tả quan hệ kiểm tra, không quy định mọi delivery có đúng một chứng từ ở mỗi lớp. Một chứng từ có thể có nhiều item; hoạt động tích hợp có thể nhóm hoặc tách xử lý. Luôn xác định quan hệ tham chiếu thực tế.

SAP hướng dẫn có thể đi từ document flow của delivery đến goods issue document, sau đó xem chứng từ kế toán liên quan. Cách đi này giữ được tham chiếu giữa chứng từ giao hàng, vật tư và giá trị. [SAP Help — Displaying Goods Issue Documents](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/f91bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

### 3.2. Trạng thái là đầu mối, chứng từ là bằng chứng chi tiết

Nếu delivery hiện “goods movement completed”, cần đọc tiếp:

- Chứng từ vật tư nào tạo ra trạng thái đó?
- Số lượng và đơn vị của từng dòng là gì?
- Nguồn plant, storage location, batch hoặc special stock có đúng không?
- Chứng từ gốc đã bị đảo chưa?
- Ngày ghi sổ nào quyết định kỳ đối chiếu?
- Có chứng từ kế toán nào liên quan và các dòng giá trị là gì?

Nếu PGI bị timeout, không tự suy kết quả thất bại. Trước khi thực hiện lại, tra delivery, document flow và kết quả ở hệ thống thực thi. Một yêu cầu đã được xử lý phía máy chủ có thể chưa trả thông báo về màn hình.

### 3.3. Một khóa chứng từ không luôn đủ

Trong hồ sơ đối chiếu, lưu cả số và năm chứng từ vật tư; với chứng từ kế toán, lưu ít nhất company code, số chứng từ và năm tài chính theo cách hệ thống định danh. Dòng item cũng cần được giữ nếu một chứng từ có nhiều vật tư hoặc nhiều nguồn xuất.

Không nối dữ liệu chỉ bằng mã vật tư rồi cộng mọi dòng tìm thấy. Cùng một vật tư có thể được xuất nhiều lần trong ngày, ở nhiều plant và cho nhiều delivery.

## 4. Chốt phạm vi trước khi so số

### 4.1. Phạm vi số lượng và phạm vi giá trị có thể khác cấp

Trong Inventory Management, lượng được quản lý theo các cấp như plant và storage location. Giá trị vật tư được quản lý ở valuation area theo thiết lập hệ thống. Tài liệu SAP mô tả valuation area ở cấp plant hoặc company code tùy cấu hình. [SAP Help — Valuation Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/585eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002)

Vì vậy, ảnh lượng tồn của một storage location không mặc nhiên tương ứng với toàn bộ số dư một tài khoản tồn kho. Tài khoản có thể chứa nhiều vật tư, nguồn tồn hoặc vùng định giá. Trước khi kết luận chênh lệch, phải đưa dữ liệu về cùng tập đối tượng được kiểm tra.

### 4.2. Bộ tiêu chí đối chiếu tối thiểu

| Tiêu chí | Điều cần thống nhất | Ví dụ sai phạm vi |
| --- | --- | --- |
| Vật tư | Cùng mã, kể cả mã thay thế hoặc cấu trúc hàng nếu có | Dùng tổng nhóm vật tư thay một mã |
| Nguồn | Plant, storage location, warehouse khi liên quan | Xem tồn plant P200 cho delivery xuất P100 |
| Loại tồn | Unrestricted, quality, blocked, special stock theo ca | Cộng cả tồn không thuộc phạm vi xuất |
| Batch/serial | Đúng chi tiết cần truy xuất | Chỉ đúng tổng nhưng sai lô |
| Valuation type | Đúng phân loại định giá nếu split valuation | Dùng một giá chung cho hai loại định giá |
| Đơn vị | Cùng đơn vị cơ sở hoặc có quy đổi rõ | So 4 BOX với 80 EA như hai số cùng đơn vị |
| Thời điểm | Cùng mốc trước/sau hoặc cùng khoảng ghi sổ | Dùng ảnh hôm sau có thêm nhập hàng |
| Chứng từ | Có gốc, hủy và chứng từ ghi lại nếu có | Chỉ cộng GI gốc, bỏ reversal |
| Ledger | Cùng ledger được chọn | So giá vốn của hai cơ sở kế toán khác nhau |
| Tiền tệ | Cùng currency type và tiền tệ | Cộng VND với USD hoặc trộn tiền tệ tập đoàn |
| Chiều phân tích | Cùng profit center, segment hoặc market segment khi cần | Tổng đúng nhưng phân bổ khác nhau |
| Cấp tổng hợp | Không cộng đồng thời cha và con | Cộng item chính với các dòng batch split |

Một “hợp đồng đối chiếu” ngắn giúp hai nhóm dùng cùng tiêu chí:

~~~text
Đối tượng: M-A, plant P100, storage location S100
Phạm vi tồn: hàng thuộc sở hữu doanh nghiệp, được định giá trong ca
Valuation area: P100 theo giả định của ca
Giá trị: ledger 0L, company code C100, VND
Khoảng kiểm tra: từ ảnh trước PGI đến ảnh sau PGI, cùng ngày ghi sổ
Chứng từ: GI gốc và mọi reversal có tham chiếu
Đơn vị lượng: EA
Giao dịch khác: phải liệt kê, không ngầm giả định bằng 0
~~~

Tên ledger 0L và các mã tổ chức trong mẫu là dữ kiện đào tạo. Khi áp dụng, thay bằng giá trị đúng của môi trường, giữ nguyên nguyên tắc so cùng phạm vi.

## 5. Kiểm tra cơ sở định giá vật tư

### 5.1. Giá bán, giá vốn và giá định giá

Giá bán trả lời khách phải trả bao nhiêu theo điều kiện thương mại. Giá định giá vật tư phục vụ tính giá trị tồn và nghiệp vụ liên quan. Giá vốn của lần xuất trong ca đơn giản được xác định từ lượng xuất và cơ sở định giá có hiệu lực.

Ví dụ, bán 80 EA với giá 200.000 VND/EA không đồng nghĩa giá trị xuất tồn là 16.000.000 VND. Nếu chi phí định giá là 120.000 VND/EA, giá trị xuất theo giả định là 9.600.000 VND.

Khi xuất hiện chênh lệch giữa giá bán và giá trị PGI, trước hết kiểm tra chúng có đang đo hai đại lượng khác nhau không. Chênh lệch đó không tự chứng minh lỗi hạch toán.

### 5.2. Price control S và V

| Đặc điểm | S: standard price | V: moving average price |
| --- | --- | --- |
| Cơ sở chính của ca thông thường | Giá chuẩn có hiệu lực | Giá bình quân di động có hiệu lực |
| Điều cần đọc | Giá chuẩn, price unit, kỳ và vùng định giá | Giá trị tồn, lượng tồn, giá bình quân và giao dịch trước GI |
| Nguyên nhân dễ tính sai | Dùng giá mới thay giá của lần xuất cũ | Dùng giá PO hoặc giá làm tròn trên màn hình |
| Kiểm tra bổ sung | Thay đổi giá, cost estimate và actual costing nếu liên quan | Nhập hàng, hóa đơn và chênh lệch có thể ảnh hưởng giá |

SAP phân biệt S và V theo cách định giá và xử lý chênh lệch. Tài liệu cũng lưu ý giá bình quân hiển thị có thể được làm tròn, trong khi phép định giá dùng cơ sở chính xác từ giá trị và lượng tồn. [SAP Help — Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html)

Không lấy mọi số mang nhãn “moving average” trong màn hình làm giá hạch toán. Với một vật tư dùng S, cần xác định giá nào thực sự đang được dùng cho nghiệp vụ. Price control, price determination và việc dùng actual costing phải được đọc cùng nhau khi phân tích trường hợp phức tạp. [SAP Help — Price Control and Material Price Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/5af1d353ca9f4408e10000000a174cb4.html)

### 5.3. Price unit: giá cho một đơn vị hay nhiều đơn vị?

Giả định master data ghi:

~~~text
Standard price: 12.000.000 VND
Price unit: 100 EA
~~~

Khi đó:

~~~text
Giá cho 1 EA = 12.000.000 / 100 = 120.000 VND/EA
Giá trị GI 80 EA = 80 × 12.000.000 / 100 = 9.600.000 VND
~~~

Nếu quên price unit, phép tính thành 960.000.000 VND, cao gấp 100 lần. Nếu đơn vị nhập là BOX, cần quy đổi cả đơn vị lượng trước khi dùng giá theo EA. Các ví dụ SAP về định giá dùng quan hệ lượng nhân giá chia price unit. [SAP Help — Basic Concepts of Price Control](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168424.html)

Price unit không phải số thùng, số pallet hoặc số lượng delivery mặc định. Nó xác định số đơn vị mà mức giá tham chiếu tới.

### 5.4. Dùng giá tại thời điểm nghiệp vụ

Một delivery GI ngày 10 với chi phí 120.000 VND/EA vẫn cần đối chiếu chứng từ gốc theo cơ sở định giá của lần ghi đó. Nếu ngày 15 giá đổi thành 125.000 VND/EA, lấy giá hiện tại để nhân lượng GI ngày 10 có thể tạo chênh lệch giả.

Hồ sơ nên giữ giá hoặc dữ liệu đủ để giải thích giá đã dùng, ngày ghi sổ và tham chiếu định giá. Đừng mặc định giá đang hiển thị trong master data hôm nay tái hiện chính xác mọi nghiệp vụ trong quá khứ.

### 5.5. Batch không mặc nhiên có giá riêng

Batch phục vụ nhận diện và truy xuất lô. Muốn kết luận hai batch được định giá khác nhau, phải xác định cơ chế định giá thực tế, chẳng hạn split valuation và valuation type liên quan. Không suy từ hai số batch khác nhau rằng phải có hai đơn giá vốn khác nhau.

Tài liệu SAP mô tả valuation category xác định việc định giá chung hay tách, còn valuation type nhận diện phần định giá. [SAP Help — Material Valuation](https://help.sap.com/docs/SUPPORT_CONTENT/stools/3363506413.html)

## 6. Chuẩn bị ảnh trước PGI

Ảnh trước PGI không chỉ là ảnh tổng tồn. Nó là bộ dữ kiện để sau đó giải thích biến động.

### 6.1. Kiểm tra điều kiện nghiệp vụ

Trước khi ghi sổ trong môi trường đào tạo, xác nhận:

1. Delivery đúng khách nhận, vật tư, nguồn xuất và lượng được phép giao.
2. Các điều kiện picking, batch/serial, packing và kho đã hoàn tất theo thiết kế.
3. Ngày nghiệp vụ và ngày ghi sổ phù hợp; kỳ và quyền cho phép thao tác.
4. Hàng thuộc loại tồn và cơ sở định giá đã xác định.
5. Không còn chặn hoặc lỗi bắt buộc xử lý.
6. Hệ thống chịu trách nhiệm PGI được xác định, nhất là khi có EWM.
7. Bộ lọc của báo cáo trước và sau có thể tái dùng.
8. Các giao dịch khác trong khoảng kiểm tra sẽ được ghi nhận.

Không cần mô phỏng PGI thật trên môi trường sản xuất để học cách đối chiếu. Bộ dữ kiện của bài cho phép làm các phép tính và xây dựng tiêu chí kiểm thử trước.

### 6.2. Bộ dữ liệu trước PGI

| Dữ liệu | Giá trị cần ghi | Mục đích |
| --- | --- | --- |
| Delivery | Số, item, lượng cuối, đơn vị, trạng thái GI | Xác định yêu cầu và kết quả chưa phát sinh |
| Nguồn tồn | Plant, storage location, batch, loại tồn | Giữ cùng phạm vi lượng |
| Tồn đầu | Lượng và mốc thời gian/khóa sổ | Cơ sở kiểm tra biến động |
| Định giá | S/V, giá, price unit, valuation area/type | Tính giá trị mong đợi |
| Giá trị đầu | Ledger, currency type, tiền tệ và số dư đúng phạm vi | Cơ sở kiểm tra giá trị |
| Tổ chức kế toán | Company code, profit center và chiều cần kiểm tra | Xác nhận phân bổ |
| Chứng từ liên quan | Công việc kho, tham chiếu phân phối nếu có | Truy nguyên khi tích hợp chậm |
| Lưu ý giao dịch | Dự kiến nhập, xuất hoặc điều chỉnh khác | Tránh quy mọi biến động cho một PGI |

Trong Stock - Single Material, SAP cung cấp khả năng xem tồn theo plant, storage location và ngày báo cáo, cùng chức năng lịch sử trong phạm vi được hỗ trợ. Khi dùng ứng dụng, ghi rõ reporting date và các stock type đang hiển thị. [SAP Help — Stock - Single Material](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/b8e0c165c62e445190fd8997dc5a49b0.html?ai=true)

### 6.3. Tách available quantity khỏi stock quantity

Số khả dụng để cam kết hoặc lấy hàng có thể bị ảnh hưởng bởi nhu cầu, phân bổ và điều kiện của quy trình. Nó không phải lúc nào cũng bằng lượng tồn vật tư trên sổ. Khi kiểm tra ảnh hưởng PGI, phải chỉ rõ đang so stock quantity hay một chỉ tiêu khả dụng.

Ví dụ tạo delivery có thể thay đổi cách hệ thống biểu diễn nhu cầu giao, nhưng trong ca chính chưa PGI thì chưa ghi lần xuất 80 EA vào tồn. Không lấy mức giảm của chỉ tiêu khả dụng làm bằng chứng đã ghi sổ GI.

## 7. Đọc kết quả sau PGI theo một trình tự ổn định

### 7.1. Bước 1 — Xác nhận kết quả tại delivery

Mở lại delivery sau thao tác. Ghi trạng thái goods movement, ngày GI liên quan và document flow. Nếu trạng thái hoặc ngày không như mong đợi, chưa chuyển sang kết luận số dư kế toán.

Với tích hợp EWM, có thể cần xác nhận kết quả ở nguồn và kết quả nhận tại LE/S/4HANA. Đừng coi một bên đã thay đổi là bằng chứng mọi cập nhật liên quan đã hoàn thành.

### 7.2. Bước 2 — Đọc material document item

Đối chiếu ít nhất:

- Tham chiếu delivery và item.
- Vật tư, plant, storage location.
- Batch, valuation type hoặc special stock khi áp dụng.
- Movement type thực tế của nghiệp vụ.
- Entry quantity, entry unit và lượng theo đơn vị cơ sở.
- Posting date, document date và dấu hiệu reversal.

Material Documents Overview hỗ trợ xem item chứng từ vật tư, movement type, ngày và chi tiết liên quan. Chọn đúng bộ lọc và giữ cả những dòng hủy liên quan khi đối chiếu ròng. [SAP Help — Material Documents Overview](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/6cb7d3af780a4cf2934f2bf485ab72b7.html?locale=en-US)

Movement type phải phù hợp với nghiệp vụ. Không áp kết quả Nợ COGS/Có tồn cho mọi chứng từ có chiều giảm lượng; xuất dùng nội bộ hoặc loại chuyển kho khác có thể có đích hạch toán khác.

### 7.3. Bước 3 — Kiểm tra biến động lượng tồn

So ảnh trước và sau bằng cùng bộ lọc. Nếu có giao dịch khác, lập cầu nối biến động thay vì chỉ lấy hiệu hai ảnh. Tách tổng plant khỏi từng storage location và vị trí bin kho.

### 7.4. Bước 4 — Mở chứng từ kế toán liên quan

Đọc dòng hàng tồn kho, giá vốn và mọi dòng liên quan trong cùng phạm vi. Kiểm tra số tiền theo tiền tệ đang dùng, chiều Nợ/Có, tài khoản, company code, ngày ghi sổ và các đối tượng phân tích.

Số tiền Nợ bằng Có chứng minh cân đối số học của chứng từ. Nó không tự chứng minh đúng tài khoản, đúng vật tư, đúng profit center hoặc đúng nghiệp vụ.

### 7.5. Bước 5 — Tìm các chứng từ phân loại hoặc điều chỉnh

Nếu có COGS split, xem cả chứng từ gốc và chứng từ split. Nếu đối chiếu sau actual costing, xác định có điều chỉnh consumption liên quan không. Nếu có reversal, đọc quan hệ gốc/hủy trước khi cộng.

### 7.6. Bước 6 — Kết luận bằng chênh lệch cụ thể

Một kết luận có thể kiểm chứng nên ghi:

~~~text
GI thực tế: 80 EA, đúng nguồn P100/S100
Giảm tồn do GI: 80 EA
Giá trị GI theo chứng từ: 9.600.000 VND
Giá trị kỳ vọng theo giả định: 9.600.000 VND
Chênh lệch giá trị: 0 VND
Giá vốn ròng thuộc phạm vi: 9.600.000 VND
Reversal/COGS split/actual costing: nêu có hoặc không và tham chiếu
Kết quả đối chiếu các chiều: tài khoản, ledger, tiền tệ và tổ chức
~~~

Không dùng “đã thành công” như kết luận duy nhất. Người nhận cần biết thành công ở lớp nào và trên bộ dữ kiện nào.

## 8. Ca thực hành A: đối chiếu một PGI dùng giá chuẩn

### 8.1. Dữ kiện tự chứa

Doanh nghiệp đào tạo bán thành phẩm M-A từ tồn thuộc sở hữu của mình. Ca dùng quy trình giao hàng tồn kho được định giá, không có stock đặc biệt. Điều kiện picking và packing đã hoàn tất đúng trước khi GI.

| Thuộc tính | Giá trị trong ca A |
| --- | --- |
| Sales order | SO-A, 90 EA M-A |
| Outbound delivery | D-A, item 10, lượng cuối 80 EA |
| Nguồn xuất | Plant P100, storage location S100 |
| Company code | C100 |
| Valuation area | P100 theo giả định ca |
| Price control | S |
| Standard price | 12.000.000 VND cho 100 EA |
| Price unit | 100 EA |
| Lượng tồn lúc 09:00 | 240 EA, toàn bộ ở S100 trong phạm vi ca |
| Chi tiết batch | B-A: 140 EA; B-B: 100 EA |
| Lượng GI dự kiến | B-A: 50 EA; B-B: 30 EA |
| Đơn vị nhập có thể dùng | 4 BOX, với 1 BOX = 20 EA |
| Ledger và tiền tệ kiểm tra | 0L, company code currency VND |
| Profit center mong đợi | PC-A theo thiết kế ca |
| Ngày ghi sổ và ngày GI | 20/11/2026 |
| Thời điểm | 09:00 trước GI, 09:05 GI, 09:10 ảnh sau GI |
| Chứng từ giá trị | Một chứng từ cơ sở trong ca; chưa bật COGS split |
| Sau GI | Chưa billing, chưa reversal, chưa actual costing |
| Giao dịch khác | Không có nhập, xuất, chuyển kho hoặc thay đổi giá trong khoảng kiểm tra |

Hai batch cùng dùng cơ sở giá chuẩn của M-A trong ca; không có split valuation. Không tự gán giá khác cho B-A và B-B.

Ký hiệu TK-TON là tài khoản tồn kho thành phẩm của ca; TK-GV là tài khoản giá vốn. Đây là tên minh họa, không phải số tài khoản chuẩn SAP.

### 8.2. Đề bài

Trước khi xem kết quả, hãy tính và xác định:

1. Chi phí cho một EA và giá trị tồn đầu.
2. Lượng tồn sau PGI theo batch, storage location và tổng plant trong phạm vi.
3. Giá trị giảm tồn và giá trị tồn cuối.
4. Chiều Nợ/Có của hai tài khoản minh họa.
5. Lượng SO-A còn chưa xuất theo GI, với giả định không đóng phần còn lại.
6. Vì sao 4 BOX và 80 EA không phải hai lần xuất khác nhau.
7. Vì sao giá bán giả định 200.000 VND/EA không quyết định giá trị giảm tồn.
8. Các trường cần đọc để xác nhận số tiền đúng nhưng không bị gán sai PC-A.

### 8.3. Tự đối chiếu lượng và giá trị

~~~text
Chi phí 1 EA = 12.000.000 / 100 = 120.000 VND/EA

Tồn đầu = 240 EA
Giá trị tồn đầu = 240 × 120.000 = 28.800.000 VND

GI = 4 BOX × 20 EA/BOX = 80 EA
Tồn cuối B-A = 140 − 50 = 90 EA
Tồn cuối B-B = 100 − 30 = 70 EA
Tồn cuối M-A = 90 + 70 = 160 EA

Giá trị xuất = 80 × 120.000 = 9.600.000 VND
Giá trị tồn cuối = 160 × 120.000 = 19.200.000 VND

Kiểm tra lượng = 240 − 80 = 160 EA
Kiểm tra giá trị = 28.800.000 − 9.600.000 = 19.200.000 VND
~~~

Trong ca không có giao dịch khác và chỉ một storage location, tổng P100 cũng giảm từ 240 xuống 160 EA. Nếu thực tế có nguồn tồn khác, không được tự kéo kết quả này sang tổng plant mà chưa tổng hợp đủ.

Bút toán minh họa:

| Tài khoản | Nợ | Có | Diễn giải |
| --- | ---: | ---: | --- |
| TK-GV | 9.600.000 VND | 0 | Giá vốn của 80 EA xuất |
| TK-TON | 0 | 9.600.000 VND | Giảm giá trị tồn |
| Tổng | 9.600.000 VND | 9.600.000 VND | Cân đối trong phạm vi ca |

Đối chiếu thêm company code C100, ledger 0L, tiền tệ VND, ngày 20/11/2026 và PC-A theo thiết kế. Không suy từ tổng cân đối rằng mọi chiều phân tích đã đúng.

SO-A còn chưa xuất theo GI là 90 − 80 = 10 EA. Giá trị bán giả định của 80 EA là 16.000.000 VND nếu giá bán 200.000 VND/EA; số đó không thay giá vốn 9.600.000 VND. Ca chưa billing nên không có kết luận doanh thu hoặc phải thu đã phát sinh.

### 8.4. Bảng bằng chứng cuối ca

| Kiểm tra | Kỳ vọng | Bằng chứng cần có |
| --- | --- | --- |
| Delivery | D-A, item 10, GI 80 EA | Trạng thái và document flow sau GI |
| Material document | M-A, P100/S100, tổng xuất 80 EA | Dòng chứng từ có đơn vị và tham chiếu |
| Batch | B-A 50 EA, B-B 30 EA | Chi tiết chứng từ/quan hệ batch |
| Tồn cuối | B-A 90, B-B 70, tổng 160 EA | Báo cáo cùng nguồn và thời điểm |
| Giảm giá trị tồn | 9.600.000 VND | Dòng Có TK-TON cùng tiền tệ |
| Giá vốn | 9.600.000 VND | Dòng Nợ TK-GV |
| Phân bổ | Đúng PC-A và các chiều cần thiết | Chi tiết journal entry |
| Phụ thuộc | Chưa reversal, chưa split hoặc điều chỉnh | Tra cứu chứng từ liên quan |

Tên “GI-A” hoặc “JE-A” có thể dùng trên phiếu đào tạo để gọi tắt chứng từ. Khi chạy trên hệ thống, phải ghi số chứng từ thực tế và khóa định danh đầy đủ.

### 8.5. Bốn kết quả sai thường gặp trong ca A

**Sai 1: giá trị xuất là 960.000.000 VND.** Nguyên nhân trong phép tính là dùng 12.000.000 như giá một EA, quên chia 100. Cần đối chiếu price unit trước khi nghi ngờ hệ thống hạch toán sai.

**Sai 2: giá trị xuất là 16.000.000 VND.** Phép tính dùng giá bán 200.000 VND/EA. Điều cần sửa là nguồn giá được dùng để kiểm tra, không phải tự sửa chứng từ GI theo giá bán.

**Sai 3: lượng xuất là 160 EA.** Nếu người kiểm tra cộng cả item chính 80 và tổng dòng batch 50 + 30, họ đã tính trùng cấp dữ liệu. Dùng item chính hoặc chi tiết phù hợp mục tiêu, không cộng hai cấp cho cùng lượng.

**Sai 4: tồn cuối là 80 EA vì đã pick rồi lại GI 80.** Phép tính đã coi picking là một lần xuất IM bổ sung. Trong giả định của ca, hàng pick vẫn nằm trong tổng tồn cho đến GI; biến động vị trí kho phải tách khỏi giảm tồn do bán.

## 9. Ca B: có giao dịch khác giữa hai ảnh tồn

Ca B độc lập, bắt đầu lại với M-A 240 EA tại S100, giá chuẩn 120.000 VND/EA và giá trị 28.800.000 VND. Trong khoảng từ ảnh đầu đến ảnh cuối có bốn nghiệp vụ:

| Thứ tự | Nghiệp vụ | Tác động lượng S100 | Tác động lượng S200 | Tác động lượng P100 |
| --- | --- | ---: | ---: | ---: |
| 1 | Nhập thêm 25 EA vào S100 | +25 | 0 | +25 |
| 2 | PGI D-B cho khách 80 EA từ S100 | −80 | 0 | −80 |
| 3 | Xuất dùng nội bộ 5 EA từ S100 | −5 | 0 | −5 |
| 4 | Chuyển 10 EA từ S100 sang S200 cùng plant | −10 | +10 | 0 |

Giả định chuyển storage location này không làm thay đổi tổng giá trị ở plant, không có chênh lệch giá hoặc chi phí bổ sung. Các nghiệp vụ đều được định giá 120.000 VND/EA khi cần tính giá trị trong ca.

### 9.1. Cầu nối lượng

~~~text
S100 cuối = 240 + 25 − 80 − 5 − 10 = 170 EA
S200 cuối = 0 + 10 = 10 EA
P100 cuối = 170 + 10 = 180 EA

Biến động P100 = 180 − 240 = −60 EA
Biến động S100 = 170 − 240 = −70 EA
Lượng PGI D-B = 80 EA
~~~

Cả −60 và −70 đều không phải lượng PGI của delivery. Chúng là biến động ròng của hai phạm vi tồn khác nhau, có cả nhập, xuất nội bộ và chuyển địa điểm.

Nếu chỉ nhìn plant giảm 60 rồi báo delivery chỉ xuất 60, người kiểm tra đã bỏ qua 25 nhập và 5 xuất nội bộ. Nếu nhìn S100 giảm 70 rồi kết luận thiếu xuất 10, họ lại bỏ qua các luồng khác của storage location.

### 9.2. Cầu nối giá trị ở phạm vi plant

~~~text
Giá trị đầu:                      28.800.000 VND
Cộng nhập 25 × 120.000:           +3.000.000 VND
Trừ PGI 80 × 120.000:             −9.600.000 VND
Trừ xuất nội bộ 5 × 120.000:        −600.000 VND
Chuyển S100 → S200 cùng plant:             0 VND thay đổi tổng
Giá trị tồn cuối:                 21.600.000 VND

Kiểm tra: 180 EA × 120.000 = 21.600.000 VND
~~~

Tổng giảm giá trị tồn ròng là 7.200.000 VND, nhưng giá vốn của D-B vẫn là 9.600.000 VND theo giả định. Khoản xuất dùng nội bộ 600.000 VND có đích chi phí khác trong ca, không được cộng vào COGS của delivery khách hàng.

Một báo cáo tài khoản tồn chỉ cho thấy tổng biến động giá trị. Muốn kiểm tra giá vốn của D-B, cần truy về chứng từ của D-B và các điều chỉnh thực sự liên quan.

## 10. Công thức đối chiếu tổng quát

### 10.1. Số lượng

Quy ước trong bài: lượng nhập và lượng xuất được biểu diễn bằng số dương theo nhóm nghiệp vụ.

~~~text
Tồn cuối = Tồn đầu + Tổng nhập ròng − Tổng xuất ròng

Xuất ròng theo delivery
= GI gốc − GI reversal + GI ghi lại có hiệu lực
~~~

Các nhóm phải không chồng lấn. Nếu đã lấy GI ròng, không trừ reversal thêm một lần nữa ở dòng khác.

Một chuyển kho giữa hai storage location có thể là xuất ở nguồn và nhập ở đích nhưng bằng 0 trên tổng plant. Vì vậy, áp công thức ở cấp nào phải có tập giao dịch của cấp đó.

### 10.2. Giá trị

~~~text
Giá trị tồn cuối
= Giá trị tồn đầu
+ Giá trị nhập ròng
− Giá trị xuất ròng
+ Điều chỉnh giá trị không kèm lượng thuộc phạm vi
~~~

Dòng điều chỉnh có dấu theo chiều tăng hoặc giảm giá trị. Khi dùng số tiền đã có dấu từ báo cáo, phải định nghĩa rõ chiều trước khi tính; không vừa dùng số âm vừa trừ thêm.

Một điều chỉnh giá có thể làm giá trị thay đổi mà lượng không đổi. Ngược lại, một nghiệp vụ không định giá có thể cập nhật lượng mà không tạo bút toán giá trị tương ứng. SAP phân biệt việc tạo accounting document với tính liên quan tài chính của goods movement. [SAP Learning — Inventory Management and Physical Inventory](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/defining-inventory-management-and-physical-inventory-1)

### 10.3. Giá vốn theo phạm vi phân tích

Khi có nhiều chứng từ, nên phân nhóm:

- Giá vốn cơ sở do GI.
- Giá vốn đảo theo reversal.
- Các dòng tái phân loại hoặc COGS split, tính cả đối ứng liên quan.
- Điều chỉnh consumption/actual costing thuộc kỳ và đối tượng đang kiểm tra.
- Bút toán khác có tham chiếu và lý do nghiệp vụ rõ ràng.

Mục tiêu là tổng chi phí ròng cuối cùng của cùng phạm vi. Không lấy tổng mọi dòng Nợ trên tất cả chứng từ làm giá vốn vì các dòng chuyển loại có thể đã đưa một chi phí từ tài khoản nguồn sang tài khoản đích.

## 11. Ca V: kiểm tra PGI với moving average price

Ca V là tình huống độc lập, dùng vật tư M-V và price control V. Không dùng tồn hoặc giá của M-A. Giả định không có hóa đơn chênh lệch, tồn âm, chi phí bổ sung, làm tròn đáng kể hoặc giao dịch khác ngoài các bước sau.

| Giai đoạn | Lượng | Giá trị |
| --- | ---: | ---: |
| Tồn đầu trước nhập | 100 EA | 12.000.000 VND |
| Nhập thêm | 50 EA | 9.000.000 VND |
| Sau nhập, trước GI | 150 EA | 21.000.000 VND |
| Delivery cần GI | 60 EA | Cần tính |

Giá nhập lô mới là 180.000 VND/EA. Giá bình quân trước nhập là 120.000 VND/EA. Cả hai số riêng lẻ đều chưa phải giá dùng để tự đối chiếu lần GI sau nhập.

SAP mô tả moving average price căn cứ tổng giá trị và lượng tồn. Các nghiệp vụ làm phát sinh chênh lệch có thể ảnh hưởng giá bình quân và giá trị tồn. [SAP Help — Valuation with Moving Average Price](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/bbd9b6ce0be14516ad7868da0982024a.html)

### 11.1. Phép tính của ca

~~~text
Giá bình quân trước GI
= (12.000.000 + 9.000.000) / (100 + 50)
= 21.000.000 / 150
= 140.000 VND/EA

Giá trị GI = 60 × 140.000 = 8.400.000 VND
Tồn sau GI = 150 − 60 = 90 EA
Giá trị tồn sau GI = 21.000.000 − 8.400.000 = 12.600.000 VND
Giá bình quân sau riêng GI này = 12.600.000 / 90 = 140.000 VND/EA
~~~

Giá bình quân không đổi sau riêng lần GI của ca vì lượng và giá trị được giảm cùng tỷ lệ. Điều đó không có nghĩa mọi giao dịch sau GI đều không thể làm giá đổi.

### 11.2. Hai cách đối chiếu sai

Nếu dùng giá cũ 120.000 VND/EA, người kiểm tra tính GI 7.200.000 VND, thấp hơn kết quả ca 1.200.000 VND. Nếu dùng giá nhập mới 180.000 VND/EA, họ tính 10.800.000 VND, cao hơn 2.400.000 VND.

Để giải thích giá vốn, cần dựng lại trạng thái ngay trước GI và đọc chứng từ giá trị. Xem PO mới nhất hoặc một ảnh master data trước khi nhập không đủ.

### 11.3. Cẩn trọng với giá hiển thị làm tròn

Nếu giá hiển thị có số chữ số hạn chế, phép nhân lượng với giá trên màn hình có thể lệch nhỏ so với giá trị chứng từ. Hãy kiểm tra precision, currency và price unit trước khi xác định lỗi.

Không đặt một ngưỡng chấp nhận tùy ý để bỏ mọi chênh lệch nhỏ. Cần có nguyên tắc làm tròn, căn cứ cấu hình và quy định kiểm thử của dự án. Một sai lệch 100 lần vì price unit không phải sai số làm tròn.

## 12. Ca SV: cùng vật tư nhưng có split valuation

Ca SV độc lập, dùng M-SV. Doanh nghiệp đào tạo đã cấu hình hai valuation type D và I hợp lệ, mỗi loại dùng giá chuẩn theo dữ kiện. D và I là ký hiệu đào tạo, không phải tên định giá mặc định của SAP.

| Valuation type | Tồn đầu | Chi phí/EA | Giá trị đầu | Lượng GI |
| --- | ---: | ---: | ---: | ---: |
| D | 100 EA | 90.000 VND | 9.000.000 VND | 30 EA |
| I | 100 EA | 150.000 VND | 15.000.000 VND | 20 EA |
| Tổng | 200 EA | Không dùng một giá cho mọi dòng | 24.000.000 VND | 50 EA |

### 12.1. Đối chiếu theo từng loại định giá

~~~text
GI type D = 30 × 90.000 = 2.700.000 VND
GI type I = 20 × 150.000 = 3.000.000 VND
Tổng GI = 5.700.000 VND

Tồn cuối type D = 70 EA, giá trị 6.300.000 VND
Tồn cuối type I = 80 EA, giá trị 12.000.000 VND
Tổng tồn cuối = 150 EA, giá trị 18.300.000 VND

Kiểm tra giá trị = 24.000.000 − 5.700.000 = 18.300.000 VND
~~~

Giá bình quân số học của toàn bộ tồn đầu là 24.000.000 / 200 = 120.000 VND/EA. Nếu nhân 50 EA xuất với số này, kết quả 6.000.000 VND sẽ sai 300.000 VND so với cơ cấu xuất D/I đã cho. Lần xuất không có cùng tỷ trọng hai loại như toàn bộ tồn đầu.

Đối chiếu material document cần giữ valuation type. Nếu nguồn dữ liệu chỉ còn tổng 50 EA, người phân tích đã mất chi tiết cần thiết để tái tính 5.700.000 VND.

### 12.2. Tách ba khái niệm

- Batch giúp xác định lô hàng.
- Valuation type phân biệt phần định giá theo thiết kế split valuation.
- Giá trị xuất căn cứ dữ liệu định giá của đúng phần hàng thực sự xuất.

Một batch có thể liên quan tới phần định giá theo cấu hình của môi trường, nhưng không được thay trường này bằng trường kia trong bảng đối chiếu mà không xác nhận thiết kế. Trong ca A, hai batch không làm phát sinh hai mức giá; trong ca SV, hai valuation type có giá khác nhau do đề bài nêu rõ.

## 13. COGS split: tổng đúng nhưng phân loại cần đọc thêm

### 13.1. COGS split phục vụ điều gì?

SAP hỗ trợ tách giá vốn sang các tài khoản theo cost component khi có thiết lập phù hợp. Chứng từ COGS split được lưu riêng với chứng từ giá vốn gốc. Vì vậy, một lần GI có thể dẫn đến nhiều dòng hoặc nhiều chứng từ cần đọc khi phân tích giá vốn. [SAP Help — Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/2dd0c7548342b109e10000000a423f68.html)

Ca CS độc lập có GI 80 EA, tổng chi phí cơ sở 120.000 VND/EA, cấu phần được giả định:

| Cost component | Chi phí/EA | Giá trị cho 80 EA |
| --- | ---: | ---: |
| Nguyên vật liệu | 70.000 VND | 5.600.000 VND |
| Lao động | 30.000 VND | 2.400.000 VND |
| Chi phí chung | 20.000 VND | 1.600.000 VND |
| Tổng | 120.000 VND | 9.600.000 VND |

Các cấu phần và tài khoản trong ca là giả định đào tạo, không quy định cấu trúc cost component của mọi doanh nghiệp.

### 13.2. Cách đọc ròng để không tính hai lần

Để minh họa, ca giả định chứng từ cơ sở ghi Nợ TK-GV 9.600.000 và Có TK-TON 9.600.000 VND. Chứng từ split giả định ghi Có TK-GV 9.600.000 để chuyển sang Nợ ba tài khoản giá vốn chi tiết:

~~~text
Chứng từ cơ sở:
Nợ TK-GV:                      9.600.000
    Có TK-TON:                 9.600.000

Chứng từ split minh họa:
Nợ GV-Nguyên vật liệu:          5.600.000
Nợ GV-Lao động:                 2.400.000
Nợ GV-Chi phí chung:            1.600.000
    Có TK-GV:                  9.600.000
~~~

Trong ca này, số dư ròng của TK-GV là 0 và tổng tài khoản giá vốn chi tiết là 9.600.000. Tổng chi phí không tăng lên 19.200.000 VND. Giá trị giảm tồn vẫn là 9.600.000 VND.

Tài khoản đối ứng và cách biểu diễn chứng từ thực tế phải đọc theo cấu hình. Ví dụ chỉ minh họa nguyên tắc phải tính cả chiều tái phân loại, thay vì cộng mọi dòng Nợ.

### 13.3. Đối chiếu split theo chiều phân tích

Có thể xảy ra tổng split bằng tổng giá vốn nhưng cấu phần không như mong đợi. Khi đó kiểm tra:

- Nguồn cost estimate và thời điểm/căn cứ chọn cost estimate.
- Cost component nào được dùng cho split.
- Mapping source account, target account và tài khoản mặc định.
- Company code, ledger, tiền tệ và vật tư trong kết quả.
- Quan hệ giữa chứng từ gốc và chứng từ split.

Ứng dụng Manage COGS Splits cho phép phân tích dòng nguồn và dòng split, với các tiêu chí như product, company code, ledger, journal entry và posting date. Chỉ sử dụng nếu ứng dụng có trong release và quyền được cấp. [SAP Help — Manage COGS Splits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/dbf3a5fef3d64760862e789a26f34109.html)

Không tạo bút toán tay bù chênh trước khi biết split đang thiếu, đang dùng nguồn cost estimate khác hay chỉ bị báo cáo lọc mất một phần đối ứng.

## 14. Actual costing: phân biệt giá vốn tại GI với kết quả sau đóng kỳ

### 14.1. Hai thời điểm, hai phạm vi kết quả

Giá trị tại thời điểm PGI có thể là giá trị sơ bộ theo cơ sở định giá trong kỳ. Khi actual costing được dùng và các điều kiện liên quan được thiết lập, kết quả đóng kỳ có thể phân bổ chênh lệch vào tồn cuối và consumption.

SAP mô tả khả năng revaluation of single-level consumption trong phạm vi actual costing, với điều kiện và cách cập nhật account assignment được cấu hình. Không suy rằng mọi hệ thống có dữ liệu Material Ledger đều tự động thực hiện mọi dạng revaluation. [SAP Help — Revaluation of Single-Level Consumption](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/adf0d353ca9f4408e10000000a174cb4.html?version=2022.3_UPA)

Nếu báo cáo sau đóng kỳ cao hơn dòng COGS gốc, cần xác định điều chỉnh thuộc kỳ và đối tượng nào. Chênh lệch có thể là kết quả dự kiến của quy trình, không phải PGI gốc bị tính sai.

### 14.2. Ca AC độc lập: minh họa một kết quả phân bổ

Dữ kiện ca AC:

- Tổng lượng được xét trong phép phân bổ là 240 EA, không có cấu trúc nhiều cấp trong bài toán.
- Trong kỳ đã GI 80 EA; cuối kỳ còn 160 EA.
- Giá sơ bộ là 120.000 VND/EA.
- Giả định kết quả actual costing hợp lệ cho ca là 130.000 VND/EA.
- Toàn bộ 80 EA consumption được xét cho revaluation trong ca.
- Không có giao dịch hoặc khoản chênh khác cần phân bổ.

~~~text
Chênh lệch mỗi EA = 130.000 − 120.000 = 10.000 VND

Điều chỉnh consumption = 80 × 10.000 = 800.000 VND
Điều chỉnh tồn cuối = 160 × 10.000 = 1.600.000 VND
Tổng chênh được phân bổ = 2.400.000 VND

Giá vốn sau điều chỉnh = 9.600.000 + 800.000 = 10.400.000 VND
Giá trị tồn sau điều chỉnh = 19.200.000 + 1.600.000 = 20.800.000 VND
Tổng sau điều chỉnh = 31.200.000 VND
Kiểm tra: 240 × 130.000 = 31.200.000 VND
~~~

Lượng tồn vẫn là 160 EA. Điều chỉnh giá trị không tạo thêm một lần GI 80 EA. Bài toán cung cấp kết quả giá actual để luyện đối chiếu; không yêu cầu người học suy giá actual từ một dữ liệu thiếu về mua hàng, sản xuất và chênh lệch.

### 14.3. Cách báo cáo rõ ràng

Nên tách ba cột:

| Chỉ tiêu của ca AC | Sơ bộ tại GI | Điều chỉnh đóng kỳ | Sau điều chỉnh |
| --- | ---: | ---: | ---: |
| Giá vốn của phần đã xuất | 9.600.000 | +800.000 | 10.400.000 VND |
| Giá trị tồn cuối | 19.200.000 | +1.600.000 | 20.800.000 VND |
| Lượng tồn cuối | 160 EA | 0 EA | 160 EA |

Không sửa giá trị chứng từ PGI gốc trong báo cáo thành 10.400.000 rồi vẫn cộng thêm 800.000 ở cột điều chỉnh. Phải giữ rõ số gốc và số bổ sung.

Tài liệu SAP về settlement cũng phân biệt revaluation tồn cuối và consumption. Khi kiểm tra một run đóng kỳ, cần xem kết quả và log đúng kỳ, không chỉ số giá đang hiển thị trong master data. [SAP Help — Settlement in Actual Costing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/dff1d353ca9f4408e10000000a174cb4.html)

## 15. Reversal: đối chiếu lượng và giá trị ròng

### 15.1. Không bỏ chứng từ gốc hoặc chứng từ hủy

SAP mô tả goods issue reversal trong LE-SHP tạo chứng từ hủy nhận lượng và giá trị từ GI gốc để ghi ngược. Trong phạm vi tiêu chuẩn được mô tả, reversal áp dụng cho toàn delivery và cần xử lý phụ thuộc billing trước nếu delivery đã được billing. [SAP Help — Goods Issue Reversal](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html)

Khi đối chiếu, giữ cả gốc và hủy, cùng quan hệ tham chiếu. Nếu chỉ xóa dòng GI gốc khỏi bảng làm việc mà không giữ giải thích, người khác không thể tái hiện lịch sử; nếu giữ gốc nhưng bỏ hủy, lượng và giá vốn bị tính cao.

### 15.2. Ca R1: đảo toàn bộ ca A

Ca R1 bắt đầu từ kết quả ca A: đã GI 80 EA, tồn 160 EA, giá trị tồn 19.200.000 VND, giá vốn 9.600.000 VND. Ca chưa billing, không có COGS split hoặc actual costing, không có giao dịch khác. Hàng còn trong quyền kiểm soát kho; nghiệp vụ xác nhận lần GI cần được đảo.

Sau reversal đầy đủ thành công:

~~~text
GI ròng = 80 − 80 = 0 EA
Tồn cuối sau đảo = 160 + 80 = 240 EA
Giá trị tồn sau đảo = 19.200.000 + 9.600.000 = 28.800.000 VND
Giá vốn ròng = 9.600.000 − 9.600.000 = 0 VND
~~~

Bút toán minh họa của reversal trong ca:

~~~text
Nợ TK-TON:                  9.600.000 VND
    Có TK-GV:               9.600.000 VND
~~~

Đây là chiều ghi ngược theo mô hình của ca. Khi hệ thống sử dụng cách thể hiện hoặc thiết lập đảo đặc thù, đọc debit/credit và hiệu ứng ròng thay vì chỉ nhìn dấu của số trên màn hình.

Reversal không tự chứng minh hàng đã di chuyển vật lý về bin cũ. Nếu hàng vẫn ở staging, trạng thái vị trí kho phải tiếp tục được xử lý theo quy trình. Nếu khách đã trả hàng sau giao thật, cần xác định luồng returns phù hợp, không mặc định đó là ca đảo GI nhầm thời điểm.

### 15.3. Ca R2: đảo rồi giao lại 60 EA

Ca R2 tiếp tục R1 sau khi reversal đã hoàn tất. Nghiệp vụ quyết định chỉ giao 60 EA, điều chỉnh delivery và chứng từ kho theo luồng hỗ trợ, rồi PGI lại. Chi phí vẫn là 120.000 VND/EA.

| Nghiệp vụ | Lượng xuất quy ước | Giá vốn quy ước |
| --- | ---: | ---: |
| GI gốc | +80 EA | +9.600.000 VND |
| Reversal | −80 EA | −9.600.000 VND |
| GI mới | +60 EA | +7.200.000 VND |
| Ròng | 60 EA | 7.200.000 VND |

~~~text
Tồn cuối = 240 − 60 = 180 EA
Giá trị tồn cuối = 28.800.000 − 7.200.000 = 21.600.000 VND
~~~

Không báo xuất 140 EA bằng cách cộng hai GI gốc và mới mà bỏ reversal. Không lấy lượng 60 rồi cộng lại 80 ở một báo cáo khác nếu cùng đang đo xuất ròng.

### 15.4. Đúng hệ thống và đúng phạm vi hủy

Trong EWM, dùng chức năng reversal của outbound process đang áp dụng. Không mặc định chức năng hủy ở LE là điểm khởi tạo đúng cho mọi kho phân tán. [SAP Help — Reversal of Goods Issue in EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html)

Tài liệu EWM nêu rằng khi nhiều outbound delivery được post GI chung và có một material document, hủy phải theo toàn material document đó. Vì vậy, trước khi hứa hủy riêng một delivery, cần xác định phạm vi thực tế và các delivery khác cùng bị ảnh hưởng. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002)

Nếu có COGS split, billing hoặc điều chỉnh đóng kỳ liên quan, phải đọc các phụ thuộc và chứng từ đảo tương ứng. Công thức của R1 chỉ áp dụng cho điều kiện đơn giản đã được nêu.

## 16. Ngày ghi sổ, kỳ đối chiếu và thời điểm quan sát

### 16.1. Không trộn các loại ngày

| Loại mốc | Câu hỏi nó phục vụ |
| --- | --- |
| Ngày dự kiến giao/GI | Kế hoạch cần thực hiện khi nào? |
| Ngày GI thực tế trên delivery | Delivery ghi nhận sự kiện xuất theo trường ngày nào? |
| Document date | Chứng từ nguồn được ghi ngày nào? |
| Posting date | Nghiệp vụ được ghi vào ngày và kỳ kế toán nào? |
| Thời điểm nhập/gửi | Người dùng hoặc tích hợp thực hiện yêu cầu lúc nào? |
| Thời điểm nhận cập nhật | Hệ thống đích phản ánh kết quả lúc nào? |
| Reporting date | Báo cáo tồn hoặc giá trị đang lấy đến mốc nào? |

Không giả định mọi trường đều khác nhau; nhiều luồng có thể sao chép hoặc đồng bộ ngày. Điều cần kiểm tra là trường nào đang được dùng cho bộ lọc và cho kỳ kế toán của chứng từ thực tế.

SAP mô tả posting period được xác định từ posting date trong ngữ cảnh ledger và fiscal year variant. Với cấu hình năm tài chính khác giữa ledger, số kỳ cần được diễn giải đúng theo ledger đó. [SAP Help — Alternative Fiscal Year Variant in Inventory Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/bf003bb7255e4303be0e180cc4aa5071.html)

### 16.2. Ca K: ghi sổ về kỳ trước được cho phép

Ca K độc lập dùng 10 EA, chi phí 120.000 VND/EA. Người dùng thao tác ngày 01/12/2026, chứng từ thực tế được ghi posting date 30/11/2026 trong điều kiện hệ thống và chính sách cho phép. C100 dùng năm tài chính theo năm dương lịch.

Giá trị GI là 1.200.000 VND. Khi báo cáo theo posting date, nghiệp vụ thuộc tháng 11. Nếu báo cáo khác lọc theo thời điểm nhập ngày 01/12, cùng nghiệp vụ có thể xuất hiện trong danh sách thao tác tháng 12. Cần giải thích hai tiêu chí ngày trước khi kết luận lệch kỳ.

Không tự đổi posting date để vượt lỗi kỳ đóng. Nếu ngày mong muốn không được phép, nhóm nghiệp vụ và FI phải quyết định cách ghi phù hợp, giữ rõ dấu vết và lý do.

### 16.3. GI và reversal khác kỳ

Giả định riêng: GI 10 EA, 1.200.000 VND được ghi trong tháng 11; reversal cùng lượng và giá trị được ghi tháng 12 theo điều kiện cho phép.

- Báo cáo riêng tháng 11 có giá vốn +1.200.000 VND.
- Báo cáo riêng tháng 12 có giá vốn đảo −1.200.000 VND.
- Báo cáo lũy kế gồm cả hai kỳ có giá vốn ròng bằng 0 cho cặp nghiệp vụ.

Hai báo cáo tháng riêng lẻ không phải cùng phạm vi với báo cáo lũy kế. Đừng ép chúng bằng nhau bằng cách loại chứng từ hủy hoặc chuyển số liệu giữa kỳ trong bảng tính.

## 17. Ma trận tìm nguyên nhân sai lệch

| Quan sát | Kiểm tra trước | Hướng phân tích tiếp theo |
| --- | --- | --- |
| Delivery báo GI nhưng không thấy tồn giảm | Reporting date, nguồn, stock type, GI/reversal và tích hợp | Dựng cầu nối giao dịch theo đúng nguồn |
| Tồn giảm đúng lượng nhưng số tiền khác dự kiến | Price control, price unit, giá đúng kỳ, valuation type | So cơ sở định giá với chứng từ giá trị |
| Giá trị xuất cao gấp 100 | Price unit và đơn vị cơ sở | Xác minh phép quy đổi, không quy ngay cho lỗi SAP |
| Một batch có giá khác batch còn lại | Split valuation và valuation type thực tế | Không suy từ số batch khác nhau |
| Giá bình quân sau nhập khác giá PO mới | Tồn và giá trị trước nhập, các phát sinh | Tái tính theo bình quân đúng thời điểm |
| COGS báo gấp đôi sau split | Tổng dòng Nợ, đối ứng chuyển loại và tập tài khoản | Tính ròng nguồn/đích, không chỉ cộng Nợ |
| COGS tăng sau đóng kỳ nhưng lượng không đổi | Actual costing, consumption revaluation, kỳ và tham chiếu | Tách số cơ sở với điều chỉnh |
| Chứng từ cân đối nhưng sai profit center | Dữ liệu dẫn xuất, nguồn account assignment và thiết kế | Phân tích chiều hạch toán ngoài tổng tiền |
| Không tìm thấy accounting document | Tính liên quan định giá, quyền xem, đường dẫn tham chiếu, hệ thống | Phân biệt không có với không truy xuất được |
| EWM GI xong, LE chưa phản ánh | Thông điệp gửi/nhận, khóa delivery và lỗi | Xác minh hoàn tất tích hợp trước kết luận cuối |
| Tồn ngày sau tăng thay vì giảm | Các giao dịch nhập và điều chỉnh giữa hai ảnh | Không quy mọi thay đổi cho delivery |
| Tài khoản tồn không khớp một vật tư | Tập vật tư, vùng định giá, kỳ và bút toán khác | Thu hẹp hoặc mở rộng về cùng tập dữ liệu |
| Một giá hiện tại không giải thích được GI cũ | Lịch sử giá và chứng từ gốc | Dùng cơ sở tại thời điểm, không nhân giá hôm nay |
| Giá trị bằng 0 | Hàng có định giá không, giá, tiền tệ, quyền và phạm vi | Xác định zero có đúng thiết kế hay là dữ kiện bất thường |
| Timeout sau PGI hoặc reversal | Kết quả thực tế, gốc/hủy, message và trạng thái | Tra trước khi thử gửi lại |

### 17.1. Phân biệt lỗi dữ liệu và khác biệt báo cáo

Ví dụ, một báo cáo dùng giá hiện tại còn báo cáo kia dùng giá trị chứng từ gốc. Hai con số khác nhau có thể do thiết kế chỉ tiêu. Chỉ khi đã thống nhất định nghĩa và phạm vi mới đánh giá kết quả nào không đáp ứng yêu cầu.

Tương tự, một tài khoản tồn kho có nhiều vật tư không thể đối chiếu trực tiếp với tồn của riêng M-A. Cần lấy tập tài khoản hoặc tập vật tư đúng quan hệ, tránh nối nhiều-nhiều rồi làm nhân số tiền.

### 17.2. Khi không tìm thấy chứng từ giá trị

Với ca dự kiến có định giá, lần lượt kiểm tra:

1. PGI có thực sự thành công trong hệ thống ghi sổ không?
2. Người dùng đang xem đúng material document và năm không?
3. Tham chiếu kế toán có nằm ở một chứng từ hoặc hệ thống liên quan khác không?
4. Quyền truy cập có giới hạn dữ liệu giá trị không?
5. Nghiệp vụ/vật tư có nằm trong trường hợp không cập nhật giá trị theo thiết kế không?
6. Có lỗi cập nhật hoặc tích hợp được ghi nhận không?

Không tạo bút toán FI thủ công chỉ vì chưa tìm được chứng từ. Trước hết phải biết hệ thống đã ghi gì để tránh làm giá trị trùng mà quan hệ vật tư vẫn chưa được giải quyết.

### 17.3. Không dùng thay đổi giá để che sai lệch

Nếu tính nhầm giá trị xuất do quên price unit, sửa master price sẽ làm phát sinh vấn đề mới. Nếu dùng nhầm valuation type, điều cần điều tra là nguồn xuất và dữ liệu định giá liên quan. Nếu có lỗi cấu hình tài khoản, sửa một con số trong bảng đối chiếu không giải quyết luồng xác định tài khoản.

Quy tắc xử lý là sửa nguyên nhân ở đúng đối tượng và qua chức năng được hỗ trợ, sau khi xác định phạm vi chứng từ bị ảnh hưởng.

## 18. Bộ bằng chứng và mẫu kết luận

### 18.1. Bằng chứng tối thiểu cho một delivery

| Nhóm | Nội dung phải giữ |
| --- | --- |
| Đầu vào | Delivery/item, lượng cuối, vật tư, nguồn và điều kiện nghiệp vụ |
| Tồn trước/sau | Cùng bộ lọc, đơn vị, reporting date và mốc thời gian |
| Định giá | S/V, giá, price unit, valuation area/type, kỳ liên quan |
| Chứng từ vật tư | Số/năm/item, lượng, đơn vị, movement type, posting date, reversal |
| Chứng từ kế toán | Company code/số/năm, ledger, tiền tệ, tài khoản và chiều Nợ/Có |
| Chiều phân tích | Profit center, segment, đối tượng CO/market segment nếu áp dụng |
| Chứng từ sau | Billing, COGS split, điều chỉnh actual costing hoặc hủy liên quan |
| Tích hợp | Tham chiếu, thời điểm, trạng thái và thông báo lỗi nếu có |
| Giải thích chênh | Công thức, các nghiệp vụ ngoài GI và người phụ trách xử lý |

### 18.2. Mẫu kết luận ca A

~~~text
Phạm vi: D-A item 10, M-A, P100/S100, ledger 0L, VND
Ngày ghi sổ: 20/11/2026
Lượng GI theo chứng từ: 80 EA
Tồn trước/sau: 240 → 160 EA
Các giao dịch khác trong khoảng: không có
Cơ sở giá: S, 12.000.000 VND/100 EA
Giá trị GI kỳ vọng/thực tế: 9.600.000 / 9.600.000 VND
Tồn giá trị trước/sau: 28.800.000 → 19.200.000 VND
Giá vốn ròng: 9.600.000 VND
Reversal, COGS split, actual costing: chưa phát sinh trong ca
Chiều phân tích: kiểm tra PC-A và các trường được yêu cầu
Kết luận: khớp lượng và giá trị trong phạm vi, ghi tham chiếu bằng chứng
~~~

Một kết luận có giới hạn rõ ràng hữu ích hơn khẳng định “tất cả số liệu đúng”. Nếu chưa kiểm tra mapping profit center thì không đánh dấu phần đó đã đạt.

### 18.3. Giao việc liên phân hệ

Kho xác nhận hàng và nguồn thực tế; SD/shipping xác nhận delivery và quyết định giao; MM phụ trách cơ sở tồn và chứng từ vật tư; FI/CO phân tích tài khoản, định giá và giá vốn; nhóm tích hợp xử lý thông điệp theo tham chiếu. Một sai lệch có thể cần nhiều nhóm, nhưng mỗi bước tiếp theo phải có người chịu trách nhiệm cụ thể.

## 19. Ma trận kiểm thử chức năng đề xuất

Các ca dưới đây là tiêu chí thiết kế kiểm thử. Bài học không xác nhận đã thực thi chúng trên hệ thống SAP. Dùng môi trường đào tạo có cấu hình và dữ liệu phù hợp; các ca độc lập phải được thiết lập riêng.

| Mã | Tiền điều kiện và hành động | Kết quả cần kiểm chứng |
| --- | --- | --- |
| TC01 | Ca A, GI 80 EA, S 120.000 VND/EA | Tồn 160 EA, giảm giá trị và COGS 9.600.000 VND |
| TC02 | Ca A nhập 4 BOX, quy đổi 20 EA/BOX | Material document biểu diễn tương đương 80 EA, không tính hai lần |
| TC03 | Dùng giá 12.000.000/100 EA để lập kỳ vọng | Phát hiện phép tính sai nếu quên price unit |
| TC04 | Ca A có hai batch 50/30 và item chính 80 | Tổng xuất 80 EA, không phải 160 EA |
| TC05 | Ca B có nhập 25, GI 80, xuất nội bộ 5 và chuyển 10 | S100 cuối 170, S200 cuối 10, P100 cuối 180 EA |
| TC06 | So COGS của D-B với giảm tồn ròng của ca B | Phân biệt 9.600.000 COGS với 7.200.000 giảm tồn ròng |
| TC07 | Ca V, nhập trước GI | Giá trước GI 140.000, GI 8.400.000, tồn 12.600.000 VND |
| TC08 | Ca SV xuất D 30 và I 20 | Giá trị GI 5.700.000 VND, giữ đúng valuation type |
| TC09 | Ca CS có chứng từ split minh họa | Tổng COGS ròng 9.600.000, không cộng thành 19.200.000 VND |
| TC10 | Tổng COGS đúng nhưng cost component khác thiết kế | Phát hiện sai mapping/nguồn dữ liệu, không chỉ kiểm tổng |
| TC11 | Tổng tiền đúng nhưng profit center sai | Kết luận chưa đạt chiều phân tích |
| TC12 | Ca AC có điều chỉnh actual costing đã cho | COGS sau điều chỉnh 10.400.000; tồn giá trị 20.800.000 VND |
| TC13 | Ca R1 reversal đầy đủ | GI ròng 0; tồn 240 EA; giá vốn ròng 0 |
| TC14 | Ca R2 ghi lại GI 60 | GI ròng 60; tồn 180 EA; COGS 7.200.000 VND |
| TC15 | GI tháng 11, reversal tháng 12 theo ca kỳ | Hai báo cáo tháng khác nhau, lũy kế cặp nghiệp vụ bằng 0 |
| TC16 | Timeout sau gửi PGI | Xác minh kết quả trước khi gửi lại; không kết luận từ timeout |
| TC17 | EWM hoàn tất nguồn nhưng LE còn thông điệp lỗi | Xác định rõ bước chưa đồng bộ và kết quả khi xử lý xong |
| TC18 | Báo cáo GL gồm nhiều vật tư, đối chiếu riêng M-A | Phát hiện khác phạm vi trước khi báo lỗi |
| TC19 | Ca hàng không định giá được xác nhận riêng | Đánh giá theo thiết kế cập nhật lượng/giá trị của ca, không ép có COGS |
| TC20 | Một giá thay đổi sau ngày GI | Đối chiếu GI cũ bằng chứng từ/cơ sở lịch sử, không lấy giá hiện tại |

Mỗi ca cần lưu đầu vào, kết quả mong đợi, kết quả thực tế và khóa bằng chứng. Nếu cấu hình thực tế khác tiền điều kiện, ghi rõ khác biệt rồi điều chỉnh ca hoặc đánh giá thiết kế. Không gọi một hành vi là lỗi chỉ vì nó khác ví dụ đơn giản trong bài.

## 20. Bài tập tự luyện

Hãy làm phần đề trước khi xem đáp án. Không cộng số liệu của các ca A, B, V, SV, CS, AC, R hoặc K vào cùng một sổ tồn.

1. Ca A có giá chuẩn 12.000.000 VND cho 100 EA. Tính chi phí một EA, giá trị tồn đầu 240 EA và giá trị GI 80 EA.

2. Ca A xuất B-A 50 EA từ tồn 140, B-B 30 EA từ tồn 100. Tính tồn cuối từng batch và tổng. Vì sao hai batch không cần có hai đơn giá trong ca này?

3. Ca A có entry quantity 4 BOX với 20 EA/BOX và base quantity 80 EA. Nếu báo cáo cộng 4 + 80 thành 84, sai ở đâu?

4. Ca A có giá bán giả định 200.000 VND/EA. Một người tính giá vốn 16.000.000 VND. Hãy đưa kết quả đúng và giải thích dữ liệu nào bị dùng nhầm.

5. Chứng từ ca A cân đối Nợ/Có 9.600.000 VND nhưng profit center là PC-B trong khi đề bài yêu cầu PC-A. Có thể kết luận PGI đã được kiểm chứng đầy đủ không?

6. Ca B có tồn đầu S100 240 EA, nhập 25, PGI khách 80, xuất dùng nội bộ 5 và chuyển sang S200 10. Tính S100, S200 và tổng P100 cuối. Có thể lấy lượng P100 giảm ròng làm lượng PGI D-B không?

7. Tính giá trị tồn cuối ca B với chi phí cố định 120.000 VND/EA. Vì sao mức giảm giá trị tồn ròng khác COGS 9.600.000 VND của delivery?

8. Ca V có tồn 100 EA trị giá 12.000.000 VND và nhập 50 EA trị giá 9.000.000 VND. Tính moving average trước GI 60 EA, giá trị GI và giá trị tồn cuối.

9. Nếu dùng giá nhập mới nhất 180.000 VND/EA thay moving average trong ca V, giá trị GI bị tính cao hơn bao nhiêu? Cần tra dữ liệu nào để giải thích?

10. Ca SV có D 100 EA giá 90.000 và I 100 EA giá 150.000. Xuất D 30 và I 20. Tính giá trị GI, tồn cuối và giá trị tồn cuối.

11. Một người tính 50 EA của ca SV nhân giá bình quân toàn tồn đầu 120.000 VND/EA. Chỉ ra chênh lệch và nguyên nhân.

12. Ca CS có giá vốn gốc 9.600.000 VND và chứng từ split ghi Nợ ba tài khoản đích tổng 9.600.000, Có tài khoản nguồn 9.600.000. Tổng COGS ròng là bao nhiêu? Vì sao không lấy tổng mọi dòng Nợ?

13. Ca AC có 80 EA đã xuất, 160 EA tồn cuối, giá sơ bộ 120.000 và giá actual được cho là 130.000 VND/EA. Tính điều chỉnh consumption, điều chỉnh tồn và hai số sau điều chỉnh.

14. Trong ca AC, lượng tồn vẫn 160 EA nhưng giá trị tồn tăng 1.600.000 VND. Có phải hệ thống đã nhập thêm hàng không? Nêu bằng chứng cần kiểm tra.

15. Ca R1 đảo toàn bộ GI 80 EA của ca A, không có nghiệp vụ khác. Tính GI ròng, giá vốn ròng, lượng và giá trị tồn sau đảo.

16. Ca R2 có GI 80, reversal 80, GI mới 60. Tính lượng xuất ròng và COGS ròng ở chi phí 120.000 VND/EA. Nếu chỉ cộng GI gốc và mới thì sai bao nhiêu EA?

17. Ca K có GI 10 EA, 1.200.000 VND ghi sổ tháng 11 và reversal cùng lượng, giá trị ghi sổ tháng 12. Nêu COGS trong mỗi tháng và lũy kế hai tháng cho cặp nghiệp vụ.

18. Người dùng nhấn PGI tại hệ thống kho rồi bị timeout. Sau đó một bên báo GI hoàn tất, bên kia vẫn chưa cập nhật. Nêu trình tự kiểm tra trước khi thực hiện lại.

19. Một báo cáo tài khoản tồn có giá trị 500.000.000 VND cho nhiều vật tư; báo cáo M-A còn 19.200.000 VND. Chỉ từ hai số đó có thể kết luận sai lệch 480.800.000 VND không? Cần thống nhất phạm vi nào?

20. Bạn được yêu cầu xác minh PGI nhưng chỉ nhận ảnh delivery “completed” và ảnh tổng tồn hôm sau. Hãy lập danh sách dữ liệu cần bổ sung để kết luận về lượng, giá trị và COGS, kể cả trường hợp có reversal hoặc split.

## 21. Đáp án và gợi ý tự đối chiếu

1. Chi phí 120.000 VND/EA. Giá trị đầu 28.800.000 VND. Giá trị GI 9.600.000 VND. Cả hai phép nhân phải chia giá chuẩn cho price unit 100.

2. B-A còn 90 EA; B-B còn 70 EA; tổng 160 EA. Ca A không có split valuation và đề bài quy định cùng cơ sở giá chuẩn cho M-A.

3. Hai số đo cùng lượng bằng hai đơn vị. 4 BOX = 80 EA; không cộng chúng. Phải quy đổi về đơn vị thống nhất và giữ một cách biểu diễn cho cùng nghiệp vụ.

4. COGS đúng theo dữ kiện là 9.600.000 VND. 16.000.000 VND là lượng nhân giá bán, không phải chi phí định giá của ca.

5. Chưa đầy đủ. Tổng tiền đúng nhưng chiều tổ chức sai so với yêu cầu. Cần xác định nguồn dẫn xuất/assignment và cách sửa qua quy trình được hỗ trợ.

6. S100 = 170 EA; S200 = 10 EA; P100 = 180 EA. Plant giảm ròng 60 EA, gồm cả các nghiệp vụ khác; PGI D-B vẫn là 80 EA theo chứng từ.

7. Tồn cuối 21.600.000 VND. Giảm tồn ròng 7.200.000 VND phản ánh nhập thêm 3.000.000, PGI 9.600.000 và xuất nội bộ 600.000 VND. Chuyển trong plant không đổi tổng giá trị theo giả định.

8. Giá bình quân 140.000 VND/EA. GI 8.400.000 VND. Tồn cuối 90 EA, giá trị 12.600.000 VND. Giá trị trước GI phải gồm tồn đầu và nhập.

9. Phép tính sai cho GI 10.800.000 VND, cao hơn 2.400.000 VND. Cần xem giá trị và lượng trước GI, giao dịch nhập, price control và chứng từ giá trị; không chỉ lấy giá PO mới nhất.

10. GI D 2.700.000 cộng I 3.000.000 = 5.700.000 VND. Tồn D 70 EA, I 80 EA, tổng 150 EA. Giá trị cuối D 6.300.000 cộng I 12.000.000 = 18.300.000 VND.

11. Kết quả dùng giá chung là 6.000.000 VND, cao hơn 300.000 VND. Cơ cấu xuất D/I khác cơ cấu toàn tồn đầu; phải tính theo valuation type của hàng thực xuất.

12. COGS ròng 9.600.000 VND. Tổng Nợ của hai chứng từ là 19.200.000 nhưng chứng từ split có Có tài khoản nguồn 9.600.000 để chuyển loại. Phải tính ròng trên đúng tập tài khoản.

13. Điều chỉnh consumption 800.000 VND; điều chỉnh tồn 1.600.000 VND. COGS sau điều chỉnh 10.400.000 VND; giá trị tồn 20.800.000 VND. Tổng chênh phân bổ 2.400.000 VND.

14. Không thể kết luận có nhập hàng. Ca mô tả điều chỉnh giá trị không kèm lượng. Kiểm tra kết quả actual costing, chứng từ adjustment, phạm vi kỳ và danh sách material movement để xác nhận lượng không đổi.

15. GI ròng 0 EA; COGS ròng 0; tồn 240 EA, giá trị 28.800.000 VND. Chứng từ gốc và hủy vẫn giữ trong lịch sử.

16. Xuất ròng 60 EA, COGS ròng 7.200.000 VND. Cộng hai GI mà bỏ hủy cho 140 EA, cao hơn thực ròng 80 EA.

17. Tháng 11 có +1.200.000 VND; tháng 12 có −1.200.000 VND; lũy kế hai tháng bằng 0 cho cặp nghiệp vụ. Số liệu tháng và lũy kế có phạm vi thời gian khác nhau.

18. Tra delivery và kết quả GI tại nguồn; tìm material document, chứng từ hủy nếu có và thời điểm; kiểm tra khóa tham chiếu, thông điệp gửi/nhận và lỗi ở đích; xác định nghiệp vụ đã ghi tới đâu rồi mới quyết định xử lý lại. Timeout không đủ để kết luận thất bại.

19. Không. Hai báo cáo có tập vật tư khác nhau. Cần thống nhất vật tư, valuation area, company code, tài khoản, ledger, tiền tệ, ngày/kỳ và các điều chỉnh. Chênh số học chưa phải chênh nghiệp vụ.

20. Bổ sung delivery/item và lượng cuối, material document số/năm/item, nguồn xuất, batch/valuation type, đơn vị và quy đổi; tồn trước/sau cùng bộ lọc; giao dịch khác; S/V, giá và price unit; chứng từ kế toán với ledger/currency/account/assignment; reversal, COGS split và actual costing nếu có; trạng thái tích hợp cùng thời điểm. Sau đó lập cầu nối lượng, giá trị và chi phí ròng.

## 22. Tài liệu tham khảo

Các nguồn được dùng theo phạm vi sản phẩm và phiên bản của trang tài liệu. Khi áp dụng, chọn đúng release và cấu hình của hệ thống, đặc biệt với EWM, actual costing và COGS split.

1. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9).
2. [SAP Help — Displaying Goods Issue Documents](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/f91bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).
3. [SAP Help — Valuation Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/585eb6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).
4. [SAP Help — Price Control](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/6a5eb6531de6b64ce10000000a174cb4.html).
5. [SAP Help — Price Control and Material Price Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/5af1d353ca9f4408e10000000a174cb4.html).
6. [SAP Help — Basic Concepts of Price Control](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168424.html).
7. [SAP Help — Material Valuation](https://help.sap.com/docs/SUPPORT_CONTENT/stools/3363506413.html).
8. [SAP Help — Stock - Single Material](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/b8e0c165c62e445190fd8997dc5a49b0.html?ai=true).
9. [SAP Help — Material Documents Overview](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/6cb7d3af780a4cf2934f2bf485ab72b7.html?locale=en-US).
10. [SAP Learning — Inventory Management and Physical Inventory](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/defining-inventory-management-and-physical-inventory-1).
11. [SAP Help — Valuation with Moving Average Price](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/bbd9b6ce0be14516ad7868da0982024a.html).
12. [SAP Help — Splitting the Cost of Goods Sold](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/2dd0c7548342b109e10000000a423f68.html).
13. [SAP Help — Manage COGS Splits](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/dbf3a5fef3d64760862e789a26f34109.html).
14. [SAP Help — Revaluation of Single-Level Consumption](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/adf0d353ca9f4408e10000000a174cb4.html?version=2022.3_UPA).
15. [SAP Help — Settlement in Actual Costing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/dff1d353ca9f4408e10000000a174cb4.html).
16. [SAP Help — Goods Issue Reversal, LE-SHP](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html).
17. [SAP Help — Reversal of Goods Issue, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html).
18. [SAP Help — Outbound Delivery Order, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002).
19. [SAP Help — Alternative Fiscal Year Variant in Inventory Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/bf003bb7255e4303be0e180cc4aa5071.html).
