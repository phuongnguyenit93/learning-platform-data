# Picking, packing và goods issue trong chuỗi xử lý giao hàng

## 1. Mục tiêu và phạm vi bài học

Trong chương **Giao hàng và vận chuyển** của SAP Functional, picking, packing và goods issue là ba hoạt động liên quan chặt chẽ nhưng xác nhận ba sự kiện khác nhau. Picking xác nhận hàng đã được lấy để phục vụ giao hàng. Packing mô tả hàng được đặt trong đơn vị đóng gói nào. Post Goods Issue, viết tắt PGI, ghi nhận nghiệp vụ xuất hàng trên hệ thống theo chứng từ giao hàng.

Người làm chức năng cần giải thích được vì sao một delivery đã tạo vẫn chưa thể xuất kho, vì sao đã có pallet nhưng picking chưa hoàn tất, và vì sao số lượng giảm trên sổ tồn có thể khác số hàng đang nằm ở khu vực xuất. Cách xử lý bắt đầu từ chứng từ, số lượng và bằng chứng thực tế, sau đó mới xác định ứng dụng hoặc giao dịch cần sử dụng.

Sau bài học, người học có thể:

- Phân biệt số lượng đặt hàng, số lượng delivery, số lượng đã pick, đã pack và đã xuất.
- Chọn luồng xử lý phù hợp với giao hàng không liên quan quản lý kho, classic WM hoặc EWM.
- Kiểm tra batch, serial number, Handling Unit và đơn vị tính trước khi PGI.
- Đối chiếu giao hàng với chứng từ vật tư và bút toán giá trị của nghiệp vụ xuất.
- Xử lý short pick, sai đóng gói, PGI nhầm và cập nhật tích hợp chưa hoàn thành.
- Thiết kế bằng chứng kiểm thử để phân biệt lỗi thực thi kho, dữ liệu chủ, cấu hình và kế toán.

Bài dùng các tình huống đào tạo độc lập. Mã chứng từ, vật tư, giá và giờ xử lý đều là dữ liệu giả định. Không cộng dồn các nhánh hoặc ca độc lập. Các bước nghiệp vụ áp dụng theo phạm vi hệ thống được nêu; tên ứng dụng, quyền truy cập và khả năng tự động hóa phải đối chiếu với phiên bản và cấu hình thực tế.

## 2. Ba câu hỏi khác nhau trong cùng một chuyến giao

| Hoạt động | Câu hỏi được trả lời | Bằng chứng chính cần xem | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| Picking | Đã lấy đúng hàng, đúng lượng từ nguồn kho để giao chưa? | Xác nhận lấy hàng, số lượng thực tế, batch/serial; chứng từ kho nếu có | Hàng đã đóng gói hoàn chỉnh hoặc đã xuất trên sổ |
| Packing | Hàng nào nằm trong kiện nào, theo cấu trúc đóng gói nào? | Nội dung HU, cấu trúc cha con, nhãn và kiểm đếm thực tế | Hàng đã PGI hoặc khách đã nhận |
| Goods issue | Nghiệp vụ xuất của delivery đã được hạch toán thành công chưa? | Trạng thái goods movement, chứng từ vật tư, ngày ghi sổ và chứng từ giá trị liên quan | Hóa đơn đã phát hành, công nợ đã thu hoặc giao hàng vật lý đã hoàn thành |

SAP mô tả picking là hoạt động chuẩn bị hàng theo yêu cầu về số lượng, thời gian và chất lượng; các item liên quan picking cần được pick đầy đủ trước khi PGI trong luồng tiêu chuẩn được trình bày. Điều này yêu cầu người vận hành đối chiếu lượng delivery với lượng pick, thay vì chỉ nhìn chứng từ đã tồn tại. [SAP Learning — Delivery and Shipping Process](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/describing-the-delivery-and-shipping-process-step_b8c0ea01-ccac-4ff6-8ee7-8aeaddac72ac)

Ví dụ, delivery yêu cầu 80 EA. Nhân viên đã lấy 70 EA, đóng 60 EA vào ba thùng, còn 10 EA tại bàn đóng gói. Trạng thái nghiệp vụ thực tế là thiếu 10 EA cho delivery và còn 10 EA đã pick nhưng chưa pack. Không thể dùng số 80 trong delivery để kết luận 80 EA đã được lấy. Cũng không thể dùng ba nhãn thùng đã in để kết luận toàn bộ giao hàng đã đóng gói.

### 2.1. Chuỗi tổng quát và các nhánh thực thi

~~~mermaid
flowchart TD
    A["Sales order và nhu cầu giao"] --> B["Outbound delivery"]
    B --> C{"Mô hình thực thi kho"}
    C --> D["Không liên quan WM: lấy hàng và ghi nhận lượng pick theo ứng dụng phù hợp"]
    C --> E["Classic WM: transfer order và xác nhận kho"]
    C --> F["EWM: outbound delivery order, warehouse task và xác nhận"]
    D --> G["Kiểm tra lượng, batch, serial và đóng gói theo yêu cầu"]
    E --> G
    F --> G
    G --> H["Staging hoặc loading nếu quy trình yêu cầu"]
    H --> I["Kiểm tra điều kiện PGI"]
    I --> J["Post Goods Issue"]
    J --> K["Đối chiếu chứng từ vật tư, giá trị và cập nhật liên phân hệ"]
    K --> L["Billing theo điều kiện của quy trình"]
~~~

Sơ đồ mô tả các điểm kiểm soát, không quy định mọi hệ thống phải có cùng thứ tự màn hình. Một số kho pick vào HU, một số đóng gói ở work center sau picking; staging và loading có thể có xác nhận riêng. Hãy xác định thiết kế thực thi trước khi dùng sơ đồ để xây dựng kịch bản thao tác.

### 2.2. Các từ thường bị dùng lẫn

- **Delivery quantity:** lượng nằm trên item giao hàng tại thời điểm đang xem.
- **Picked quantity:** lượng lấy hàng đã được ghi nhận theo mô hình thực thi.
- **Packed quantity:** lượng vật tư được gán vào nội dung đóng gói, phải quy đổi về cùng đơn vị để so sánh.
- **Handling Unit, HU:** đơn vị kết hợp hàng và vật liệu đóng gói, có mã nhận diện riêng.
- **PGI:** thao tác ghi sổ goods issue; phải xác nhận kết quả, không chỉ xác nhận đã nhấn nút.
- **Actual goods issue date:** ngày xuất thực tế trên chứng từ; cần phân biệt với ngày dự kiến, ngày chứng từ và thời điểm người dùng thao tác.
- **Document flow:** quan hệ tham chiếu giữa các chứng từ; không thay thế việc đọc số lượng, trạng thái hủy và ngày ghi sổ của từng chứng từ.

## 3. Xác định ai thực thi kho trước khi chọn cách thao tác

### 3.1. Giao hàng không liên quan warehouse management

Trong phạm vi **non-warehouse-relevant deliveries** được SAP mô tả, người dùng có thể duy trì picked quantity qua ứng dụng Change Outbound Delivery hoặc Pick Outbound Delivery. Khi picking hoàn tất, lượng pick và lượng delivery khớp nhau thì mới chuyển sang PGI theo điều kiện của luồng đó. [SAP Help — Maintaining Picked Quantity](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/fe551035d77f4351998002fff9deb714.html)

Điểm kiểm soát là người dùng ghi lại lượng đã lấy thực tế. Việc nhập một con số không tạo ra hàng vật lý. Nếu nhân viên đếm được 70 EA, nhập 80 EA để hệ thống cho PGI sẽ làm mất khả năng truy vết phần thiếu.

### 3.2. Classic WM hoặc lean WM

Classic WM dùng transfer order trong những quy trình tương ứng. Tạo transfer order thể hiện công việc được giao; xác nhận transfer order ghi nhận kết quả lấy hàng và chênh lệch. Hai thời điểm này phải được phân biệt khi giải thích trạng thái WM và picking. [SAP Help — Goods Issue Processing with Reference to Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8aa7bf532e64b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002)

Nếu có transfer order 80 EA nhưng chỉ xác nhận được 70 EA, việc chuyển hàng chưa hoàn tất theo yêu cầu ban đầu. Nhóm vận hành phải xử lý chênh lệch và quyết định giao đủ hoặc giao thiếu hợp lệ. Không coi số lượng trên lệnh chưa xác nhận là lượng đã hoàn thành.

### 3.3. Extended Warehouse Management

EWM dùng các đối tượng như outbound delivery order, warehouse task và warehouse order. Warehouse task ghi công việc di chuyển cụ thể; warehouse order có thể nhóm công việc để thực thi. Khi phân tích picking cần đọc nhiệm vụ và kết quả xác nhận, cùng quan hệ với item delivery.

Outbound delivery order chứa dữ liệu phục vụ điều phối quá trình xuất; trong phạm vi chức năng của tài liệu SAP, các hành động gồm picking, loading, điều chỉnh lượng giao và goods issue. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002)

Không dùng cách nhập picked quantity của giao hàng non-WM để thay thế xác nhận warehouse task trong EWM. Nếu nhiệm vụ kho còn mở, cần xác định hàng đã di chuyển thật hay chưa, nhiệm vụ nào chưa được xác nhận và hệ thống nào đang sở hữu bước xử lý. Sửa số ở delivery mà bỏ qua chứng từ kho có thể tạo hai mô tả khác nhau cho cùng lô hàng.

### 3.4. Bảng quyết định ban đầu

| Câu hỏi | Cần xác định | Hệ quả khi kiểm tra |
| --- | --- | --- |
| Plant và storage location nào cấp hàng? | Đúng nguồn hàng của item | Tránh xem tồn ở nguồn khác |
| Storage location có liên quan quản lý kho không? | Mô hình kho đang áp dụng | Chọn đúng chứng từ thực thi |
| Delivery đã phân phối sang hệ thống kho chưa? | Hệ thống và trạng thái phân phối | Tránh xử lý song song ở hai nơi |
| Có chứng từ công việc kho nào? | Transfer order hoặc WT và tham chiếu item | Phân biệt được kế hoạch với xác nhận |
| Ai có quyền PGI và reversal? | Vai trò, nơi phát sinh hành động | Chọn đúng điểm khởi tạo nghiệp vụ |
| Luồng có cập nhật bất đồng bộ không? | Trạng thái gửi, nhận và lỗi | Đánh giá được dữ liệu trễ giữa hai hệ thống |

Kết luận kiến trúc nên được ghi trong hồ sơ ca kiểm thử. Một câu như “EWM quản lý storage location E001; picking và GI thực thi tại EWM, LE nhận cập nhật” hữu ích hơn chỉ ghi “kho có vấn đề”.

## 4. Đọc trạng thái theo từng hoạt động và từng item

Trạng thái tổng thể giúp lọc danh sách công việc. Kết luận nguyên nhân cần đi xuống item, batch split, HU và chứng từ kho liên quan. Một item hoàn tất không chứng minh các item khác cũng hoàn tất; trạng thái header cũng không diễn giải đầy đủ một tình huống có nhiều mức cấu trúc.

| Quan sát | Có thể kết luận | Cần kiểm tra thêm |
| --- | --- | --- |
| Delivery đã tạo và có số chứng từ | Có yêu cầu giao được lưu | Picking, packing, goods movement, block |
| Picking hoàn tất | Công việc picking thuộc phạm vi đó được ghi nhận hoàn tất | Đúng batch/serial, chất lượng, đóng gói và PGI |
| Packing hoàn tất | Hệ thống đánh giá packing theo phạm vi và cấu hình hiện tại | Nội dung HU, cấp cha con, số lượng thực tế |
| Loading hoàn tất | Hoạt động loading đã được xác nhận theo luồng | PGI, đồng bộ và chứng từ vật tư |
| Goods issue hoàn tất | Có kết quả xử lý GI cần đối chiếu | Chứng từ gốc, ngày ghi sổ, reversal và lượng thực |
| Billing hoàn tất | Hoạt động lập hóa đơn đạt trạng thái tương ứng | Hóa đơn có bị hủy không; công nợ có được thanh toán không |

SAP mô tả picking status và trạng thái hoạt động WM riêng biệt trong tài liệu Shipping. Vì vậy, khi có quản lý kho, xem picked quantity cùng trạng thái công việc kho giúp tránh đánh đồng việc đã giao nhiệm vụ với việc đã lấy xong. [SAP Help — Picking Status](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/901bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.25)

Một bản ghi nhận tốt là: “Item 10 yêu cầu 80 EA, WT đã xác nhận 70 EA, 10 EA thiếu được ghi nhận trong xác nhận; packing mới có 60 EA; chưa có material document GI.” Mô tả này cho phép người khác tái hiện tình trạng mà không phụ thuộc vào màu biểu tượng trên một màn hình.

### 4.1. Quan hệ số lượng cần dùng đúng thời điểm

Đối với một item đơn giản, quy đổi về cùng đơn vị cơ sở:

~~~text
Chênh lệch picking = Lượng delivery hiện hành − Lượng pick đã xác nhận
Chưa đóng gói trong phần đã pick = Lượng pick − Lượng pack hợp lệ
Lượng giao thực theo GI = Tổng lượng GI gốc − Tổng lượng GI đã đảo
~~~

Các công thức chỉ có nghĩa khi các số cùng vật tư, cùng phạm vi item và cùng thời điểm. Không lấy lượng HU ở cấp pallet cộng với lượng ở các thùng con rồi so sánh với delivery. Không dùng tổng hàng đã pick của nhiều delivery để giải thích một item riêng.

Chỉ số “chưa giao” cũng cần định nghĩa. Lượng của đơn hàng chưa nằm trong delivery khác với lượng chưa được PGI. Một đơn 100 EA có delivery 80 EA chưa GI có thể còn 20 EA chưa phân bổ vào delivery, đồng thời chưa có EA nào được xuất theo GI. Đó là hai chỉ tiêu khác nhau, không phải báo cáo mâu thuẫn.

## 5. Dữ liệu và điều kiện cần chuẩn bị

### 5.1. Ma trận kiểm tra trước khi thực thi

| Nhóm dữ liệu | Nội dung cần xác nhận | Sai lệch thường gặp | Bằng chứng nên lưu |
| --- | --- | --- | --- |
| Delivery item | Vật tư, lượng, đơn vị tính, tham chiếu order, tính liên quan picking/packing | Thao tác trên nhầm item hoặc lượng cũ | Số delivery, item và màn hình chi tiết |
| Nguồn kho | Plant, storage location, warehouse number; nguồn bin nếu có | Tồn có ở nơi khác nhưng được hiểu là có thể pick | Nguồn hàng trên delivery và chứng từ kho |
| Loại tồn | Tồn được phép lấy cho nghiệp vụ, trạng thái chất lượng, stock category | Có tổng tồn nhưng tồn không đủ điều kiện xuất | Dữ liệu tồn có cùng tiêu chí lọc |
| Batch | Lô đúng vật tư, nguồn tồn và điều kiện giao | Lấy đúng lượng nhưng sai lô | Batch trên xác nhận và item giao |
| Serial | Số lượng mã, tính duy nhất, mã đúng hàng thật và trạng thái hợp lệ | Trùng mã hoặc thiếu mã cho một đơn vị | Danh sách serial đối chiếu quét thực tế |
| Đơn vị tính | EA, BOX, KG và tỷ lệ quy đổi đang dùng | Nhập 4 BOX thành 4 EA | Đơn vị gốc, đơn vị thao tác, hệ số |
| Đóng gói | Loại bao bì, sức chứa, trọng lượng, nội dung HU và yêu cầu khách | HU có nhãn nhưng nội dung không đúng | Cấu trúc HU và biên bản kiểm đếm |
| Thời gian | Ngày GI thực tế, ngày ghi sổ, kỳ kế toán và thời điểm cập nhật | Ghi về ngày không hợp lệ hoặc sai kỳ | Giá trị ngày đã chọn và kết quả hệ thống |
| Chặn và quyền | Delivery block, yêu cầu nghiệp vụ khác, quyền thao tác | Lỗi được suy thành thiếu tồn | Thông báo đầy đủ và kiểm tra có căn cứ |
| Tích hợp | Trạng thái gửi/nhận, lỗi hàng đợi hoặc thông điệp liên quan | EWM đã xong, LE chưa cập nhật | Khóa tham chiếu, thời điểm và thông báo lỗi |

Dữ liệu chủ quyết định cách hệ thống diễn giải giao dịch, nhưng dữ liệu chủ đúng không đủ để chứng minh giao dịch đúng. Serial profile có thể được thiết lập hợp lệ trong khi người dùng quét nhầm thiết bị. Tỷ lệ 1 BOX = 20 EA có thể đúng trong master data nhưng người dùng lại chọn đơn vị EA khi ghi số lượng 4.

### 5.2. Kiểm tra đơn vị tính bằng ví dụ

Giả định vật tư M-A có đơn vị cơ sở EA và tỷ lệ giao hàng cố định 1 BOX = 20 EA:

~~~text
Delivery 4 BOX = 80 EA
Pick 3,5 BOX = 70 EA về mặt quy đổi
Thiếu 0,5 BOX = 10 EA
~~~

Phép quy đổi không tự cho phép dùng lượng lẻ BOX trên mọi màn hình. Có thể kho chỉ cho xác nhận EA hoặc quy trình yêu cầu giao nguyên thùng. Khi đó quyết định nghiệp vụ cần giải quyết đơn vị giao và cách đóng gói trước khi ghi nhận. “Quy đổi được” và “được phép giao như vậy” là hai tiêu chí riêng.

Trọng lượng không mặc nhiên thay thế số lượng. Với hàng đếm theo EA, cân nặng là một kiểm tra hỗ trợ. Nếu quy trình dùng đơn vị song song hoặc cân thực tế, thiết kế xác định số lượng phải được làm rõ riêng; không áp công thức BOX cố định của ví dụ cho mọi vật tư.

## 6. Thực hiện picking với số lượng thực tế

### 6.1. Trình tự kiểm soát

1. Xác định đúng delivery, item, nguồn kho và hệ thống thực thi.
2. Kiểm tra lượng còn phải lấy, đơn vị thao tác, batch và serial nếu có.
3. Tạo hoặc nhận công việc lấy hàng theo mô hình kho.
4. Lấy hàng thật; kiểm tra vật tư, chất lượng, lượng và mã nhận diện.
5. Ghi nhận kết quả thực tế, kể cả lượng thiếu hoặc chênh lệch.
6. Đối chiếu kết quả xác nhận với delivery và trạng thái công việc.
7. Chuyển hàng sang bước tiếp theo theo luồng kho; xử lý ngoại lệ còn mở trước PGI.

Trong classic WM, câu hỏi là transfer order nào đã được tạo và phần nào đã xác nhận. Trong EWM, câu hỏi tương tự được đặt cho warehouse task và quan hệ của nó với item. Ở luồng non-WM, bằng chứng có thể là kết quả kiểm đếm và lượng pick được duy trì trực tiếp trong ứng dụng phù hợp. Không dùng một loại bằng chứng để thay cho loại còn lại.

### 6.2. Short pick: thiếu khi lấy hàng

Giả định delivery 80 EA, công việc kho yêu cầu 80 EA nhưng thực tế chỉ lấy được 70 EA. Có ít nhất hai hướng nghiệp vụ độc lập:

| Hướng | Điều phải giải quyết | Trạng thái mục tiêu trước PGI |
| --- | --- | --- |
| Lấy bù 10 EA | Nguồn hàng hợp lệ, nhiệm vụ bổ sung nếu cần, xác nhận đủ lượng | Delivery 80 EA và pick 80 EA |
| Giao thiếu 10 EA | Quyền giao một phần, cam kết với khách, cập nhật lượng delivery và chứng từ kho đúng luồng | Delivery 70 EA và pick 70 EA |

Hướng giao thiếu phải giữ được phần nhu cầu còn lại theo chính sách của đơn hàng. Không tự đặt cờ hoàn tất để làm biến mất 10 EA thiếu. Nếu có quy tắc hoàn tất giao hàng, tolerance hoặc thỏa thuận đóng phần còn lại, cần ghi rõ đó là một quyết định riêng.

Việc điều chỉnh delivery không phải cách sửa sai kiểm kê. Nếu bin được ghi có 80 EA nhưng chỉ có 70 EA thật, cần xử lý chênh lệch tồn theo quy trình được phép. Delivery được giảm về 70 EA giải quyết lượng giao lần này; nó không tự giải thích hoặc hợp thức hóa 10 EA thiếu trong tồn kho.

### 6.3. Overpick và hàng lấy nhầm

Khi nhân viên lấy 85 EA cho delivery 80 EA, không mặc định xuất cả 85 EA. Phải quyết định trả 5 EA về nguồn hoặc điều chỉnh giao tăng nếu nghiệp vụ, tồn và cấu hình cho phép. Trong mọi trường hợp, lượng xác nhận, lượng delivery và lượng hàng đưa đi phải có cùng cách giải thích.

Nếu lấy đúng 80 EA nhưng sai batch, chênh lệch tổng lượng bằng 0 vẫn chưa đạt yêu cầu. Kiểm tra số lượng chỉ là một lớp; nhận diện hàng, điều kiện lô và truy xuất nguồn gốc là các lớp khác. Việc sửa cần đi qua đúng chứng từ công việc hoặc quan hệ batch của mô hình kho, đồng thời sửa hàng vật lý.

### 6.4. Lấy hàng chưa đồng nghĩa giảm tổng tồn theo PGI

Di chuyển từ bin lấy hàng sang khu staging có thể thay đổi vị trí tồn trong kho. Trong ca đào tạo bán hàng tồn kho thông thường của bài, số lượng tồn IM dùng để tính xuất vẫn chỉ giảm theo nghiệp vụ GI, không giảm thêm một lần chỉ vì đã pick.

Vì vậy, phải ghi rõ phạm vi của báo cáo. “Bin A giảm 70 EA” có thể là kết quả di chuyển nội bộ; “tồn plant giảm 70 EA do GI” là một kết quả khác. Cộng cả hai như hai lần xuất ra ngoài sẽ tính trùng lượng.

## 7. Batch split và serial number

### 7.1. Batch split: cộng đúng cấp dữ liệu

Giả định một delivery có item chính M-A, lượng 80 EA, được thực thi bằng hai batch:

| Cấp | Dòng | Batch | Lượng biểu diễn |
| --- | --- | --- | ---: |
| Item chính | 10 | Tổng cho M-A | 80 EA |
| Dòng chi tiết batch | 900001 | B-A | 40 EA |
| Dòng chi tiết batch | 900002 | B-B | 40 EA |

Lượng giao M-A là 80 EA. Không cộng 80 + 40 + 40 thành 160 EA. Khi đối chiếu batch, dùng 40 + 40. Khi đối chiếu tổng vật tư, dùng 80 hoặc tổng chi tiết 80, tùy mục đích và cấu trúc dữ liệu được xác định.

Batch split tạo các item chi tiết mang thông tin lô trong quy trình giao hàng được SAP mô tả. Người phân tích phải giữ quan hệ cha con khi tổng hợp. [SAP Help — Goods Issue Processing with Reference to Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8aa7bf532e64b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002)

Nếu nhánh giao thiếu chỉ giao 70 EA, chẳng hạn B-A = 40 và B-B = 30, tổng chi tiết phải khớp lượng delivery sau điều chỉnh. Không giữ dòng tổng 80 rồi coi việc đã pick đủ hai dòng con 40 và 30 là đã hoàn tất yêu cầu 80.

### 7.2. Serial: đúng số lượng chưa đủ, phải đúng từng đơn vị

Ca độc lập S dùng vật tư M-B, giao 3 EA, yêu cầu mỗi EA có một serial duy nhất. Danh sách thực tế là S001, S002, S003. Kiểm tra cần trả lời:

- Có đủ ba mã không?
- Ba mã có khác nhau không?
- Chúng thuộc đúng M-B và đúng ba thiết bị đang giao không?
- Mã có phù hợp yêu cầu xác định trước và trạng thái trong hệ thống không?
- Nếu đóng gói, mã có gắn đúng HU chứa thiết bị không?

Danh sách S001, S002, S002 có ba dòng nhưng chỉ có hai mã duy nhất; không đạt điều kiện của ca này. Danh sách S001, S002, S999 có ba mã duy nhất nhưng vẫn sai nếu S999 thuộc thiết bị khác.

Trong EWM, serial được xác định trước có thể chi phối việc tạo và xác nhận pick WT. SAP nêu rằng khi WT dùng serial đã xác định trước của outbound delivery order, người dùng chỉ xác nhận những mã đó; không tùy ý thay bằng mã khác trong WT. [SAP Help — Specifying Serial Numbers for Warehouse Task Creation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/afc9cb53ad377114e10000000a174cb4.html)

Không áp nguyên tắc “ba EA phải có ba serial” cho vật tư không được quản lý theo serial. Yêu cầu và thời điểm ghi nhận serial phụ thuộc profile và thiết kế quy trình. Ca S đã nêu rõ yêu cầu để người học có thể tự đối chiếu mà không suy đoán cấu hình.

## 8. Packing: quản lý nội dung kiện, không chỉ số nhãn

### 8.1. HU và cấu trúc đóng gói

Một HU kết hợp vật liệu đóng gói và hàng chứa bên trong, có mã nhận diện riêng; HU có thể lồng vào HU khác. Dữ liệu HU có thể gồm số lượng, vật tư, trọng lượng, kích thước và trạng thái. [SAP Help — Handling Unit](https://help.sap.com/docs/SAP_ERP/248c3cdd7e6548999a7f5b95118f4522/f81ab8535c39b44ce10000000a174cb4.html?locale=en-us)

Trong thực hành, phải phân biệt:

- Bao bì: ví dụ vật tư thùng CARTON-20.
- HU cụ thể: ví dụ thùng có mã HU-C01.
- Nội dung: ví dụ HU-C01 chứa M-A, batch B-A, 20 EA.
- Cấu trúc: ví dụ bốn thùng được đặt trong pallet HU-P01.

CARTON-20 là mã loại bao bì trong ví dụ. HU-C01 là một kiện cụ thể. Bốn thùng dùng cùng loại bao bì vẫn phải phân biệt được từng HU khi quy trình quản lý chúng riêng.

~~~mermaid
flowchart TD
    P["HU-P01: pallet"]
    P --> C1["HU-C01: 20 EA M-A"]
    P --> C2["HU-C02: 20 EA M-A"]
    P --> C3["HU-C03: 20 EA M-A"]
    P --> C4["HU-C04: 20 EA M-A"]
~~~

Cấu trúc trên có năm đối tượng HU nếu tính cả pallet và thùng, nhưng chỉ có 80 EA M-A. Nếu báo cáo yêu cầu “số kiện ngoài cùng”, đáp án là một pallet. Nếu yêu cầu “số thùng”, đáp án là bốn. Nêu định nghĩa trước khi so sánh số kiện giữa packing list, carrier và báo cáo kho.

### 8.2. Phân biệt packing bắt buộc và tùy chọn

Không phải item nào trong mọi quy trình cũng phải được pack đầy đủ trước PGI. Yêu cầu phụ thuộc cấu hình, loại hàng, quy định vận hành và cam kết khách hàng. Khi viết kịch bản kiểm thử, cần nêu rõ packing là điều kiện bắt buộc của ca hay chỉ là thông tin hỗ trợ.

Nếu ca yêu cầu đóng gói đầy đủ, tổng lượng hợp lệ trong nội dung HU phải khớp lượng thực giao tại cấp vật tư/batch cần kiểm soát. Nếu packing tùy chọn, việc hệ thống cho PGI khi chưa có HU không tự chứng minh thiết kế sai. Tuy vậy, các yêu cầu vật lý về an toàn, nhãn và giao nhận vẫn cần được thực hiện theo quy trình đã định.

SAP mô tả packing instruction có thể được dùng để tạo đề xuất HU tự động. Đề xuất cần được phân biệt với kết quả đóng gói thực tế mà nhân viên đã kiểm tra. [SAP Help — Packaging Logistics](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f340785101c548c9beeda9284efd18a0/97e8c353b677b44ce10000000a174cb4.html)

Một kế hoạch bốn thùng, mỗi thùng 20 EA, chưa chứng minh thùng thứ tư đã được đóng đủ. Nếu thực tế chỉ có 70 EA, HU-C04 có thể chứa 10 EA trong nhánh cho phép thùng lẻ. Không ghi 20 EA chỉ để giữ đúng mẫu đề xuất.

### 8.3. Các phép kiểm tra nội dung HU

| Tiêu chí | Cách kiểm tra trong ca đào tạo | Ví dụ sai cần phát hiện |
| --- | --- | --- |
| Vật tư | Đối chiếu từng dòng nội dung với hàng đã quét | Thùng của M-A bị gán M-B |
| Lượng | Tổng nội dung ở cấp lá, cùng đơn vị tính | Ba thùng 20 EA bị hiểu là 80 EA |
| Batch | Khớp lượng từng lô thực tế | HU ghi B-A nhưng chứa hàng B-B |
| Serial | Mã thuộc đúng thiết bị trong đúng HU | Serial bị gán vào thùng khác |
| Quan hệ cha con | Mỗi HU con thuộc cấu trúc đúng | Một thùng được liệt kê hai lần khi tổng hợp |
| Sức chứa | Khớp giới hạn bao bì đã định | Thùng tối đa 20 EA nhưng chứa 25 EA |
| Trọng lượng | Tách hàng, tare và tổng trọng lượng | Cộng tare pallet hai lần |
| Nhãn | Mã nhãn khớp HU và nội dung hiện hành | Dùng nhãn trước khi thay hàng |

Điều kiện cấp pallet không thay cho kiểm tra cấp thùng. Một pallet đúng tổng 80 EA vẫn có thể chứa hai lô bị đặt sai thùng nếu nhãn từng thùng phục vụ truy xuất lô.

### 8.4. Ví dụ trọng lượng và tránh cộng trùng

Giả định riêng cho phép tính:

- M-A có khối lượng tịnh 2 kg/EA.
- Mỗi thùng rỗng nặng 1 kg, tối đa 20 EA.
- Pallet rỗng nặng 10 kg, chứa được bốn thùng.
- Không có tấm chèn, dây đai hoặc vật liệu phụ khác trong phép tính.
- Nhánh giao đủ dùng bốn thùng, mỗi thùng chứa 20 EA.

~~~text
Hàng tịnh = 80 × 2 = 160 kg
Tare thùng = 4 × 1 = 4 kg
Gross mỗi thùng đầy = 20 × 2 + 1 = 41 kg
Gross pallet = 4 × 41 + 10 = 174 kg
~~~

Có thể tính 160 + 4 + 10 = 174 kg hoặc 4 × 41 + 10 = 174 kg. Không cộng thêm 160 kg vào 174 kg vì lượng hàng đã nằm trong gross pallet.

Nếu nhánh giao 70 EA vẫn dùng bốn thùng với lượng 20, 20, 20, 10 EA:

~~~text
Hàng tịnh = 70 × 2 = 140 kg
Gross ba thùng đầy = 3 × 41 = 123 kg
Gross thùng lẻ = 10 × 2 + 1 = 21 kg
Gross pallet = 123 + 21 + 10 = 154 kg
~~~

Trọng lượng lý thuyết trong bài không thay kết quả cân thực tế nếu quy trình yêu cầu cân. Khi chênh cân, cần kiểm tra bao bì phụ, dữ liệu tare, số hàng, đơn vị khối lượng và thiết bị cân trước khi tự sửa lượng vật tư.

### 8.5. Bao bì có thể có nghiệp vụ riêng

HU thể hiện nội dung đóng gói; dòng hàng bao bì có thể phát sinh riêng theo thiết kế. SAP nêu khả năng tạo delivery item cho packaging materials khi cần. [SAP Help — Packaging Logistics](https://help.sap.com/docs/SAP_ERP/15f6005df5a343d096f63b554e47e14a/97e8c353b677b44ce10000000a174cb4.html)

Vì vậy, không suy từ việc có pallet trong HU rằng luôn có doanh thu pallet, và cũng không suy rằng mọi bao bì đều không có xuất tồn. Khi triển khai, xác định riêng bao bì có quản lý tồn, định giá, tính phí, hoàn trả hay theo dõi ở đối tác không.

Để cô lập phép tính hàng bán, ca chính của bài chỉ tính số lượng và giá trị tồn của M-A. Bao bì được giả định không tạo dòng xuất tồn hoặc billing riêng trong ca này. Đây là giả định đào tạo, không phải đặc tính chung của HU.

## 9. Điểm sẵn sàng giao và thời điểm PGI

### 9.1. Danh sách kiểm tra trước khi ghi sổ

Trước PGI, người phụ trách cần xác nhận:

1. Đúng delivery, item và bên nhận hàng.
2. Lượng delivery là lượng được phép giao và khớp lượng thực tế đã chuẩn bị.
3. Picking của các item liên quan đã hoàn tất theo mô hình kho.
4. Batch và serial đúng yêu cầu; không có mã thiếu, trùng hoặc sai đối tượng.
5. Packing, nhãn, staging hoặc loading đã đáp ứng yêu cầu của ca.
6. Nguồn tồn và loại tồn phù hợp; không lấy một tồn ở nơi khác để giải thích tồn của item.
7. Không còn chặn hoặc lỗi bắt buộc xử lý.
8. Ngày GI và ngày ghi sổ đúng kỳ, đúng sự kiện đã được phép ghi nhận.
9. Người dùng có quyền và đang thao tác tại hệ thống chịu trách nhiệm.
10. Các cập nhật tích hợp cần thiết đã hoàn tất hoặc đạt điều kiện cho bước tiếp theo.

Một danh sách kiểm tra có giá trị khi mỗi điểm có bằng chứng hoặc kết quả cụ thể. Câu “đã kiểm tra tất cả” không giúp tìm nguyên nhân khi chứng từ sau đó bị đảo do sai serial.

### 9.2. Ready for Shipping trong phạm vi EWM được hỗ trợ

Trong quy trình EWM có thiết lập cập nhật sớm delivery trước GI, việc đặt trạng thái **Ready for Shipping** sau picking và packing có thể cập nhật lượng, batch và dữ liệu HU sang Delivery Management trước khi PGI. SAP cũng nêu các điều kiện có thể ngăn đặt trạng thái, chẳng hạn picking chưa xong, thiếu serial hoặc packing chưa đầy đủ. [SAP Help — Update Delivery in Delivery Management Before Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html)

Ready for Shipping không phải bằng chứng đã phát sinh GI. Trong một ca có cập nhật sớm, LE có thể đã biết cấu trúc HU cuối cùng nhưng chưa có chứng từ vật tư xuất. Nếu một thùng bị hỏng sau khi đặt Ready, cần xử lý theo luồng đảo readiness và sửa tương ứng của chức năng được hỗ trợ; không giữ trạng thái sẵn sàng với dữ liệu đã biết là sai.

Không giả định tính năng này tồn tại hoặc được bật cho mọi mô hình EWM. Khi tài liệu vận hành của dự án dùng từ “ready”, cần xác định đó là trạng thái chuẩn nào, ở đối tượng nào, hay chỉ là thuật ngữ vận hành nội bộ.

### 9.3. PGI thành công phải được kiểm tra bằng kết quả

Sau khi thực hiện PGI, đọc lại delivery và chứng từ liên quan. Tối thiểu cần biết trạng thái goods movement, số chứng từ vật tư, lượng, ngày ghi sổ và việc cập nhật hệ thống đích nếu có tích hợp.

Nếu màn hình bị timeout, trạng thái kết quả là **chưa xác định**, không phải tự động thất bại. Tra cứu bằng delivery và dấu thời gian trước khi chạy lại. Một yêu cầu đã được xử lý ở phía máy chủ có thể chưa trả về màn hình; nhấn lại mà không kiểm tra có thể làm khó việc phân tích nhật ký và các xử lý liên quan.

## 10. Tác động của PGI và đối chiếu với tài chính

Trong luồng bán hàng tồn kho được SAP minh họa, PGI cập nhật lượng tồn, nhu cầu giao hàng và các chứng từ liên quan. Giá trị xuất căn cứ chi phí vật tư; PGI cũng cập nhật document flow và khả năng xử lý billing theo điều kiện của quy trình. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9)

### 10.1. Ba lớp đối chiếu

| Lớp | Câu hỏi cần trả lời | Khóa đối chiếu quan trọng |
| --- | --- | --- |
| Giao hàng | Đã xuất cho delivery nào, item nào và lượng bao nhiêu? | Delivery, item, batch, lượng và trạng thái GI |
| Tồn kho | Material document ghi nhận nguồn hàng và lượng xuất nào? | Chứng từ vật tư/năm, dòng, vật tư, plant, storage location |
| Giá trị | Giá trị xuất được hạch toán vào đâu và ngày nào? | Chứng từ kế toán, tham chiếu nguồn, tài khoản, tiền tệ, kỳ |

Một material document có thể có nhiều dòng. Một nghiệp vụ có thể tạo quan hệ chứng từ phức tạp hơn ví dụ đơn giản. Không áp quy tắc mọi delivery luôn tương ứng đúng một chứng từ vật tư hoặc một chứng từ kế toán.

### 10.2. Bút toán minh họa có điều kiện

Với hàng bán từ tồn kho được định giá, trong ví dụ đơn giản dùng chi phí 120.000 VND/EA, PGI 80 EA được minh họa:

~~~text
Nợ Giá vốn hàng bán:     9.600.000 VND
    Có Hàng tồn kho:    9.600.000 VND

Giá trị xuất = 80 EA × 120.000 VND/EA
~~~

Tên và số tài khoản thực tế phụ thuộc xác định tài khoản, cấu hình, loại nghiệp vụ và mô hình định giá. Không áp bút toán này nguyên xi cho hàng không định giá, hàng đặc biệt hoặc mọi loại stock transfer. Trong hệ thống thật, đối chiếu chứng từ được tạo và các chiều hạch toán như profit center, segment hoặc đối tượng CO nếu áp dụng.

Giá bán 200.000 VND/EA trong ca đào tạo phục vụ tính doanh số giả định. Không dùng 80 × 200.000 = 16.000.000 VND làm giá trị giảm tồn của ca dùng chi phí 120.000 VND/EA.

### 10.3. PGI, billing và thu tiền là các sự kiện riêng

Sau PGI của ca chính, chưa có hóa đơn nào được tạo. Không ghi Nợ phải thu/Có doanh thu chỉ từ việc đã GI. Khi billing được thực hiện và chuyển sang kế toán theo điều kiện phù hợp, các chứng từ tiếp theo cần được đối chiếu riêng. Thu tiền là một bước khác nữa.

Đối với quy trình có billing trước GI hoặc tích hợp đặc thù, thứ tự có thể khác ca chính. Điều vẫn phải giữ là bằng chứng nào chứng minh xuất tồn, bằng chứng nào chứng minh billing và bằng chứng nào chứng minh thanh toán.

## 11. Tình huống thực hành chính: delivery 80 EA nhưng mới pick 70 EA

### 11.1. Dữ kiện chung

Doanh nghiệp đào tạo bán M-A từ tồn kho. Ca này dùng luồng **non-warehouse-relevant delivery** để tập trung vào quan hệ số lượng; các biến thể WM/EWM được tách ở mục sau. Hệ thống cho phép ghi nhận batch phù hợp. Không có serial cho M-A.

| Thuộc tính | Dữ kiện của ca |
| --- | --- |
| Sales order | SO-A, một item M-A, đặt 100 EA |
| Outbound delivery | D-A, lượng ban đầu 80 EA |
| Nguồn | Plant P100, storage location S100 |
| Tồn trước xử lý | 150 EA M-A, toàn bộ thuộc phạm vi tồn được dùng trong ca |
| Chi tiết tồn ban đầu | Batch B-A: 90 EA; batch B-B: 60 EA |
| Giá vốn giả định | 120.000 VND/EA, không thay đổi trong ca |
| Giá bán giả định | 200.000 VND/EA, chưa xét thuế, chiết khấu hoặc cước |
| Quy đổi | 1 BOX = 20 EA; mọi phép đối chiếu cuối dùng EA |
| Đóng gói | Bắt buộc đầy đủ theo quy tắc đào tạo của ca |
| Bao bì | Thùng tối đa 20 EA; cho phép thùng lẻ; bốn thùng đặt trên một pallet |
| Trọng lượng | M-A: 2 kg/EA; tare thùng: 1 kg; tare pallet: 10 kg |
| Chứng từ sau | Chưa có billing; chưa có GI hoặc reversal khi bắt đầu |
| Giả định khác | Không có giao dịch nhập, xuất, kiểm kê hoặc thay đổi giá khác |
| Phần đơn hàng còn lại | Được giữ mở; không có cờ hoặc quyết định đóng phần chưa giao |

150 EA là tổng tồn của M-A trong phạm vi được đối chiếu, bao gồm cả hàng đang được chuẩn bị giao. Số lượng theo bin hoặc theo khu vực staging có thể thay đổi do di chuyển nội bộ nhưng không được tính thành một lần xuất IM bổ sung.

Hai nhánh A và B dưới đây đều bắt đầu từ cùng trạng thái T0. Chúng là hai phương án thay thế. Kết quả GI của nhánh A không được cộng vào nhánh B.

### 11.2. Trạng thái T0 cần chẩn đoán

Tại T0:

- Delivery D-A vẫn là 80 EA.
- Hàng đã pick: B-A = 40 EA và B-B = 30 EA, tổng 70 EA.
- Hàng đã pack: HU-C01 chứa B-A 20 EA, HU-C02 chứa B-A 20 EA, HU-C03 chứa B-B 20 EA.
- Còn B-B 10 EA đã pick nhưng chưa pack.
- Chưa tạo HU-C04 chứa hàng; chưa có PGI.
- Nhân viên báo 10 EA chưa lấy được từ vị trí lấy hàng ban đầu. Báo cáo này chưa xác định thiếu tồn tổng thể; nhóm kho còn phải kiểm tra nguồn cấp hợp lệ.

~~~text
Thiếu picking so với delivery = 80 − 70 = 10 EA
Đã pick nhưng chưa pack = 70 − 60 = 10 EA
Chưa pack so với delivery = 80 − 60 = 20 EA
GI ròng = 0 EA
Tồn IM của ca = 150 EA
~~~

20 EA chưa pack so với delivery gồm hai phần khác nhau: 10 EA đã pick nhưng chưa pack và 10 EA chưa pick. Nếu giao nhiệm vụ “đóng thêm 20 EA” mà không nói rõ nguồn, nhân viên có thể tìm một số lượng chưa hề được lấy hoặc xác nhận.

Số lượng của đơn hàng tại T0 cũng cần hai cách nhìn:

| Chỉ tiêu | Tính toán | Kết quả |
| --- | --- | ---: |
| Chưa phân bổ vào delivery hiện hành | 100 − 80 | 20 EA |
| Chưa xuất theo GI | 100 − 0 | 100 EA |
| Lượng còn phải pick của D-A | 80 − 70 | 10 EA |

Trạng thái giao trên order có thể phản ánh việc đã tạo delivery, tùy trường đang đọc. Bằng chứng PGI vẫn phải lấy từ goods movement và chứng từ phát sinh.

### 11.3. Yêu cầu người học thực hiện trước khi đọc phần tự đối chiếu

1. Chỉ ra ba chênh lệch lượng tại T0 và nguồn dữ liệu của từng số.
2. Giải thích vì sao không thể PGI 80 EA chỉ bằng việc nhập picked quantity thành 80.
3. Với nhánh giao đủ, xác định cần lấy thêm bao nhiêu, từ batch nào theo dữ kiện bổ sung dưới đây.
4. Với nhánh giao thiếu, xác định lượng delivery sau điều chỉnh, số thùng và lượng trong từng thùng.
5. Tính tồn, giá trị tồn và giá trị xuất của từng nhánh.
6. Xác định lượng SO-A còn chưa giao theo GI và lượng chưa phân bổ sau khi đã điều chỉnh delivery.
7. Đề xuất bằng chứng cần lưu trước và sau PGI.
8. Nếu thiếu kết quả trả về màn hình khi nhấn PGI, xác định bước tiếp theo.

Dữ kiện bổ sung cho nhánh A: nhóm kho xác nhận có thể lấy hợp lệ thêm B-B 10 EA, không cần thay giá hoặc nguồn stock của ca. Dữ kiện bổ sung cho nhánh B: nghiệp vụ chấp thuận giao một phần 70 EA, cho phép thùng cuối chứa 10 EA và giữ 30 EA của SO-A còn mở.

### 11.4. Tự đối chiếu nhánh A: lấy bù và giao đủ 80 EA

Quyết định là giữ D-A 80 EA. Nhóm kho lấy thêm B-B 10 EA, kiểm tra đúng lô và ghi nhận picking thực tế. Kết quả picking là B-A 40 EA và B-B 40 EA.

10 EA B-B đã pick từ T0 được đóng cùng 10 EA B-B vừa lấy bù vào HU-C04. Nội dung cuối:

| HU thùng | Batch | Lượng M-A | Net hàng | Tare | Gross thùng |
| --- | --- | ---: | ---: | ---: | ---: |
| HU-C01 | B-A | 20 EA | 40 kg | 1 kg | 41 kg |
| HU-C02 | B-A | 20 EA | 40 kg | 1 kg | 41 kg |
| HU-C03 | B-B | 20 EA | 40 kg | 1 kg | 41 kg |
| HU-C04 | B-B | 20 EA | 40 kg | 1 kg | 41 kg |
| Tổng thùng | B-A + B-B | 80 EA | 160 kg | 4 kg | 164 kg |

Bốn thùng nằm trong pallet HU-P01, tare 10 kg. Gross ngoài cùng là 174 kg. Không cộng thêm một lượng 80 EA ở cấp pallet vào 80 EA ở cấp thùng.

Trước PGI:

~~~text
Delivery = 80 EA
Pick = 80 EA
Pack hợp lệ = 80 EA
Batch giao = B-A 40 EA + B-B 40 EA
GI ròng = 0 EA
Tồn IM trước PGI = 150 EA
~~~

Sau PGI thành công 80 EA, với tất cả giả định giữ nguyên:

~~~text
Tồn cuối B-A = 90 − 40 = 50 EA
Tồn cuối B-B = 60 − 40 = 20 EA
Tồn cuối M-A = 50 + 20 = 70 EA

Giá trị xuất = 80 × 120.000 = 9.600.000 VND
Giá trị tồn cuối = 70 × 120.000 = 8.400.000 VND
Kiểm tra giá trị = 18.000.000 − 9.600.000 = 8.400.000 VND

SO-A chưa giao theo GI = 100 − 80 = 20 EA
Chưa phân bổ vào delivery = 100 − 80 = 20 EA
~~~

Bút toán minh họa của nhánh A là Nợ giá vốn 9.600.000 VND, Có tồn kho 9.600.000 VND. Do ca chưa billing, 80 × 200.000 = 16.000.000 VND chỉ là giá trị bán giả định của phần hàng, chưa phải bằng chứng doanh thu đã ghi nhận.

### 11.5. Tự đối chiếu nhánh B: chấp thuận giao 70 EA

Nhánh B quay lại T0, không dùng 10 EA lấy bù của nhánh A. Sau chấp thuận giao một phần, lượng D-A được điều chỉnh hợp lệ về 70 EA; chi tiết batch phải thể hiện B-A 40 EA và B-B 30 EA. Phần thiếu 10 EA so với delivery ban đầu không bị xóa khỏi cam kết đơn hàng.

Nhân viên đóng 10 EA B-B đã pick vào HU-C04. Ca cho phép thùng lẻ, nên cấu trúc cuối là:

| HU thùng | Batch | Lượng M-A | Gross thùng |
| --- | --- | ---: | ---: |
| HU-C01 | B-A | 20 EA | 41 kg |
| HU-C02 | B-A | 20 EA | 41 kg |
| HU-C03 | B-B | 20 EA | 41 kg |
| HU-C04 | B-B | 10 EA | 21 kg |
| Tổng thùng | B-A + B-B | 70 EA | 144 kg |

Cộng tare pallet 10 kg, gross ngoài cùng là 154 kg. Số thùng vẫn là bốn, nhưng lượng giao thấp hơn nhánh A 10 EA. Đây là lý do số HU không thể thay cho số lượng hàng.

Trước PGI, delivery = pick = pack = 70 EA. Sau PGI thành công:

~~~text
Tồn cuối B-A = 90 − 40 = 50 EA
Tồn cuối B-B = 60 − 30 = 30 EA
Tồn cuối M-A = 80 EA

Giá trị xuất = 70 × 120.000 = 8.400.000 VND
Giá trị tồn cuối = 80 × 120.000 = 9.600.000 VND
Kiểm tra giá trị = 18.000.000 − 8.400.000 = 9.600.000 VND

SO-A chưa giao theo GI = 100 − 70 = 30 EA
Chưa phân bổ vào delivery sau điều chỉnh = 100 − 70 = 30 EA
~~~

Bút toán minh họa là Nợ giá vốn 8.400.000 VND, Có tồn kho 8.400.000 VND. Giá trị bán giả định của 70 EA là 14.000.000 VND; phần 30 EA còn lại tương ứng 6.000.000 VND theo giá bán giả định không đổi. Các số bán này không được cộng vào giá trị xuất tồn.

### 11.6. So sánh hai phương án

| Chỉ tiêu sau PGI | Nhánh A: lấy bù | Nhánh B: giao thiếu hợp lệ |
| --- | ---: | ---: |
| Lượng delivery cuối | 80 EA | 70 EA |
| Tổng lượng pick | 80 EA | 70 EA |
| Tổng lượng pack | 80 EA | 70 EA |
| GI ròng | 80 EA | 70 EA |
| Tồn M-A cuối | 70 EA | 80 EA |
| Giá trị xuất | 9.600.000 VND | 8.400.000 VND |
| Giá trị tồn cuối | 8.400.000 VND | 9.600.000 VND |
| SO-A chưa giao theo GI | 20 EA | 30 EA |
| Số thùng | 4 | 4 |
| Số pallet ngoài cùng | 1 | 1 |
| Gross pallet | 174 kg | 154 kg |
| Billing trong ca | Chưa tạo | Chưa tạo |

Không có phương án “PGI 80 nhưng chỉ đưa đi 70” trong kết quả hợp lệ của ca. Nếu đã ghi như vậy, hệ thống và thực tế đang lệch nhau; cần xử lý sai sót và bằng chứng, không coi 10 EA chênh là một khoản làm tròn.

## 12. Biến thể thực hành theo kiến trúc kho

Các biến thể này sử dụng cùng logic số lượng 80/70 để kiểm tra cách thực thi. Chúng độc lập với sổ tồn của hai nhánh trên.

### 12.1. Biến thể W: classic WM

Dữ kiện: transfer order được tạo cho 80 EA, nhưng mới có kết quả xác nhận 70 EA. Delivery chưa GI.

Người học cần thu thập số transfer order, các item có tham chiếu delivery, lượng mục tiêu, lượng xác nhận và thông tin chênh lệch. Không kết luận “picking hoàn tất 80” từ lượng được yêu cầu trên transfer order.

Nếu được lấy bù, thực hiện theo quy trình bổ sung/điều chỉnh kho được cấu hình và xác nhận đúng thực tế. Nếu giao 70 EA, việc giảm delivery và xử lý công việc kho phải nhất quán. Đừng chỉ sửa delivery rồi bỏ lại một công việc 10 EA còn có thể được người khác thực hiện.

Tiêu chí cuối của biến thể là không có công việc thừa chưa được giải thích; số lượng delivery, xác nhận kho và hàng đưa đi thống nhất. Bài không quy định một chuỗi transaction cố định cho mọi thiết lập WM.

### 12.2. Biến thể E: EWM

Dữ kiện: outbound delivery order yêu cầu 80 EA, pick WT mới xác nhận 70 EA, 10 EA còn phải xử lý. Packing mới có 60 EA và chưa có GI.

Cần tách ba nhóm việc: giải quyết 10 EA picking còn thiếu, đóng gói 10 EA đã pick nhưng còn ngoài HU, và xác nhận/cập nhật lượng giao cuối theo luồng EWM–LE. Nếu nhóm kho chọn giao 70 EA, phải xử lý nhiệm vụ mở, lượng delivery và dữ liệu HU theo quy trình hỗ trợ, rồi xác nhận hệ thống đích nhận đúng thay đổi.

Nếu EWM đã ghi nhận hoàn tất bước kho nhưng LE chưa phản ánh, phải xác định thông điệp cập nhật đang chờ hay lỗi. Không tạo thêm một delivery mới để “làm lại” trước khi biết trạng thái của delivery hiện tại.

### 12.3. Biến thể R: đã Ready for Shipping nhưng hỏng thùng

Dữ kiện: trong quy trình EWM có cập nhật sớm được hỗ trợ, 80 EA đã pick và pack, Ready for Shipping đã cập nhật sang LE. Trước GI, HU-C04 bị hỏng bao bì; số hàng bên trong không mất.

Mục tiêu là thay bao bì và cập nhật lại cấu trúc, nhãn, trọng lượng, readiness theo chức năng của quy trình. Số lượng hàng có thể vẫn là 80 EA, nhưng dữ liệu HU và bằng chứng giao nhận phải phản ánh kiện mới. Không dùng ảnh nhãn cũ làm bằng chứng cuối.

Nếu sau khi kiểm đếm phát hiện hàng hỏng hoặc mất, đó không còn chỉ là thay bao bì. Phải quyết định lượng hàng đạt điều kiện giao, xử lý hàng không đạt và cập nhật picking/packing/delivery tương ứng trước khi GI.

## 13. Ngoại lệ: đọc triệu chứng trước khi chọn cách sửa

Một thông báo lỗi là điểm bắt đầu để điều tra. Nó không tự xác định mọi nguyên nhân. Ví dụ “không đủ tồn” có thể liên quan sai nguồn, sai loại tồn, batch không hợp lệ hoặc giao dịch khác đã tiêu thụ lượng còn lại.

| Triệu chứng | Kiểm tra ưu tiên | Hướng xử lý có căn cứ | Cách làm cần tránh |
| --- | --- | --- | --- |
| Delivery 80, pick 70 | Xác nhận thực tế và việc thiếu 10 EA | Lấy bù hoặc giảm lượng giao hợp lệ | Nhập pick 80 khi chỉ lấy 70 |
| Có tồn 150 nhưng không pick được | Plant, storage location, batch, loại tồn, nguồn bin | Xác định tồn có thực sự đáp ứng item | Chuyển mọi loại tồn thành khả dụng để thử |
| Đã tạo lệnh kho nhưng chưa PGI được | Lượng đã xác nhận, công việc còn mở | Hoàn tất hoặc xử lý công việc theo thực tế | Coi lệnh đã tạo là đã xác nhận |
| Packing thiếu 10 EA | Nội dung HU và lượng đã pick | Đóng phần đã lấy hoặc sửa dữ liệu sai | Tạo thêm HU rỗng để tăng số kiện |
| HU đúng tổng nhưng sai batch | Dòng nội dung từng HU và nhãn vật lý | Sửa hàng, dữ liệu lô và nhãn theo quy trình | Chỉ đối chiếu tổng vật tư |
| Thiếu serial | Profile, số mã, tính duy nhất và hàng thật | Bổ sung đúng mã hoặc xử lý lại nguồn hàng | Dùng mã giả hoặc mã của hàng khác |
| Không cho PGI trong kỳ | Ngày ghi sổ, kỳ mở và quyền liên quan | Phối hợp với nhóm tài chính theo chính sách | Đổi ngày chỉ để vượt lỗi |
| Block còn hiệu lực | Loại block, phạm vi và người có thẩm quyền | Giải quyết nguyên nhân chặn | Gỡ block mà không có quyết định nghiệp vụ |
| EWM đã GI, LE chưa cập nhật | Tham chiếu, thông điệp, lỗi và thời gian | Sửa lỗi tích hợp rồi xử lý lại đúng thông điệp | PGI thêm từ LE để ép khớp |
| Timeout sau PGI | Document flow, material document, trạng thái hai phía | Xác định kết quả trước khi gửi lại | Mặc định lần trước thất bại |
| Số tồn không giảm như dự kiến | Phạm vi báo cáo, GI gốc và reversal | Đối chiếu giao dịch ròng trong cùng khoảng thời gian | Chỉ so hai ảnh tổng tồn khác bộ lọc |
| Không đảo GI được | Billing, phạm vi chứng từ, hệ thống sở hữu, HU và trạng thái sau | Chọn đúng luồng reversal và phụ thuộc | Sửa bảng trạng thái trực tiếp |

### 13.1. Phân loại để giao đúng người phụ trách

- **Sai thực thi:** hàng lấy, đếm, quét hoặc đóng gói không khớp thực tế. Nhóm kho xác nhận và sửa nghiệp vụ.
- **Sai dữ liệu chủ:** đơn vị tính, thông tin bao bì, serial profile hoặc dữ liệu vật tư không phù hợp. Chủ dữ liệu và nhóm chức năng xác định phạm vi ảnh hưởng.
- **Sai cấu hình:** điều kiện picking/packing, xác định tài khoản, movement type hoặc hành vi tích hợp không đúng thiết kế. Nhóm chức năng phân tích theo kịch bản tái hiện.
- **Lỗi tích hợp:** bên nguồn và bên nhận không thống nhất do thông điệp chờ hoặc lỗi. Nhóm tích hợp phối hợp với chủ nghiệp vụ, giữ nguyên khóa tham chiếu.
- **Vướng tài chính:** kỳ ghi sổ, tài khoản, định giá hoặc chứng từ kế toán. Nhóm FI/CO và chức năng logistics cùng đối chiếu chứng từ nguồn.

Việc phân loại là một giả thuyết làm việc. Chỉ chốt nguyên nhân sau khi bằng chứng xác nhận. “Lỗi EWM” quá rộng nếu chưa chỉ ra WT nào, lượng nào và thông điệp nào.

### 13.2. Hồ sơ lỗi tối thiểu

~~~text
Delivery và item:
Mô hình kho, hệ thống thực thi:
Vật tư, batch, serial liên quan:
Plant / storage location / warehouse:
Lượng delivery, lượng pick, lượng pack và đơn vị:
Trạng thái GI, chứng từ vật tư nếu có:
Ngày nghiệp vụ, ngày ghi sổ, thời điểm quan sát:
Thông báo đầy đủ và hành động vừa thực hiện:
Kết quả mong đợi theo dữ kiện:
Kết quả thực tế và ảnh/bản trích có bộ lọc:
Chứng từ hoặc thông điệp tham chiếu:
Người đang phụ trách bước tiếp theo:
~~~

Hồ sơ này giúp chuyển việc giữa SD, kho, MM và FI/CO mà không phải hỏi lại từ đầu. Không đưa dữ liệu nhạy cảm của khách hoặc nhân viên vào bản chia sẻ rộng nếu chúng không cần thiết để giải thích lỗi.

## 14. Sửa trước GI, đảo GI và xử lý trả hàng

### 14.1. Sửa trước PGI

Khi chưa GI, ưu tiên sửa đúng đối tượng còn đang mở: lượng giao, xác nhận kho, batch/serial, nội dung HU, nhãn hoặc ngày. Nếu một bước đã được xác nhận hoặc đã gửi cập nhật, có thể phải đảo bước tương ứng trước khi sửa.

Một thay đổi được coi là hoàn tất khi cả hàng vật lý và dữ liệu đều đúng. Ví dụ đổi HU-C04 sang thùng mới đòi hỏi kiểm tra nội dung, gắn nhãn mới và cập nhật cấu trúc; chỉ sửa số HU trên màn hình chưa chứng minh thùng mới chứa đúng hàng.

Trong ca giao thiếu, việc giảm delivery từ 80 xuống 70 phải đồng thời giữ đúng batch 40/30 và phần đơn hàng còn mở. Nếu chỉ giảm header hoặc một trường hiển thị nhưng chi tiết còn 40/40, dữ liệu chưa thống nhất.

### 14.2. Đảo GI trong luồng LE-SHP tiêu chuẩn

SAP mô tả goods issue reversal tạo chứng từ hủy tham chiếu nghiệp vụ gốc, tiếp nhận lượng và giá trị của GI gốc để ghi ngược. Trong phạm vi LE-SHP tiêu chuẩn này, đảo GI áp dụng cho toàn delivery; nếu đã billing một phần hoặc toàn bộ thì cần xử lý hủy billing trước. [SAP Help — Goods Issue Reversal](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html)

Trước khi đảo, xác nhận đây là sai sót cần đảo nghiệp vụ gốc, không phải một lần trả hàng đã phát sinh sau bán. Đồng thời kiểm tra các chứng từ sau, ngày ghi sổ và phạm vi hệ thống đang sở hữu xử lý. Không thay thế reversal của delivery bằng một bút toán tay chỉ để làm tổng tài khoản trông đúng.

Trong môi trường có ứng dụng phù hợp, có thể dùng chức năng Reverse GI theo phạm vi được cấp; tên giao dịch như VL09 không phải chỉ dẫn chung cho mọi kho phân tán. SAP có bảng so sánh chức năng ứng dụng outbound delivery, trong đó tách chức năng đảo GI khỏi các chức năng pick và thay đổi giao hàng. [SAP Help — Feature Comparison for Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/2e378508a6ce43b9b712cd2d43167044.html)

### 14.3. Đảo GI trong EWM và phạm vi chứng từ chung

Với luồng EWM, dùng chức năng reversal của outbound process đang thực thi. SAP mô tả đảo GI của outbound delivery qua các delivery app thích hợp. Cần kiểm tra kết quả tại EWM và hệ thống nhận cập nhật. [SAP Help — Reversal of Goods Issue in EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html)

Một điểm thiết kế quan trọng: khi EWM post GI chung nhiều outbound delivery và tạo một material document, tài liệu SAP nêu việc hủy phải áp dụng cho toàn material document đó. Không giả định có thể hủy riêng một delivery nằm trong chứng từ chung. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002)

Vì vậy, trước khi phê duyệt xử lý ngoại lệ, phải nhận diện mọi delivery bị ảnh hưởng bởi phạm vi hủy. Quyết định post GI riêng hay chung có thể ảnh hưởng khả năng xử lý sau này; tiêu chí này nên được thử trong thiết kế quy trình.

Các luồng EWM hoặc billing tích hợp đặc thù có thể có cơ chế khác về phụ thuộc hủy hóa đơn. Hãy dùng tài liệu đúng sản phẩm và cấu hình. Không lấy quy tắc của một sản phẩm logistics khác áp cho LE-SHP hoặc EWM chỉ vì cùng có nút Reverse Goods Issue.

### 14.4. Ca R1: PGI 80 EA do nhầm thời điểm

Ca R1 độc lập, bắt đầu từ trạng thái sau nhánh A: đã GI 80 EA, tồn còn 70 EA, chưa billing, hàng vẫn ở khu vực xuất và chưa rời quyền kiểm soát của kho. Nghiệp vụ xác nhận GI được ghi nhầm thời điểm và phê duyệt đảo theo luồng hỗ trợ.

Khi reversal 80 EA thành công, không có giao dịch khác:

~~~text
GI gốc:          +80 EA xuất
GI reversal:     −80 EA xuất
GI ròng:           0 EA

Tồn sau reversal = 70 + 80 = 150 EA
Giá trị tồn = 8.400.000 + 9.600.000 = 18.000.000 VND
Giá vốn ròng của cặp nghiệp vụ = 9.600.000 − 9.600.000 = 0 VND
~~~

Dấu cộng/trừ trong bảng là quy ước lượng xuất của bài. Dấu và cách trình bày trên báo cáo SAP có thể khác; phải đọc chiều nghiệp vụ. Chứng từ gốc và chứng từ hủy vẫn phải được giữ trong lịch sử đối chiếu.

Đảo GI không tự mang hàng về vị trí lấy ban đầu, không tự mở mọi công việc kho và không chứng minh khách đã trả hàng. Nếu hàng vẫn ở staging, trạng thái vị trí vật lý phải tiếp tục được quản lý đúng luồng.

### 14.5. Ca R2: sau khi đảo, quyết định chỉ giao 70 EA

Ca R2 tiếp tục R1 sau reversal hoàn tất. Nhóm nghiệp vụ quyết định giao 70 EA, còn 10 EA không đưa đi. Với giả định hệ thống cho phép xử lý lại delivery qua luồng phù hợp, cần sửa lượng, packing và dữ liệu liên quan về 70 EA, xử lý hàng dư vật lý rồi PGI lại.

~~~text
GI gốc 80 − reversal 80 + GI mới 70 = GI ròng 70 EA
Tồn cuối = 150 − 70 = 80 EA
Giá vốn ròng = 9.600.000 − 9.600.000 + 8.400.000
             = 8.400.000 VND
~~~

Không cộng 80 + 70 rồi báo xuất 150 EA. Cũng không lấy PGI mới 70 EA làm lý do xóa lịch sử GI cũ. Một báo cáo đúng phải diễn giải được chuỗi gốc, hủy và ghi lại.

Nếu chưa được phép hoặc không thể xử lý lại delivery theo luồng thiết kế, dừng tại trạng thái rõ ràng và giải quyết phụ thuộc; không tự tạo chứng từ khác chỉ để đạt kết quả số học mong muốn.

### 14.6. Trả hàng thật sau giao

Nếu hàng đã giao rồi khách trả, sự kiện vật lý và kinh doanh khác ca ghi nhầm GI trước khi hàng đi. Quy trình returns có thể cần yêu cầu trả, tiếp nhận, kiểm tra chất lượng, quyết định tồn và xử lý tín dụng. Không mặc định đảo GI gốc là cách ghi nhận mọi lần trả hàng.

Người phân tích cần hỏi sự kiện nào đã thực sự xảy ra, ở ngày nào và chứng từ sau đã phát sinh gì. Cùng một mục tiêu tăng lại tồn có thể đòi hỏi các luồng chứng từ khác nhau để giữ đúng lịch sử bán hàng và công nợ.

## 15. Thiết kế bằng chứng và phối hợp liên phân hệ

### 15.1. Đối chiếu theo thời điểm

Mỗi ảnh chụp hoặc dữ liệu trích cần có thời điểm quan sát và tiêu chí lọc. Khi hệ thống tích hợp cập nhật bất đồng bộ, hai ảnh ở hai thời điểm có thể mô tả hai giai đoạn khác nhau.

| Mốc | Thông tin cần giữ | Mục đích |
| --- | --- | --- |
| Trước picking | Delivery, lượng yêu cầu, tồn và nguồn kho | Xác lập đầu vào |
| Sau picking | Lượng thực tế, batch/serial, xác nhận công việc | Phân biệt thiếu thực tế với công việc còn mở |
| Sau packing | Nội dung HU, cấp cha con, nhãn, trọng lượng | Chứng minh cấu trúc giao |
| Ngay trước GI | Lượng cuối, trạng thái sẵn sàng, ngày dự kiến ghi sổ | Xác định cơ sở của lần xuất |
| Sau GI | Material document, lượng, ngày ghi sổ, cập nhật giá trị | Chứng minh kết quả nghiệp vụ |
| Sau reversal nếu có | Tham chiếu gốc/hủy, lượng ròng, tồn và trạng thái | Tránh tính trùng hoặc bỏ sót nghiệp vụ |

### 15.2. Phân công trách nhiệm trong ca

| Vai trò | Quyết định hoặc xác nhận chính |
| --- | --- |
| Kho | Hàng thật, vị trí, số lượng, batch/serial, nội dung HU |
| Shipping/SD | Delivery, thỏa thuận giao một phần, phần đơn hàng còn lại |
| WM/EWM functional | Chứng từ thực thi, trạng thái, luồng điều chỉnh và reversal |
| MM/Inventory | Loại tồn, chênh lệch tồn và chứng từ vật tư |
| FI/CO | Kỳ, giá trị, tài khoản và chiều hạch toán liên quan |
| Tích hợp | Thông điệp, khóa tham chiếu, lỗi và đồng bộ kết quả |

Người xử lý ngoại lệ cần xác định rõ người giữ hành động tiếp theo. Nếu kho đã xác nhận thiếu hàng nhưng SD chưa quyết định giao thiếu hay lấy bù, ca chưa thể hoàn tất chỉ bằng việc nhóm tích hợp xử lý lại thông điệp.

### 15.3. Mẫu biên bản kết quả của nhánh B

~~~text
Ca: giao một phần SO-A, nhánh B
Delivery: D-A, M-A, lượng cuối 70 EA
Căn cứ: chấp thuận giao thiếu 10 EA so với delivery ban đầu
Picking: B-A 40 EA, B-B 30 EA; tổng 70 EA
Packing: 4 thùng, lượng 20/20/20/10 EA; 1 pallet ngoài cùng
Trọng lượng lý thuyết: net 140 kg; gross pallet 154 kg
GI: thành công 70 EA, ghi số material document thực tế
Tồn theo phạm vi ca: 150 → 80 EA
Giá trị xuất minh họa: 8.400.000 VND
Phần SO-A chưa giao theo GI: 30 EA, giữ mở
Billing: chưa thực hiện
Bằng chứng: delivery, nội dung HU, material document và chứng từ giá trị
~~~

Các trường chứng từ thực tế không được điền bằng mã giả khi thực hành trên hệ thống. Mẫu mô tả nội dung cần lưu, không chứng nhận một nghiệp vụ đã được thực hiện ngoài ca đào tạo.

## 16. Ma trận kiểm thử chức năng đề xuất

Đây là bộ kịch bản để người học thiết kế kiểm thử trên môi trường đào tạo phù hợp. Kết quả dưới đây là kết quả mong đợi theo giả định của từng ca, không phải báo cáo đã chạy thử hệ thống.

| Mã | Điều kiện và hành động | Kết quả cần chứng minh | Bằng chứng trọng tâm |
| --- | --- | --- | --- |
| T01 | Non-WM, delivery 80, pick đủ 80, pack đủ theo yêu cầu, PGI | Xuất 80, tồn từ 150 về 70 | Delivery, material document, tồn và giá trị |
| T02 | Delivery 80, thực tế mới pick 70 | Không được coi là đủ picking 80 | Lượng thực tế và trạng thái item |
| T03 | Chấp thuận giảm delivery còn 70, giữ phần order mở | Pick/pack/GI 70; order còn 30 theo GI | Quyết định giao thiếu và quan hệ order–delivery |
| T04 | Đã pick 70 nhưng mới pack 60, ca bắt buộc packing | Chỉ ra 10 đã pick chưa pack, chưa đạt điều kiện của ca | Nội dung HU và lượng pick |
| T05 | Batch split 40/40 với item chính 80 | Tổng giao 80, không phải 160 | Quan hệ item chính và dòng batch |
| T06 | Bốn thùng 20 EA trong một pallet | Lượng 80, bốn thùng, một HU ngoài cùng | Cấu trúc HU và quy tắc đếm |
| T07 | Serial 3 EA có danh sách S001/S002/S002 | Phát hiện trùng, chưa đạt yêu cầu ca serial | Dữ liệu serial và hàng được quét |
| T08 | Classic WM có transfer order 80 nhưng mới xác nhận 70 | Phân biệt lượng mục tiêu và lượng hoàn thành | Transfer order cùng kết quả xác nhận |
| T09 | EWM còn pick WT chưa xử lý | Không coi tạo WT là picking đã xong | WT, lượng xác nhận và trạng thái ODO |
| T10 | Có Ready for Shipping qua cập nhật sớm nhưng chưa GI | Dữ liệu giao có thể đã cập nhật; GI vẫn chưa phát sinh | Trạng thái readiness và chứng từ vật tư |
| T11 | Timeout sau yêu cầu PGI | Xác định kết quả bằng truy vấn trước khi chạy lại | Document flow, trạng thái và nhật ký |
| T12 | PGI 80 rồi reversal đầy đủ, chưa có phụ thuộc khác | GI ròng 0, tồn trở về 150 theo ca | Chứng từ gốc, hủy và đối chiếu tồn |
| T13 | Sau reversal, xử lý lại và PGI 70 | GI ròng 70, tồn 80, giá vốn ròng 8,4 triệu | Chuỗi ba nghiệp vụ và giá trị ròng |
| T14 | EWM PGI chung nhiều delivery trong một material document | Xác định đúng toàn bộ phạm vi hủy | Quan hệ delivery với material document |
| T15 | Chọn ngày ghi sổ thuộc kỳ chưa được phép | Nhận diện đúng điều kiện kỳ, không tự đổi ngày vượt lỗi | Thông báo và quyết định xử lý kỳ |
| T16 | EWM đã GI nhưng LE còn chờ cập nhật | Phân biệt hoàn tất nguồn với hoàn tất tích hợp | Thông điệp, khóa tham chiếu, thời điểm hai phía |

Một ca kiểm thử cần có tiêu chí đạt trước khi chạy. “Hệ thống không lỗi” chưa đủ cho T03; còn phải chứng minh phần order 30 EA không bị đóng nhầm. T06 không chỉ kiểm tra tạo được pallet mà còn phải chứng minh không cộng trùng lượng từ thùng và pallet.

Khi kết quả khác mong đợi, ghi sự khác biệt và điều kiện thực tế. Nếu hệ thống được cấu hình không bắt buộc packing, không dùng T04 để khẳng định phần mềm sai; phải điều chỉnh tiền điều kiện kiểm thử hoặc đánh giá thiết kế nghiệp vụ.

## 17. Bài tập tự luyện

Các bài 1–14 dùng dữ kiện ca chính nếu không nêu khác. Bài 15–20 có điều kiện riêng được ghi trong đề. Hãy làm phần đề trước khi đọc đáp án.

1. Tại T0, delivery là 80 EA, pick 70 EA, pack 60 EA. Tính lượng chưa pick, lượng đã pick chưa pack và lượng chưa pack so với delivery.

2. Một người đề nghị nhập picked quantity thành 80 để PGI nhanh rồi giao 70 EA thực tế. Chỉ ra hai sai lệch trực tiếp mà đề nghị này tạo ra.

3. Sau khi tạo delivery 80 EA cho order 100 EA nhưng chưa PGI, vì sao có thể cùng tồn tại chỉ tiêu 20 EA chưa phân bổ vào delivery và 100 EA chưa xuất theo GI?

4. Theo nhánh A, phải lấy thêm batch nào và bao nhiêu? Nêu lượng cuối của từng batch trên giao hàng.

5. Theo nhánh A, tính tồn cuối của từng batch và tổng M-A. Không dùng số lượng ở vị trí picking riêng lẻ làm tổng tồn.

6. Theo nhánh B, lượng delivery cuối là bao nhiêu và SO-A còn chưa giao theo GI bao nhiêu? Nêu giả định cho kết quả này.

7. Vì sao không thể lấy 20 EA là phần đơn hàng còn lại của nhánh B sau khi đã giảm delivery từ 80 xuống 70?

8. Item chính M-A có 80 EA; hai dòng batch chi tiết là 40 EA và 40 EA. Báo cáo cộng ra 160 EA sai ở đâu?

9. Nhánh A có bốn thùng và một pallet. Nêu số thùng, số HU ngoài cùng, số đối tượng HU trong cấu trúc và lượng hàng.

10. Với 80 EA, mỗi EA 2 kg, bốn thùng tare 1 kg/thùng và pallet tare 10 kg, tính net hàng, tổng gross thùng và gross pallet.

11. Nhánh B có ba thùng 20 EA và một thùng 10 EA. Tính gross thùng lẻ và gross pallet.

12. Tính giá trị xuất và giá trị tồn cuối của nhánh A với chi phí 120.000 VND/EA. Giá bán 200.000 VND/EA có được dùng để tính giảm tồn trong ca này không?

13. Tính giá trị xuất của nhánh B. Nếu chưa billing, 14.000.000 VND giá trị bán giả định có chứng minh doanh thu đã được ghi nhận không?

14. Sau picking 70 EA nhưng trước GI, tổng tồn IM của ca vẫn là 150 EA. Điều này có mâu thuẫn với việc bin lấy hàng giảm 70 EA không? Giải thích phạm vi.

15. Ca serial độc lập: giao M-B 3 EA, yêu cầu một serial duy nhất cho mỗi EA. Danh sách S001, S002, S002 có đạt không? Nếu thay mã cuối bằng S999 thì đã chắc chắn đạt chưa?

16. Ca classic WM độc lập: transfer order tạo cho 80 EA, mới xác nhận 70 EA. Bằng chứng “lệnh đã tạo” có đủ để kết luận picking hoàn tất 80 không? Cần xem thêm gì?

17. Ca EWM độc lập có cập nhật sớm được hỗ trợ: Ready for Shipping đã được đặt, LE đã nhận HU, nhưng chưa có GI. Có được kết luận hàng đã xuất tồn không?

18. Ca R1: đã GI 80 EA từ tồn 150 EA, sau đó reversal toàn bộ thành công, không có giao dịch khác. Tính GI ròng và tồn cuối. Hàng vật lý có tự quay về bin ban đầu không?

19. Ca R2: GI gốc 80, reversal 80, GI mới 70; chi phí cố định 120.000 VND/EA. Tính GI ròng, tồn cuối từ 150 và giá vốn ròng.

20. Ca EWM độc lập: D-X và D-Y được post GI chung và có cùng material document. Người dùng yêu cầu hủy riêng D-X. Theo phạm vi tài liệu EWM đã nêu, cần xác minh gì trước khi cam kết xử lý? Nếu thao tác PGI hoặc reversal bị timeout thì bước tra cứu nào cần làm trước khi gửi lại?

## 18. Đáp án và cách tự đối chiếu

1. Chưa pick = 10 EA. Đã pick chưa pack = 10 EA. Chưa pack so với delivery = 20 EA. Phần 20 gồm 10 chưa pick và 10 đã pick chưa pack.

2. Picking trên hệ thống bị ghi cao hơn thực tế 10 EA; nếu GI 80 thì lượng xuất trên sổ cao hơn lượng đưa đi 10 EA. Thông tin tồn, giá vốn, truy xuất và bước billing sau có thể chịu ảnh hưởng. Cần lấy bù hoặc giảm lượng giao hợp lệ.

3. Hai chỉ tiêu đo hai mốc khác nhau. 20 EA là lượng order chưa đưa vào delivery 80 EA. 100 EA chưa xuất theo GI vì chưa có GI nào trong ca. Phải đặt tên chỉ tiêu trước khi so số.

4. Lấy thêm B-B 10 EA. Kết quả cuối B-A = 40 EA, B-B = 40 EA, tổng 80 EA. Dữ kiện bổ sung xác nhận nguồn lấy thêm hợp lệ, không suy từ tổng tồn đơn thuần.

5. B-A còn 90 − 40 = 50 EA; B-B còn 60 − 40 = 20 EA. Tổng tồn cuối 70 EA sau GI 80 EA.

6. Delivery cuối 70 EA; order chưa giao theo GI còn 30 EA. Kết quả dựa vào không có giao khác và phần chưa giao được giữ mở, không có quyết định đóng phần còn lại.

7. 20 EA là kết quả của 100 − 80 trước khi giảm delivery. Sau khi lượng giao hiện hành thành 70, còn 100 − 70 = 30 EA. Phần tăng thêm 10 EA chính là lượng rút khỏi delivery lần này.

8. Báo cáo cộng cả cấp tổng và cấp chi tiết. Chỉ dùng item chính 80 hoặc tổng hai dòng batch 40 + 40 = 80 cho cùng mục tiêu đo lượng vật tư.

9. Có bốn thùng, một HU ngoài cùng là pallet, năm đối tượng HU nếu tính cả cha và con. Lượng M-A là 80 EA. Không biến số đối tượng HU thành số lượng hàng.

10. Net hàng 160 kg; tổng gross bốn thùng 164 kg; gross pallet 174 kg. Tare pallet chỉ cộng một lần.

11. Gross thùng lẻ = 10 × 2 + 1 = 21 kg. Gross pallet = 3 × 41 + 21 + 10 = 154 kg.

12. Giá trị xuất 9.600.000 VND; tồn cuối 8.400.000 VND. Giá bán không dùng làm chi phí xuất của ca dùng chi phí cố định 120.000 VND/EA.

13. Giá trị xuất 8.400.000 VND. 14.000.000 VND là phép tính 70 × giá bán giả định; chưa có billing hoặc chứng từ doanh thu thì phép tính đó không chứng minh đã ghi doanh thu.

14. Không mâu thuẫn nếu 70 EA chỉ di chuyển nội bộ từ bin lấy hàng sang khu chuẩn bị xuất, vẫn thuộc phạm vi tồn IM của ca. Cần so cùng plant, storage location, loại tồn và thời điểm; không cộng di chuyển bin thành lần xuất IM.

15. Danh sách bị trùng nên không đạt. Đổi sang S999 mới chỉ giải quyết khả năng trùng; còn phải xác nhận S999 thuộc đúng M-B, đúng thiết bị đang giao và có trạng thái/phân bổ hợp lệ.

16. Không đủ. Cần xem các dòng transfer order, lượng thực tế đã xác nhận, chênh lệch, phần còn mở và cập nhật liên quan delivery. Lệnh mục tiêu 80 EA không thay cho xác nhận 80 EA.

17. Không. Ready for Shipping và việc LE đã có dữ liệu HU mô tả readiness/cập nhật sớm. Phải tra goods movement và chứng từ vật tư để xác định GI.

18. GI ròng 0 EA; tồn cuối 150 EA theo giả định. Reversal hệ thống không tự chứng minh hàng đã chuyển về bin ban đầu; cần xử lý trạng thái và vị trí vật lý theo luồng kho.

19. GI ròng = 80 − 80 + 70 = 70 EA. Tồn cuối = 150 − 70 = 80 EA. Giá vốn ròng = 9.600.000 − 9.600.000 + 8.400.000 = 8.400.000 VND.

20. Xác minh D-X và D-Y thực sự cùng material document, phạm vi hủy và các phụ thuộc nghiệp vụ. Trong trường hợp EWM PGI chung được tài liệu mô tả, không cam kết hủy riêng một delivery trong material document chung. Khi timeout, tra trạng thái, document flow, chứng từ gốc/hủy và kết quả thông điệp ở hai phía trước khi gửi lại.

## 19. Các câu hỏi người làm SAP Functional cần trả lời trong vận hành

Khi một delivery chưa thể GI, nên có khả năng trả lời bằng dữ liệu cụ thể:

- Delivery đang yêu cầu giao bao nhiêu và vì sao lượng đó còn đúng?
- Hệ thống nào chịu trách nhiệm lấy hàng, đóng gói, GI và reversal?
- Phần nào mới được lập kế hoạch, phần nào đã xác nhận thực tế?
- Hàng thiếu là thiếu ở bin, thiếu nguồn phù hợp hay thiếu tổng tồn?
- Nếu giao thiếu, ai quyết định và phần order còn lại được giữ ở đâu?
- Có sự khác biệt nào giữa số lượng item, batch split và nội dung HU?
- Material document nào chứng minh GI, ngày nào và lượng ròng bao nhiêu?
- Giá trị xuất căn cứ dữ liệu nào; đã có billing hay chỉ mới xuất tồn?
- Nếu sửa sau GI, phạm vi reversal ảnh hưởng delivery nào khác?
- Bằng chứng cuối có phản ánh hàng vật lý và trạng thái của các hệ thống cùng thời điểm không?

Một kết quả vận hành đáng tin cậy có thể giải thích từ yêu cầu giao đến hàng thật, từ xác nhận kho đến chứng từ xuất, và từ chứng từ xuất đến giá trị. Sự khớp nhau của các lớp này là cơ sở để xác định sai lệch giữa phân hệ và giao việc sửa đúng nơi.

## 20. Tài liệu tham khảo và phạm vi sử dụng

Các nguồn dưới đây là tài liệu SAP phục vụ đối chiếu khái niệm và hành vi theo sản phẩm. Khi áp dụng, chọn đúng release, mô hình triển khai và phạm vi ứng dụng của hệ thống; tài liệu classic WM không thay tài liệu EWM.

1. [SAP Learning — Describing the Delivery and Shipping Process](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/describing-the-delivery-and-shipping-process-step_b8c0ea01-ccac-4ff6-8ee7-8aeaddac72ac): quan hệ picking và giao hàng.
2. [SAP Help — Maintaining Picked Quantity](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/fe551035d77f4351998002fff9deb714.html): phạm vi non-warehouse-relevant delivery.
3. [SAP Help — Picking Status](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/901bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.25): trạng thái picking trong Shipping.
4. [SAP Help — Goods Issue Processing with Reference to Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8aa7bf532e64b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002): classic WMS, xác nhận và batch split.
5. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002): đối tượng EWM và phạm vi hủy GI chung.
6. [SAP Help — Handling Unit](https://help.sap.com/docs/SAP_ERP/248c3cdd7e6548999a7f5b95118f4522/f81ab8535c39b44ce10000000a174cb4.html?locale=en-us): cấu trúc và nhận diện HU.
7. [SAP Help — Packaging Logistics](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f340785101c548c9beeda9284efd18a0/97e8c353b677b44ce10000000a174cb4.html): packing instruction và đề xuất đóng gói.
8. [SAP Help — Packaging Logistics, SAP ERP](https://help.sap.com/docs/SAP_ERP/15f6005df5a343d096f63b554e47e14a/97e8c353b677b44ce10000000a174cb4.html): các khả năng tích hợp bao bì.
9. [SAP Help — Specifying Serial Numbers for Warehouse Task Creation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/afc9cb53ad377114e10000000a174cb4.html): serial xác định trước trong EWM.
10. [SAP Help — Update Delivery in Delivery Management Before Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html): Ready for Shipping và cập nhật sớm.
11. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9): ảnh hưởng của PGI đến lượng, giá trị và chứng từ.
12. [SAP Help — Goods Issue Reversal, LE-SHP](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html): reversal trong phạm vi Delivery Management.
13. [SAP Help — Reversal of Goods Issue, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html): điểm thực hiện reversal theo outbound process.
14. [SAP Help — Feature Comparison for Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/2e378508a6ce43b9b712cd2d43167044.html): phân biệt chức năng ứng dụng giao hàng.
