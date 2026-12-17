# Thiết lập hoặc kiểm tra MRP type, lot size, safety stock và lead time

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **hoạch định sản xuất** (Production Planning – PP), MRP (*Material Requirements Planning*, hoạch định nhu cầu vật tư) trả lời ba câu hỏi: **cần bổ sung vật tư gì, với số lượng bao nhiêu và vào lúc nào**. Đối với một material cụ thể, bốn nhóm tham số sau quyết định phần lớn kết quả:

1. **MRP type:** vật tư có được hoạch định không, và hệ thống nhận biết nhu cầu bổ sung theo logic nào?
2. **Lot size:** khi cần bổ sung, hệ thống đề xuất bao nhiêu đơn vị trong mỗi lô?
3. **Safety stock:** doanh nghiệp muốn giữ mức tồn đệm nào để hạn chế thiếu hàng?
4. **Lead time:** phải khởi động mua hoặc sản xuất trước ngày cần dùng bao lâu?

Đối với người làm **SAP_FUNCTIONAL**, việc thiết lập không dừng ở nhập dữ liệu vào material master. Cần xác minh tham số thuộc đúng nhà máy/phạm vi MRP, chạy hoạch định, đọc đề xuất mua hoặc sản xuất, rồi đối chiếu với tồn kho, nhu cầu, lịch làm việc và các chứng từ phát sinh ở MM, PP, SD và FI/CO. Những kết quả bất thường thường do nhiều tham số tương tác, không chỉ do một trường nhập sai.

Bài học sử dụng các khái niệm phổ biến của SAP ERP và SAP S/4HANA. Tên tab, ứng dụng Fiori, mã MRP type hoặc quy tắc chi tiết có thể khác theo phiên bản và cấu hình doanh nghiệp. Các ví dụ số liệu đều là **tình huống giả lập có nêu giả định**; không xem là thiết lập chuẩn bắt buộc cho mọi hệ thống.

**Kết quả học tập:** người học có thể xác định trường cần kiểm tra, chọn nguyên tắc hoạch định phù hợp, tính thử lượng thiếu và ngày cần bổ sung, kiểm chứng kết quả của lần chạy MRP, thiết kế UAT và phân tích nguyên nhân sai lệch trước khi đề xuất thay đổi cấu hình.

## 2. Phân biệt các đối tượng và trường liên quan

Thông thường, các dữ liệu dưới đây được bảo trì trong **Material Master** (ví dụ MM02/MM03 hoặc ứng dụng quản lý sản phẩm phù hợp), theo **plant** và đôi khi theo **MRP area**.

| Nhóm | Tham số | Trường kỹ thuật thường gặp ở cấp plant | Vai trò |
| --- | --- | --- | --- |
| MRP 1 | **MRP type** | MARC-DISMM | Lựa chọn logic hoạch định như MRP theo nhu cầu, điểm đặt hàng hoặc không hoạch định |
| MRP 1 | **Lot-sizing procedure** | MARC-DISLS | Xác định cách gom/chia lượng bổ sung thành lô |
| MRP 1 | **Reorder point** | MARC-MINBE | Ngưỡng khởi tạo bổ sung khi dùng logic điểm đặt hàng |
| MRP 1 | **Fixed lot size** | MARC-BSTFE | Số lượng cố định cho lô, khi lot-sizing áp dụng |
| MRP 1 | **Minimum/maximum lot size** | MARC-BSTMI / MARC-BSTMA | Giới hạn kích thước lô trong các thủ tục hỗ trợ |
| MRP 1 | **Rounding value** | MARC-BSTRF | Bội số làm tròn lượng đề xuất nếu quy tắc áp dụng |
| MRP 1 | **Maximum stock level** | MARC-MABST | Mức tồn mục tiêu trong thủ tục bổ sung tới tồn tối đa |
| MRP 2 | **Safety stock** | MARC-EISBE | Lượng tồn đệm được xét theo cơ chế hoạch định tương ứng |
| MRP 2 | **Procurement type** | MARC-BESKZ | Mua ngoài, tự sản xuất hoặc lựa chọn được phép theo cấu hình |
| MRP 2 | **Planned delivery time** | MARC-PLIFZ | Thời gian mua/nhận hàng dự kiến từ nguồn cung bên ngoài |
| MRP 2 | **In-house production time** | MARC-DZEIT | Thời gian sản xuất nội bộ dùng trong lập lịch cơ bản |
| MRP 2 | **Goods receipt processing time** | MARC-WEBAZ | Thời gian xử lý sau khi hàng đến/sản xuất xong trước khi sẵn dùng |

Các tên trường MARC là **tham chiếu kỹ thuật cho dữ liệu cấp plant** trong nhiều hệ thống SAP, không có nghĩa mọi màn hình đều cho nhập trực tiếp vào MARC. Nếu sử dụng **MRP area**, dữ liệu hoạch định riêng của area có thể được quản lý trong bản ghi MRP-area tương ứng; luôn xác định đúng phạm vi trước khi đối chiếu. Một material có thể có kết quả hoạch định khác giữa hai plant hoặc hai MRP area.

Ngoài bốn nhóm tham số chính, phải kiểm tra **đơn vị tính và quy đổi**, MRP controller, procurement type, special procurement, BOM, routing, nguồn cung, plant calendar, tồn kho theo trạng thái, nhu cầu đã xác nhận và chứng từ nhận hàng/mua hàng/sản xuất chưa hoàn thành.

## 3. MRP type: chọn cơ chế kích hoạt nhu cầu

### 3.1. Những loại MRP thường gặp

| MRP type thường gặp | Ý nghĩa nghiệp vụ | Cách phát sinh nhu cầu / lưu ý |
| --- | --- | --- |
| **PD** | Material requirements planning | Hoạch định theo nhu cầu có thời điểm: nhu cầu độc lập, phụ thuộc, đơn hàng... và các khoản nhận/cấp phát thích hợp |
| **VB** | Manual reorder point planning | Bổ sung khi mức tồn khả dụng theo cách tính của loại MRP thấp hơn điểm đặt hàng **do người dùng nhập** |
| **VM** | Automatic reorder point planning | Điểm đặt hàng được xác định/cập nhật theo cơ chế dự báo tiêu thụ được cấu hình; cần đủ dữ liệu lịch sử |
| **ND** | No planning | Không tạo đề xuất bổ sung bằng quy trình MRP tiêu chuẩn cho material ở phạm vi tương ứng |

Tên mã ở bảng mang tính tham khảo thường dùng; **xác nhận ý nghĩa tại Customizing của hệ thống**. Với VB/VM, khả năng tính thêm yêu cầu bên ngoài, cách xét tồn và các tùy chọn khác phụ thuộc định nghĩa MRP type. Không được suy rằng mọi đơn hàng bán đều tác động giống PD.

**Định hướng lựa chọn:**

- Chọn **PD** khi nhu cầu có ngày rõ ràng và cần lập lịch cung ứng theo BOM, kế hoạch sản xuất, đơn bán hoặc dự báo đã chuyển thành nhu cầu độc lập.
- Cân nhắc **VB/VM** cho vật tư tiêu hao tương đối đều, quản lý chủ yếu bằng mức tồn đặt hàng, khi logic này phù hợp chính sách vận hành.
- Dùng **ND** khi vật tư thực sự nằm ngoài phạm vi MRP tự động; phải có quy trình bổ sung khác. Chỉ đổi sang ND để che cảnh báo thiếu hàng sẽ làm mất khả năng phát sinh đề xuất kế hoạch.
- Nếu có các loại lập kế hoạch theo thời kỳ hoặc dự báo khác, cần đọc cấu hình cụ thể trước khi thay thế PD/VB.

### 3.2. Reorder point khác với safety stock như thế nào?

**Reorder point** là ngưỡng **báo cần đặt/bổ sung**; **safety stock** là lượng đệm muốn bảo vệ trước biến động. Hai tham số giải quyết hai câu hỏi khác nhau:

- Điểm đặt hàng phản ánh thời điểm **nên bắt đầu mua/bổ sung**, thường được thiết kế có xét tiêu thụ trong thời gian chờ và tồn an toàn.
- Tồn an toàn phản ánh lượng **muốn giữ lại** khi đáp ứng nhu cầu, nhằm giảm nguy cơ thiếu hàng.

Ví dụ thiết kế đơn giản cho hàng tiêu thụ đều:

> Reorder point dự kiến = nhu cầu trung bình trong thời gian bổ sung + safety stock.

Đây là **công thức thiết kế chính sách tồn kho** có giả định nhu cầu đều, không phải phép tính MRP tự động luôn sử dụng trong mọi loại MRP. Nếu đã đưa safety stock vào công thức xác định reorder point, cần tránh **cộng thêm lần thứ hai** khi tự ước lượng lượng mua bằng bảng tính. Hệ thống có thể quản lý và sử dụng các trường theo quy tắc khác nhau; kiểm chứng bằng dữ liệu test thực tế.

## 4. Lot size: kiểm soát lượng và số lần bổ sung

Sau khi logic MRP nhận thấy thiếu hàng, thủ tục lot-sizing quyết định kích cỡ các đề xuất. Hai vật tư cùng thiếu 50 đơn vị có thể tạo lượng bổ sung rất khác nhau.

| Lot-sizing procedure thường gặp | Nguyên tắc | Tình huống phù hợp | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| **EX – Lot-for-lot** | Đáp ứng lượng nhu cầu ròng theo từng nhu cầu/lần gom được xét | Hàng đắt, muốn bám nhu cầu thực tế | Nhiều lệnh/đơn nhỏ; MOQ nhà cung cấp có thể không được đáp ứng |
| **FX – Fixed lot size** | Bổ sung theo một lượng lô cố định | Sản xuất theo mẻ hoặc quy cách đóng gói cố định | Dư tồn nếu lượng thiếu nhỏ hơn kích thước lô |
| **HB – Replenish to maximum stock level** | Bổ sung hướng tới mức tồn tối đa theo điều kiện thủ tục | Quản lý tồn mục tiêu, thường đi kèm reorder point | Thiếu/sai max stock khiến đề xuất bất thường |
| **Thủ tục gom theo kỳ** | Gom nhu cầu trong ngày, tuần, tháng hoặc kỳ được định nghĩa | Tối ưu chi phí lập lệnh, vận chuyển | Gom làm thay đổi ngày hoặc lượng nhận; phụ thuộc lịch và cấu hình |

Đồng thời kiểm tra **minimum lot size**, **maximum lot size**, **rounding value/rounding profile** và **fixed lot size**. Chúng có thể làm thay đổi kết quả so với lượng thiếu tính tay. Cần phân biệt:

- **Thiếu ròng:** lượng vật tư cần để đáp ứng nhu cầu và mức tồn đích tại thời điểm xét.
- **Lượng đề xuất:** số lượng lệnh kế hoạch hoặc yêu cầu mua sau áp dụng lot-sizing, các ngưỡng và làm tròn.
- **Lượng mua thực tế:** số lượng trong purchase order sau khi bộ phận mua hàng xác nhận MOQ, bội đóng gói, nguồn cung hoặc hợp đồng.

Chẳng hạn, thiếu **50 cái**, dùng **EX** trong trường hợp không có ràng buộc khác thì đề xuất **50 cái**. Dùng **FX** với cỡ lô **60 cái** có thể tạo lô **60 cái**. Nếu có mức đặt hàng tối thiểu hoặc bội số làm tròn, phải tính tiếp theo quy tắc đang cấu hình. Một số trường hợp FX dẫn tới nhiều đề xuất cỡ lô cố định khi nhu cầu lớn; không mặc định hệ thống luôn gộp thành một chứng từ.

**Lưu ý chức năng:** điều kiện đặt mua tối thiểu ghi ở nguồn cung hoặc hợp đồng mua không bảo đảm kết quả MRP tự tuân thủ nếu cấu hình và master data liên quan chưa được thiết lập. Phải kiểm tra cả đề xuất MRP và chứng từ mua thực tế.

## 5. Safety stock: bảo vệ mức tồn đệm đúng cách

### 5.1. Vai trò và cách đọc

Safety stock tĩnh được nhập trong material master là một **mức tồn bảo vệ**. Khi dùng MRP theo nhu cầu như **PD**, nó thường làm tăng nhu cầu bổ sung để duy trì một mức tồn dự phòng; tuy nhiên cách xử lý thiếu hàng, tái hoạch định và exception message còn tùy loại MRP, phạm vi kho, trạng thái tồn và cấu hình.

Trong kiểm tra chức năng phải tách:

1. **Physical stock:** tồn vật lý theo kho/trạng thái.
2. **MRP-relevant available stock:** tồn và các khoản nhận được thuật toán MRP coi là khả dụng ở thời điểm xét.
3. **Safety stock:** phần đệm theo chính sách.
4. **Projected available balance:** tồn dự kiến sau từng giao dịch nhận/xuất theo trình tự ngày.

Không cộng chung tồn **blocked**, hàng chờ kiểm định, hàng ở plant khác hoặc tồn được loại khỏi MRP như thể đều sẵn dùng; phạm vi tồn được xét phụ thuộc trạng thái và thiết lập hệ thống.

### 5.2. Safety stock tĩnh, tồn an toàn động và safety time

| Cơ chế | Bản chất | Không nên nhầm với |
| --- | --- | --- |
| **Static safety stock** | Một lượng tồn đệm cố định, ví dụ 40 cái | Điểm đặt hàng; lượng đặt mỗi lần |
| **Dynamic safety stock / range-of-coverage** (nếu triển khai) | Mức đệm biến động theo mức bao phủ nhu cầu và hồ sơ được cấu hình | Một giá trị safety stock cố định |
| **Safety time** (nếu áp dụng) | Dịch nhu cầu/nhận hàng sớm hơn để tạo đệm **thời gian** | Tăng thêm lượng tồn bằng số cái |

Không mặc định cộng cả ba cơ chế. Khi kết quả MRP lớn hoặc sớm hơn dự tính, xác minh doanh nghiệp đang dùng safety stock tĩnh, hồ sơ tồn đệm động, safety time hay kết hợp chúng.

### 5.3. Cách chọn và kiểm soát

Chính sách safety stock thường dựa trên độ biến động tiêu thụ, biến động lead time, mức độ ảnh hưởng khi thiếu hàng, khả năng thay thế, chi phí tồn kho và mức phục vụ mục tiêu. Người làm SAP Functional cần thu thập **căn cứ nghiệp vụ và người phê duyệt**, không tự đề xuất một con số chỉ vì hiện đang thiếu hàng.

Sau khi điều chỉnh, phải đối chiếu tồn thực tế, đề xuất MRP, các lệnh đã cố định (*firmed*) và lượng bổ sung bị lặp do thay đổi kế hoạch. Thay safety stock không tự động hủy các purchase order hoặc production order đã được xác nhận.

## 6. Lead time: bảo đảm ngày có hàng hợp lý

### 6.1. Phân loại thời gian

| Loại thời gian | Áp dụng chính | Cách hiểu |
| --- | --- | --- |
| **Planned delivery time (PLIFZ)** | Mua ngoài | Thời gian nhà cung cấp dự kiến giao hàng; thường được quản lý theo **ngày lịch** ở material master |
| **Purchasing processing time** | Mua ngoài | Thời gian xử lý trước khi phát hành yêu cầu/đơn mua theo thiết lập plant và quy trình mua hàng |
| **Goods receipt processing time (WEBAZ)** | Mua ngoài hoặc sản xuất | Khoảng thời gian cần để tiếp nhận, kiểm tra/xử lý và đưa hàng tới trạng thái sẵn dùng; thường tính theo lịch làm việc liên quan |
| **In-house production time (DZEIT)** | Tự sản xuất | Thời gian cơ bản để hoàn thành sản xuất nội bộ, phục vụ lập lịch cơ bản |
| **Routing/production scheduling** | Sản xuất nội bộ có định tuyến | Ngày bắt đầu/kết thúc chi tiết có thể dựa trên operation, capacity, factory calendar, scheduling margin và cách cấu hình lập lịch |

**Procurement type** quyết định nhánh xử lý. Nếu vật tư mua ngoài, MRP thường lập lùi ngày theo planned delivery time và các khoảng xử lý có liên quan. Nếu tự sản xuất, MRP sử dụng thời gian sản xuất hoặc dữ liệu lập lịch chi tiết tùy phương pháp. Nếu thiết lập special procurement (mua chuyển kho, gia công ngoài, nguồn cung khác...), phải kiểm tra tuyến cung ứng thực tế trước khi kết luận lead time nào đang chi phối.

### 6.2. Trình tự lập lùi ngày

~~~mermaid
flowchart LR
    D["Ngày vật tư cần sẵn dùng"] --> G["Trừ thời gian xử lý GR"]
    G --> A["Ngày hàng phải đến / sản xuất hoàn tất"]
    A --> P{"Procurement type"}
    P -->|Mua ngoài| X["Trừ planned delivery time"]
    X --> Y["Trừ purchasing processing time khi áp dụng"]
    P -->|Tự sản xuất| M["Trừ in-house production time hoặc lập lịch theo routing"]
    Y --> S["Ngày phải bắt đầu hành động mua"]
    M --> T["Ngày bắt đầu sản xuất kế hoạch"]
~~~

Trong SAP, mỗi khoảng thời gian có thể theo **ngày lịch, ngày làm việc, nhà máy, lịch sản xuất hoặc quy tắc lập lịch khác nhau**. Bởi vậy bảng tính chỉ làm kiểm tra sơ bộ; kết luận cuối cùng phải dựa trên ngày trong **planned order/purchase requisition**, exception messages và lịch hệ thống đang dùng. Thời gian dự kiến không phải lời cam kết cung ứng. MRP có thể phát sinh đề xuất với ngày nằm trong quá khứ hoặc báo không kịp nếu ngày cần dùng quá gần.

### 6.3. Các nguyên nhân thường làm ngày lệch

- PLIFZ bằng **0**, nhập ở sai plant hoặc bị nguồn cung/quy trình scheduling liên quan chi phối.
- WEBAZ bị bỏ qua khi kiểm tra thủ công, trong khi kho cần một ngày nhận và kiểm định.
- DZEIT khác thời gian tính từ routing/operation hoặc công suất chuyền sản xuất.
- Plant calendar có ngày nghỉ, lịch ca hoặc ngày lễ; lịch nhà cung cấp không trùng lịch nhà máy.
- Đổi lot size làm số lượng/mẻ sản xuất khác, có thể tác động ngày khi dùng lập lịch chi tiết.
- Planned order đã được firm hoặc purchase requisition/order đã được xác nhận, khiến MRP không dịch chuyển như mong đợi.

## 7. Quy trình thiết lập và kiểm chứng trên SAP

### Bước 1 — Xác định đúng phạm vi hoạch định

Ghi nhận **material**, **plant**, **MRP area** nếu có, đơn vị tính, procurement type, MRP controller và quy tắc nguồn cung. Kiểm tra BOM/production version/routing đối với thành phẩm hoặc bán thành phẩm; kiểm tra purchasing info record, source list, hợp đồng hoặc nguồn cung cho hàng mua ngoài tùy thiết kế.

Ở bước này, đối chiếu với các bên nghiệp vụ: PP xác nhận kế hoạch sản xuất và công suất, MM xác nhận mua hàng và nguồn cung, SD xác nhận nhu cầu bán, kho xác nhận trạng thái tồn, FI/CO xác nhận tác động giá trị tồn kho và chi phí khi kế hoạch được thực thi thành chứng từ. Một **MRP proposal** bản thân nó chưa phải bút toán kế toán; tác động FI/CO thường phát sinh ở bước nghiệp vụ sau như goods movement, invoice hoặc settlement tùy loại giao dịch.

### Bước 2 — Kiểm tra định nghĩa Customizing

Trước khi đổi dữ liệu material, đối chiếu ý nghĩa của **MRP type**, **lot-sizing procedure**, cấu hình plant/MRP area, planning calendar và quy tắc đề xuất mua/sản xuất trong Customizing hiện hành. Một mã thủ tục có thể có cách xử lý riêng theo hệ thống hoặc được mở rộng; tránh dùng giả định từ hệ thống đào tạo cho môi trường sản xuất thật.

Các điều cần ghi nhận gồm: xử lý nhu cầu bên ngoài của MRP type, độ bao phủ, điểm đặt hàng, kiểu lot-sizing, minimum/maximum quantity, rounding, khả năng firming, scheduling và các ngưỡng exception.

### Bước 3 — Xem và bảo trì material master

Dùng ứng dụng quản lý material được cấp quyền (chẳng hạn MM03 để xem, MM02 để sửa trong giao diện phù hợp):

1. Mở đúng material và plant/MRP area.
2. Ở phần **MRP 1**, kiểm tra MRP type và lot-sizing; nếu áp dụng, kiểm tra reorder point, fixed lot size, min/max lot size, rounding và maximum stock.
3. Ở phần **MRP 2**, kiểm tra procurement type, safety stock, PLIFZ, DZEIT và WEBAZ; kiểm tra special procurement nếu có.
4. Đọc các trường bổ trợ về sản xuất, lịch, thời gian và đơn vị tính theo quy trình đã chọn.
5. Ghi lại **giá trị trước/sau**, lý do thay đổi và phê duyệt dữ liệu chủ. Chỉ thay các trường được duyệt.

Không đặt đồng loạt cùng một MRP type, lot size, safety stock và lead time cho mọi material; tính phù hợp phụ thuộc đặc tính cung ứng và chính sách tồn kho.

### Bước 4 — Xem trạng thái trước khi chạy MRP

Đọc danh sách **stock/requirements** hiện thời (ví dụ MD04 hoặc ứng dụng Fiori tương ứng) và các nguồn nhu cầu/nhận: tồn đầu kỳ, sales orders, planned independent requirements (PIR), reservations, dependent requirements, purchase orders, purchase requisitions, planned orders và production orders. Chú ý **ngày**, **số lượng**, **đơn vị tính**, loại phần tử MRP và trạng thái đã firm.

MD04 thường phản ánh trạng thái stock/requirements tại thời điểm xem; **MRP list** như MD05 nếu được tạo là ảnh chụp kết quả của một lần chạy, không luôn có trong mọi phương thức MRP Live. Không nhầm hai loại danh sách khi so sánh trước và sau chạy.

### Bước 5 — Chạy hoạch định trong phạm vi thử nghiệm được kiểm soát

Chạy quy trình MRP có sẵn cho hệ thống: ví dụ **MD01N** đối với MRP Live hoặc **MD02/MD03** với phương thức hoạch định từng material phù hợp, hoặc ứng dụng Fiori tương đương. Chọn đúng plant, phạm vi, chế độ lập kế hoạch và quyền thực hiện.

Trong môi trường kiểm thử, lưu bằng chứng thời điểm chạy, biến thể/điều kiện chạy và đầu vào trước khi đối chiếu kết quả. Tránh kết luận từ một lần chạy khi có tiến trình cập nhật tồn, giao hàng, nhập hàng hoặc lập kế hoạch song song.

### Bước 6 — Đối chiếu đề xuất và chứng từ phát sinh

Sau lần chạy MRP, xác định:

- Có phát sinh **planned order** hoặc **purchase requisition** đúng loại và số lượng không? Việc tạo trực tiếp PR hay planned order cho hàng mua ngoài phụ thuộc thiết lập.
- Ngày bắt đầu, ngày hoàn thành, ngày cần nhận và ngày sẵn dùng có phù hợp lead time, WEBAZ, lịch nhà máy không?
- Có tín hiệu thiếu hàng, phải đẩy sớm, hủy/giảm đề xuất hoặc exception message nào?
- Các đơn mua/lệnh sản xuất đã có được giữ, sửa hoặc vẫn được firm theo chính sách không?
- Với sản xuất nhiều cấp, nhu cầu thành phần được bùng nổ từ BOM hợp lệ và gắn với lệnh/phương án sản xuất đúng chưa?
- Nếu thay đổi ảnh hưởng giao dịch thực, document flow từ yêu cầu mua → PO → GR hoặc planned order → production order → xác nhận sản xuất → GR có được kiểm chứng khi nghiệm thu tích hợp chưa?

Sự khác nhau giữa **đề xuất MRP** và **chứng từ thực thi** là điểm kiểm soát quan trọng. MRP lập kế hoạch; bộ phận mua và sản xuất còn phải xác nhận điều kiện thực tế trước khi giao/nhận hàng.

## 8. Ví dụ tính thử: phối hợp bốn tham số

### 8.1. Tình huống A — Vật tư mua ngoài hoạch định PD

Giả lập material **RM-ALU-01**, plant **P100**, đơn vị **cái**. Tại một ngày cần dùng **D**, giả định tất cả khoản nhận đã nêu đều được MRP xét là hợp lệ và đến trước nhu cầu; không có nhu cầu/nhận nào khác trong kỳ kiểm tra.

| Dữ liệu | Giá trị giả lập |
| --- | --- |
| Procurement type | Mua ngoài |
| MRP type | **PD** |
| Lot-sizing procedure ban đầu | **EX** |
| Safety stock tĩnh | **40 cái** |
| Tồn khả dụng trước các khoản nhận trong kỳ | **120 cái** |
| PO đã xác nhận, đến trước ngày D | **30 cái** |
| Nhu cầu hợp lệ tại ngày D | **160 cái** |
| Planned delivery time | **7 ngày lịch** |
| Purchasing processing time giả định đang áp dụng | **2 ngày làm việc** |
| Goods receipt processing time | **1 ngày làm việc** |

**Đề bài:** tính lượng thiếu ròng và lượng MRP cần đề xuất với EX. Sau đó, giả định chỉ đổi thủ tục thành FX và đặt **fixed lot size = 60 cái**, hãy so sánh lượng đề xuất. Cuối cùng, xác định thứ tự lập lùi ngày cung ứng.

**Đối chiếu kết quả:**

Tồn dự kiến ngay trước khi đáp ứng nhu cầu = **120 + 30 = 150 cái**.

Mục tiêu cần bao phủ tại ngày D = **160 + 40 = 200 cái** (nhu cầu cộng mức tồn đệm).

Thiếu ròng theo mô hình đơn giản = **max(0; 200 − 150) = 50 cái**.

| Trường hợp | Lượng đề xuất | Tồn dự kiến sau nhu cầu, nếu đề xuất đến kịp |
| --- | ---: | ---: |
| **PD + EX**, không có ràng buộc khác | **50 cái** | 150 + 50 − 160 = **40 cái** |
| **PD + FX = 60**, không có ràng buộc khác | **60 cái** | 150 + 60 − 160 = **50 cái** |

Với nhánh mua ngoài, MRP phải tính ngày hàng cần tới **trước ngày D đủ thời gian GR 1 ngày làm việc**, rồi tính ngược planned delivery time **7 ngày lịch** và purchasing processing time **2 ngày làm việc** nếu quy trình sử dụng khoảng này. Không thể cho ra ngày dương lịch chính xác khi chưa biết **D**, factory calendar, ngày nghỉ và quy tắc nguồn cung; không nên tự trừ “10 ngày lịch” một cách cơ học.

**Kết luận kiểm chứng:** việc đổi từ EX sang FX làm lượng dự kiến tăng từ 50 lên 60 dù nhu cầu, tồn và safety stock không đổi; PLIFZ/WEBAZ tác động chủ yếu đến **ngày** có hàng trong giả định này. Khi kiểm tra trên SAP, có thể còn chênh lệch do rounding, MOQ, source, đơn vị tính, các đề xuất đã firm hoặc nhu cầu theo từng ngày.

### 8.2. Tình huống B — Vật tư dùng điểm đặt hàng

Đây là **ca độc lập**, không cộng số liệu với tình huống A.

Vật tư **CON-BOLT-02** tại plant P100 được quản lý theo **VB**. Giả sử tồn khả dụng để kiểm tra điểm đặt hàng là **95 cái**, **reorder point = 100 cái**, **maximum stock level = 180 cái**, thủ tục lot size **HB**, không có đơn nhận hoặc ràng buộc lô khác.

Vì **95 < 100**, điều kiện bổ sung đã xuất hiện. Theo mô hình bổ sung đến tồn tối đa, lượng tham khảo là **180 − 95 = 85 cái**. Nếu sử dụng EX hoặc FX, hoặc có các thành phần tồn/nhận khác và các quy tắc loại MRP riêng, lượng đề xuất phải kiểm chứng lại theo kết quả thực tế. Reorder point **100** không phải là số lượng cần đặt; maximum stock **180** không phải safety stock.

### 8.3. Tình huống C — Bán thành phẩm tự sản xuất

Đây là **ca độc lập** với A và B. Vật tư **SFG-MOTOR-03**, plant P100, **MRP type PD**, procurement type **tự sản xuất**, lot size **EX**. Tại ngày cần dùng D có nhu cầu 35 cái, tồn khả dụng 8 cái, safety stock 5 cái, không có khoản nhận khác.

Thiếu ròng dự kiến = **35 + 5 − 8 = 32 cái**; trong điều kiện đơn giản, planned order sẽ hướng tới **32 cái**. Nếu **DZEIT = 4 ngày làm việc** và **WEBAZ = 1 ngày làm việc**, kế hoạch cơ bản cần hoàn tất sản xuất trước ngày vật tư sẵn dùng đủ một ngày xử lý GR, và phải tính lùi thêm thời gian sản xuất. Ngày thực tế có thể khác khi routing, scheduling margin, lịch nhà máy hoặc nguyên liệu cấp dưới ảnh hưởng. Kiểm tra tiếp **dependent requirements** cho linh kiện của SFG-MOTOR-03 sau khi bùng nổ BOM.

## 9. Các bài kiểm thử chức năng (UAT) đề nghị

| Ca | Thiết lập / dữ liệu đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| **U01 — PD + EX** | Nhu cầu có ngày, tồn và khoản nhận xác định, không ràng buộc lô | Đề xuất bù lượng thiếu ròng và có ngày nhận hợp lệ |
| **U02 — PD + FX** | Giữ đầu vào U01, đổi FX với cỡ lô cố định | Lượng đề xuất thay theo cỡ lô; giải thích phần dư |
| **U03 — Min/max lot và rounding** | Áp dụng giới hạn hoặc bội số cho cùng vật tư | Lượng đề xuất phản ánh đúng quy tắc cấu hình, không chỉ lượng thiếu |
| **U04 — VB chạm ngưỡng** | Tồn tính cho reorder point xuống dưới ngưỡng | MRP nhận biết điều kiện bổ sung theo logic VB |
| **U05 — VB chưa chạm ngưỡng** | Tồn vẫn trên ngưỡng trong khi có yêu cầu bán chưa được loại MRP xét | Không suy theo PD; xác minh cách MRP type xử lý yêu cầu bên ngoài |
| **U06 — VM thiếu dữ liệu forecast** | Thiếu/không đủ dữ liệu tiêu thụ phù hợp | Nhận diện nguyên nhân kết quả điểm đặt hàng không như mong đợi |
| **U07 — Safety stock tăng** | Giữ các dữ liệu khác, tăng EISBE theo phê duyệt | Lượng/ngày bổ sung thay hợp lý, không tạo đúp do đã có lệnh firm |
| **U08 — Lead time mua** | Tăng PLIFZ, giữ nguyên nhu cầu và lượng thiếu | Ngày hành động mua sớm hơn khi lập lùi, exception nếu không kịp |
| **U09 — GR processing time** | Tăng WEBAZ với ngày cần dùng cố định | Ngày hàng phải đến/sản xuất hoàn tất sớm hơn phù hợp |
| **U10 — Lead time sản xuất** | Procurement type E, có DZEIT và routing | So sánh ngày basic scheduling với ngày theo routing nếu kích hoạt |
| **U11 — Plant/MRP area khác** | Cùng material, hai plant hoặc MRP area có tham số khác | Đề xuất tách đúng phạm vi dữ liệu, không lấy nhầm safety stock |
| **U12 — Tồn không khả dụng** | Có hàng bị blocked/chờ kiểm định | Không tự gộp toàn bộ tồn vật lý thành tồn khả dụng; đối chiếu cách MRP xét |
| **U13 — Đề xuất đã firm** | Có PR/planned order đã firm trước khi thay thông số | Kết quả tuân cơ chế firming; không mặc định tự sửa chứng từ đã cố định |
| **U14 — BOM nhiều cấp** | Thành phẩm PD với BOM hợp lệ, thay thời gian/lot của thành phẩm | Nhu cầu linh kiện và ngày cấp phát được tạo/điều chỉnh có thể giải thích |
| **U15 — Tích hợp MM/PP/FI-CO** | Chuyển đề xuất thành PO hoặc production order và thực hiện nhận hàng | Số lượng, ngày, tồn kho và hạch toán phát sinh ở bước thực thi đúng |

Biên bản UAT tối thiểu ghi: **material, plant/MRP area, ảnh chụp tham số, trạng thái stock/requirements trước chạy, điều kiện chạy MRP, đề xuất/chứng từ tạo ra, exception, kết quả mong đợi, kết quả quan sát và đánh giá Pass/Fail**. Trường hợp kết quả khác phép tính tay nhưng phù hợp cấu hình thì phải ghi rõ giả định hoặc yếu tố đã bỏ sót, không tự động đánh dấu lỗi.

## 10. Xử lý sai lệch thường gặp

| Triệu chứng | Nguyên nhân cần xem | Cách kiểm chứng |
| --- | --- | --- |
| Có nhu cầu nhưng không phát sinh đề xuất | ND, chọn sai plant/area, nhu cầu không MRP-relevant, có khoản nhận bù, planning file/chế độ chạy | Kiểm tra DISMM, stock/requirements đúng phạm vi và log chạy |
| Mua nhiều hơn lượng thiếu tính tay | FX, min lot, rounding, max-stock, safety stock, nhiều nhu cầu ở các ngày khác | Đọc DISLS, giới hạn lô, EISBE và từng dòng đề xuất |
| Không đặt hàng khi có sales order | VB/VM không xét yêu cầu theo giả định của người kiểm thử, tồn trên reorder point | Xác minh Customizing MRP type và tồn được xét tại ngưỡng |
| Đặt hàng trước quá xa | PLIFZ/DZEIT/WEBAZ lớn, safety time, lịch, scheduling margin | So ngày nhu cầu, ngày nhận, ngày bắt đầu và thông số lập lịch |
| Đặt hàng quá muộn | Lead time bằng 0, thiếu lịch nhà cung cấp, dữ liệu nguồn cung sai | Đối chiếu PLIFZ, purchase processing, WEBAZ và exception messages |
| Safety stock dường như không được bảo vệ | Sai MRP type, sai plant/area, thay đổi tồn theo trạng thái, nhu cầu vượt khả năng bổ sung | Tính tồn dự kiến theo thời gian, kiểm tra phạm vi tính tồn và kết quả MRP |
| Lệnh kế hoạch không thay dù sửa material | Planned order/PR firm, kỳ cố định, planning time fence, chế độ lập kế hoạch | Kiểm tra trạng thái firming, time fence và xử lý ngoại lệ |
| Ngày linh kiện không khớp thành phẩm | BOM/routing/production version, lot size, scheduling, định mức hao hụt | Kiểm tra kế hoạch nhiều cấp, nhu cầu phụ thuộc và tài liệu sản xuất |
| Tồn kho kế toán khác dự kiến từ MRP | MRP proposal chưa được thực hiện; hàng chờ GR, ghi sổ lỗi, khác loại tồn | Đối chiếu material documents, goods movements và chứng từ FI phát sinh |

**Thứ tự điều tra khuyến nghị:** kiểm tra đúng đối tượng/phạm vi → đọc nhu cầu và khoản nhận theo ngày → xác nhận MRP type → tính lượng thiếu → áp dụng lot size/safety stock → kiểm tra lead time và lịch → xem firming/ngoại lệ → so với chứng từ thực thi. Trình tự này giúp xác định nguyên nhân thực trước khi sửa dữ liệu chủ hoặc cấu hình.

## 11. Checklist nghiệm thu và câu hỏi tự kiểm tra

- [ ] Xác định đúng material, plant, MRP area và procurement type.
- [ ] Xác nhận mã **MRP type** và ý nghĩa của nó theo Customizing đang dùng.
- [ ] Kiểm tra thủ tục **lot-sizing**, min/max/fixed lot và rounding khi áp dụng.
- [ ] Phân biệt **reorder point**, **maximum stock** và **safety stock**.
- [ ] Đối chiếu tồn khả dụng theo trạng thái, các khoản nhận và nhu cầu đúng thời điểm.
- [ ] Kiểm tra **PLIFZ**, **DZEIT**, **WEBAZ**, lịch và khả năng lập lịch chi tiết.
- [ ] Tính thử lượng thiếu và ngày nhận; đối chiếu với kết quả **MRP** và exception message.
- [ ] Kiểm tra chứng từ đã firm và khác biệt giữa planned proposal với PO/production order thực tế.
- [ ] Lưu bằng chứng UAT, nguyên nhân ngoại lệ, chấp thuận của nghiệp vụ và tác động MM/PP/FI-CO.

**Tự kiểm tra:**

1. Vì sao việc đặt **MRP type = VB** không bảo đảm mọi sales order đều tạo yêu cầu mua như khi dùng **PD**?
2. Một vật tư thiếu 50 cái nhưng MRP đề xuất 60 cái. Hãy liệt kê ít nhất ba tham số cần kiểm tra trước khi kết luận lỗi.
3. Tại sao **safety stock = 40 cái** không đồng nghĩa **reorder point = 40 cái**?
4. Vật tư được giao tới kho đúng ngày cần dùng nhưng cần thêm một ngày kiểm định. Thông số nào và điểm nào của chuỗi lập lịch cần đối chiếu?
5. Vì sao việc đổi lead time trong material master chưa chắc thay ngày của purchase order hoặc production order đã được xác nhận?

**Ý chính cần nhớ:** **MRP type** quyết định cơ chế lập kế hoạch; **lot size** quyết định kích thước lô bổ sung; **safety stock** bảo vệ mức tồn dự phòng; **lead time** quyết định thời điểm phải bắt đầu hành động. Đối với SAP Functional, một cấu hình chỉ được coi là phù hợp khi số lượng, ngày đề xuất và chuỗi chứng từ liên quan đều có thể được giải thích và kiểm chứng bằng dữ liệu nghiệp vụ thực tế.
