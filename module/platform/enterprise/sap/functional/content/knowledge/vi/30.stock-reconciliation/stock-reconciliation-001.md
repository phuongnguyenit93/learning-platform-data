# Xác định phạm vi Inventory Management, quản lý kho và giải pháp WM hoặc EWM

## 1. Vì sao phải xác định ranh giới quản lý tồn kho?

Trong **SAP Functional**, công việc đối chiếu tồn kho đòi hỏi hiểu rõ ba khái niệm liên quan nhưng có mức chi tiết và trách nhiệm khác nhau: **Inventory Management (MM-IM)**, **quản lý hoạt động kho vật lý**, và **giải pháp Warehouse Management (WM) hoặc Extended Warehouse Management (EWM)**. Nếu không chốt ranh giới này ngay từ đầu, nhóm triển khai dễ nhầm “hàng đã nhập sổ” với “hàng đã được xếp vào ô kệ”, dùng sai báo cáo để kiểm tra chênh lệch hoặc thiết kế nghiệp vụ không khớp thực tế.

Ví dụ, một lô hàng 100 EA đã được ghi nhận tăng tồn trong MM-IM nhưng mới có 70 EA được đưa lên kệ; 30 EA vẫn nằm tại khu vực nhận hàng. Tùy thời điểm ghi nhận GR và cách tích hợp, tổng tồn giữa hai lớp có thể đã khớp **100 EA**, dù tác vụ putaway vẫn còn mở. Trường hợp này là **chưa hoàn tất di chuyển nội bộ**, không tự động là mất 30 EA. Ngược lại, nếu kiểm kê vật lý chỉ thấy 99 EA, đó có thể là sai lệch thực cần điều tra trước khi điều chỉnh sổ.

Chủ đề thuộc chương **Đối chiếu tồn kho**, kết nối phạm vi cấu hình và kiểm chứng quy trình SAP về mua hàng (MM), bán hàng (SD), sản xuất (PP), logistics (WM/EWM), quản lý tồn kho (MM-IM) và kế toán (FI/CO). Tính khả dụng để giao hàng, vị trí vật lý, số lượng trên sổ và giá trị hạch toán là những góc nhìn khác nhau; cần đối chiếu bằng chứng từ và trạng thái.

Sau bài học, người học có thể:

1. Phân biệt **tồn kho cấp plant/storage location** với **tồn và tác vụ cấp warehouse/storage bin**, chỉ ra hệ thống nào quản lý từng quyết định nghiệp vụ.
2. Xác định một điểm lưu kho nên dùng **chỉ MM-IM**, **WM/Stock Room Management** hoặc **EWM** dựa trên quy trình, độ phức tạp và kiến trúc hiện có.
3. Vẽ được luồng mua vào, cấp phát sản xuất, chuyển vị trí trong kho và giao khách, chỉ rõ điểm phát sinh chứng từ IM, warehouse và FI.
4. Đọc đúng khác biệt giữa **hàng ghi sổ, hàng đang dịch chuyển và hàng vật lý**, tránh quy kết chênh lệch do giao dịch chưa hoàn tất thành thất thoát.
5. Chuẩn bị ma trận phạm vi, trường dữ liệu chủ, quyền phê duyệt, tiêu chí kiểm thử UAT và mẫu đối soát cho dự án SAP.

**Phạm vi áp dụng:** Bài dùng khái niệm phổ biến trong SAP ERP/ECC và SAP S/4HANA. Thuật ngữ *classic LE-WM* thường gắn với kiến trúc ERP truyền thống; trong S/4HANA, lựa chọn **Stock Room Management** và **EWM** cần được đánh giá theo phiên bản, giới hạn chức năng, lộ trình sản phẩm và giấy phép thực tế của doanh nghiệp. **Embedded EWM** và **decentralized EWM** đều là các phương án triển khai có thể gặp. Không suy diễn một giao dịch, tùy chọn cấu hình hay quyền sử dụng được hỗ trợ trong mọi bản phát hành.

## 2. Ba lớp trách nhiệm và nguồn dữ liệu

### 2.1. Inventory Management (MM-IM)

**MM-IM** quản lý số lượng tồn và luồng nhập, xuất, chuyển loại tồn hoặc chuyển nơi lưu giữ theo các đối tượng nghiệp vụ của ERP. Những chiều dữ liệu thường gặp là **material, plant, storage location, batch, stock type, special stock** và các đối tượng sở hữu/đánh giá liên quan. Một **goods movement** có thể phát sinh *material document*; nếu có tác động giá trị thuộc phạm vi hạch toán, hệ thống còn tạo chứng từ kế toán theo cấu hình định giá và tài khoản.

Các tình huống MM-IM điển hình:

- Nhập hàng từ đơn mua (ví dụ movement type **101** trong luồng phù hợp), đảo nhập sai (**102** theo trường hợp).
- Xuất nguyên vật liệu cho sản xuất (ví dụ **261**) hoặc xuất cho cost center (**201**), theo cấu hình và loại nghiệp vụ.
- Chuyển storage location cùng plant (ví dụ **311**) hoặc chuyển giữa các loại stock như quality inspection/unrestricted sau khi đủ điều kiện.
- Ghi nhận inventory differences sau kiểm kê đã được phê duyệt, trả hàng hoặc hủy chứng từ.

**MM-IM không bắt buộc biết chính xác pallet nằm tại dãy kệ, ô kho hoặc tuyến xe nâng nào.** Doanh nghiệp có thể quản lý được số lượng tài chính ở mức storage location mà vẫn chưa có quy trình quản lý ô kệ hoặc nhiệm vụ di chuyển chi tiết.

### 2.2. Quản lý kho vật lý (warehouse operations)

Quản lý kho vật lý trả lời **hàng đang ở đâu và nhân viên cần thực hiện thao tác nào**: nhận hàng, kiểm đếm, dán nhãn, cất hàng (*putaway*), bổ sung vị trí lấy hàng (*replenishment*), lấy hàng (*picking*), đóng gói (*packing*), chuẩn bị xuất (*staging*), chất xe và kiểm kê theo vị trí. Một kho có thể thực hiện các công việc này bằng giấy, bảng tính, thiết bị quét hoặc phần mềm WMS chuyên biệt.

Trong SAP, có thể sử dụng WM hoặc EWM để tạo và xác nhận các công việc kho. Việc **hàng đã được ghi nhận tại storage location** và việc **nhiệm vụ đưa hàng đến storage bin đã được xác nhận** thường là hai sự kiện khác nhau, phải kiểm tra cả hai khi đối soát.

### 2.3. Warehouse Management (WM) và Extended Warehouse Management (EWM)

| Chiều so sánh | MM-IM | Classic WM / Stock Room Management | EWM |
| --- | --- | --- | --- |
| Trọng tâm | Tồn ở cấp ERP, luồng hàng và liên kết giá trị kế toán | Tồn theo vị trí/ô kệ, tác vụ nhập–xuất–di chuyển kho | Thực thi và tối ưu quy trình kho chi tiết, kết nối vận hành |
| Đơn vị tổ chức thường dùng | Plant, storage location | Warehouse number, storage type, section, storage bin | Warehouse number, storage type, section, storage bin và nhiều đối tượng quy trình |
| Đối tượng thao tác điển hình | Goods movement, material document | Transfer requirement, transfer order, quant, bin | Warehouse request/delivery, warehouse task, warehouse order, stock/HU |
| Mức chi tiết vị trí | Không bắt buộc chi tiết bin | Có bin và quants | Có bin, stock category, HU, tasks và trạng thái vận hành |
| Quy trình thường gặp | GR/GI, transfer posting, physical inventory | Putaway, picking, chuyển vị trí, kiểm kê kho theo khả năng triển khai | Putaway/picking theo chiến lược, wave, RF, HU, staging, labor/resource và nhiều chức năng nâng cao tùy cấu hình |
| Liên hệ FI/CO | Goods movement có thể hạch toán giá trị | Chuyển bin thuần túy thường không tự tạo bút toán FI | Warehouse task thuần túy thường không tự tạo FI; các bước goods movement liên quan IM có thể hạch toán |
| Cách đối soát | Tồn theo material/plant/sloc và loại tồn | IM ↔ WM totals ↔ quants/bin ↔ trạng thái transfer order | ERP/IM ↔ EWM stock ↔ HU/bin/warehouse tasks ↔ integration status |

**Không gọi WM và EWM là cùng một phân hệ với các tên màn hình khác nhau.** Chúng có mô hình dữ liệu, chứng từ, khả năng cấu hình và cơ chế tích hợp khác nhau. Đánh giá cần dựa trên phiên bản, độ phức tạp kho và yêu cầu tích hợp thực tế.

## 3. Xác định phạm vi tổ chức và hệ thống quản lý

### 3.1. Bắt đầu từ plant, storage location và warehouse number

Trong MM-IM, **plant** là đơn vị tổ chức phục vụ logistics và hoạch định; **storage location (sloc)** xác định phạm vi tồn trong plant. Với kho được quản lý chi tiết, hệ thống có thể gán các **plant–storage location** tới một **warehouse number** theo thiết kế và giới hạn tích hợp. Warehouse number bao trùm cấu trúc vị trí và quy trình kho; bên trong còn có storage type và storage bin. Không mặc định quan hệ luôn là một plant = một warehouse hoặc một storage location = một bin.

| Cấp/đối tượng | Ví dụ minh họa | Câu hỏi khi xác định phạm vi |
| --- | --- | --- |
| Company code | C100 | Đơn vị pháp nhân và sổ cái nào nhận giá trị tồn? |
| Valuation area | Theo plant hoặc company code, tùy thiết lập | Giá trị vật tư được xác định ở cấp nào? |
| Plant | P100 | Nơi nào mua/nhận/sản xuất/xuất hàng? |
| Storage location | R001 (nguyên liệu), F001 (thành phẩm) | Cần tách tồn IM theo khu vực hoặc mục đích nào? |
| Warehouse number | W01 | Kho vật lý nào cần quản lý nhiệm vụ/ô kệ? |
| Storage type | RECEIVING, RACK, STAGING | Đang lưu hàng ở khu nhận, kệ, chờ xuất hay khu khác? |
| Storage bin | RACK-A-01-02 | Hàng nằm tại vị trí nào để nhân viên quét/kiểm đếm? |
| Stock identifier | Material, batch, owner, stock type, HU... | Lô hàng nào được phép chuyển/lấy và thuộc quyền sở hữu nào? |

**Lưu ý:** Ví dụ mã tổ chức trên chỉ dùng để minh họa; cách tổ chức và thuộc tính thực tế phụ thuộc mô hình dữ liệu của dự án. Trong EWM, các trường như stock type, party entitled to dispose, owner và HU có thể quan trọng để ánh xạ đúng tồn ERP. Không quy đổi mọi stock category của EWM sang một nhãn IM nếu chưa kiểm tra cấu hình mapping.

### 3.2. Kiểm tra phạm vi kho theo quy trình trước khi chọn giải pháp

Cần khảo sát cho **từng kho**, không chọn cùng một giải pháp chỉ vì các kho thuộc cùng công ty:

| Câu hỏi khảo sát | Trường hợp đơn giản | Trường hợp phức tạp cần xem WM/EWM |
| --- | --- | --- |
| Có cần biết vị trí chính xác không? | Chỉ cần tổng tồn theo sloc | Cần bin, quét mã, chiến lược nhập/xuất |
| Số lượng giao dịch và nhân sự | Ít chuyển động, xử lý thủ công | Nhiều ca, thiết bị quét/RF, khối lượng giao dịch lớn |
| Đơn vị xử lý vật lý | Đếm từng kiện, ít phân tách | Pallet, carton, **handling unit (HU)**, lô, serial |
| Tác vụ cần điều phối | Nhập/xuất trực tiếp | Putaway, picking, replenishment, staging, wave, cross-docking |
| Hệ thống vận hành | Chỉ dùng ERP | RF, tự động hóa kho, băng chuyền, WCS/MFS, 3PL |
| Chỉ tiêu quản lý | Tồn theo mã và kho | Năng suất, tuyến lấy hàng, tồn theo bin/HU, sai lệch kiểm đếm |
| Tích hợp và độ trễ | Có thể ghi nhận trực tiếp trong ERP | Nhiều bước thực thi và đồng bộ ERP–warehouse |

**Nguyên tắc chọn sơ bộ:** Kho đơn giản không cần truy bin có thể vận hành bằng MM-IM. Nếu cần quản lý bin và các tác vụ kho cơ bản, xem khả năng **WM/Stock Room Management** theo hệ thống hiện hành. Nếu cần mạng lưới quy trình kho nhiều bước, HU, wave, RF, yard, tích hợp tự động hóa hoặc điều phối nâng cao, đánh giá **EWM**. Đây là định hướng phân tích, không thay bản đánh giá phiên bản, chức năng được cấp phép và tổng chi phí vận hành.

### 3.3. Lựa chọn WM hay EWM cần quyết định những gì?

| Tiêu chí quyết định | Cần chốt trong tài liệu phạm vi |
| --- | --- |
| Hệ thống gốc | ECC, S/4HANA và release; tình trạng WM hiện tại nếu có |
| Mức độ nghiệp vụ | Putaway/pick cơ bản hay cần quản lý HU, RF, wave, dock, cross-docking, automation |
| Phương án triển khai | EWM embedded trong S/4HANA hay EWM chạy hệ thống riêng; khả năng hỗ trợ theo release |
| Tích hợp giao dịch | GR, GI, posting change, delivery, sản xuất, stock transfer, kiểm kê |
| Dữ liệu gốc và master | Plant–sloc–warehouse mapping, bin, product/warehouse data, HU/batch/serial |
| Hệ thống ngoại vi | Thiết bị RF, cân, máy in nhãn, MES, TMS, WCS, 3PL hoặc EDI |
| Khả năng vận hành | Khối lượng và thời gian xử lý, năng lực hỗ trợ lỗi queue, truy vết, giám sát |
| Chuyển đổi dữ liệu | Cutover tồn kho, mapping bin/HU, chứng từ giao dở, so sánh tồn trước/sau |
| Kiểm soát | Phân quyền tạo/duyệt điều chỉnh, kiểm kê, audit trail, quy tắc khóa giao dịch |

**Đầu ra bước khảo sát** cần là danh mục từng plant–storage location: có/không quản lý vị trí, warehouse number liên kết, giải pháp vận hành mục tiêu, quy trình trong phạm vi, luồng tích hợp, chủ dữ liệu và ngoại lệ cần xử lý. Không nên chỉ ghi “triển khai EWM” mà thiếu danh sách kho, loại chứng từ và điểm giao giữa các phân hệ.

## 4. Phân biệt dữ liệu chủ, tồn theo sổ và tồn theo vị trí

### 4.1. Các lớp dữ liệu cần đối chiếu

| Lớp dữ liệu | Nội dung | Thường do đâu quản lý? |
| --- | --- | --- |
| Material master / product | Mã hàng, đơn vị tính, batch/serial, thông tin MRP, định giá | ERP và đồng bộ/mapping sang hệ thống kho khi cần |
| Plant, storage location | Nơi quản lý tồn trên sổ số lượng | MM-IM |
| Warehouse cấu trúc | Warehouse number, storage type, bin, work center | WM/EWM |
| Stock category / ownership | Unrestricted, quality inspection, blocked, consignment, project... | MM-IM và các đối tượng ánh xạ tương ứng trong WM/EWM |
| Bin stock / quant | Lượng theo vị trí, material, batch và thuộc tính | WM hoặc EWM |
| Handling unit (HU) | Đơn vị vật lý được đóng gói, mã HU, nội dung, vị trí | EWM và các chức năng HU liên quan |
| Goods movement | Nhập, xuất, chuyển loại tồn/chuyển sloc | MM-IM; kích hoạt/cập nhật warehouse tùy tích hợp |
| Warehouse task/transfer order | Hướng dẫn và xác nhận di chuyển nội bộ | EWM task hoặc WM transfer order |
| Kế toán tồn kho | Giá trị tồn, chênh lệch kiểm kê, tài khoản theo nguyên tắc định giá | FI/CO/MM valuation |

**Tồn theo sổ không nhất thiết bằng tồn khả dụng để picking.** Hàng trong quality inspection, blocked stock, khu chờ nhận hoặc HU chưa sẵn sàng có thể đã hiện trong một loại tồn của hệ thống nhưng chưa được phép chọn để giao. Chỉ so các lượng **cùng material, plant/sloc, batch, stock type, owner và cùng thời điểm/cutoff** mới có ý nghĩa.

### 4.2. “Một số lượng” có thể xuất hiện ở nhiều nơi mà không bị tính trùng

Ví dụ một pallet 20 EA đã có trong tổng stock MM-IM, đồng thời được thể hiện như một quant/HU 20 EA ở vị trí RECEIVING của EWM. Đó là **hai biểu diễn của cùng một lô hàng ở hai cấp chi tiết**, không phải tổng tồn 40 EA. Khi pallet được chuyển sang bin RACK, tổng IM có thể vẫn 20 EA; thay đổi là **vị trí trong kho**, không phải một receipt mới.

Ngược lại, nếu một nguồn dữ liệu ghi 20 EA ở RECEIVING và 20 EA ở RACK cùng lúc do tác vụ đang mở, cần đọc **trạng thái và cách báo cáo thể hiện stock/warehouse task**. Không cộng một dòng task chưa xác nhận với một dòng on-hand như hai quants vật lý độc lập.

## 5. Phân định trách nhiệm trong các luồng nghiệp vụ

### 5.1. Nhập hàng từ nhà cung cấp và putaway

Một luồng thường gặp gồm **PO → inbound delivery (nếu có) → kiểm đếm/nhận hàng → goods receipt (GR) → putaway → hoàn tất tác vụ kho**. Thứ tự tác vụ warehouse và thời điểm ghi nhận GR khác nhau tùy cách triển khai WM/EWM, phương thức receiving, kho có dùng inbound delivery và chiến lược tự động hạch toán. Không áp một sơ đồ cứng cho mọi dự án.

| Chặng | Trách nhiệm chính | Bằng chứng đối soát |
| --- | --- | --- |
| Mua hàng | Xác định vật tư, nhà cung cấp, lượng, ngày dự kiến và PO | PO/item, inbound delivery nếu dùng |
| Nhận và kiểm đếm | Ghi nhận hàng thực đến, số kiện, batch/serial, chênh lệch/thiệt hại | Receipt/warehouse document, biên bản, HU |
| Ghi nhận GR ở mức ERP | Tăng lượng theo loại stock, plant/sloc phù hợp; định giá nếu có | Material document, FI document nếu phát sinh |
| Putaway | Chuyển hàng từ khu nhận vào vị trí được đề xuất | WM transfer order hoặc EWM warehouse task và xác nhận |
| Đóng luồng | Kiểm tra GR, putaway, stock status, quantity và chứng từ chưa hoàn tất | Báo cáo stock theo IM và WM/EWM, open tasks |

**Lỗi diễn giải phổ biến:** thấy GR 100 EA nhưng chỉ có 70 EA trong rack rồi kết luận “thiếu 30 EA”. Phải kiểm tra **30 EA có nằm ở RECEIVING/GR area/putaway bin hoặc task chưa hoàn tất không**. Nếu đúng, tổng tồn kho có thể hoàn toàn khớp, chỉ có tồn chưa được đưa vào vị trí lưu trữ mong muốn.

### 5.2. Xuất hàng cho khách hàng

Luồng khái quát: **sales order → outbound delivery → xác định hàng cần lấy → picking → packing/staging → post goods issue (PGI)**. Với WM/EWM, dữ liệu picking có thể được thực hiện và xác nhận bằng transfer order/warehouse task. **PGI** là cột mốc làm giảm tồn trong ERP và thường kích hoạt hạch toán liên quan đến giá vốn đối với hàng có giá trị, tùy loại giao dịch và cấu hình.

| Thời điểm | Có thể thấy trên hệ thống | Không được tự kết luận |
| --- | --- | --- |
| Outbound delivery đã tạo | Hàng được yêu cầu giao, có số lượng/lịch dự kiến | Đã xuất kho hoặc đã ghi giá vốn |
| Picking đã xác nhận | Hàng đã được lấy/chuyển đến khu staging theo quy trình | PGI chắc chắn đã post |
| PGI đã post | Có goods movement, tồn ERP giảm theo thiết kế | Mọi tác vụ vận chuyển/chất xe đã đóng |
| Giao hàng hoàn tất | Chứng từ xác nhận giao/POD nếu có | Kế toán đã thu tiền hoặc hóa đơn đã được thanh toán |

Khi hệ thống hiển thị hàng đã pick nhưng MM-IM chưa giảm tồn, cần kiểm tra **PGI và trạng thái đồng bộ** trước khi coi là chênh số. Ngược lại, khi PGI đã ghi nhưng kho còn hiển thị lượng chưa xuất, kiểm tra tiến trình cập nhật, task, queue và điều chỉnh bằng chứng từ phù hợp.

### 5.3. Cấp phát nguyên vật liệu cho sản xuất

Nhu cầu xuất phát từ production order/dependent requirement; vật tư có thể được pick, staging vào khu sản xuất rồi mới post **goods issue (GI)** theo quy trình. Trong doanh nghiệp dùng EWM, kho có thể thực hiện **production material staging** theo production supply area hoặc delivery-based/advanced production integration, tùy giải pháp. Staging nội bộ thường là **di chuyển vị trí**, còn GI cho lệnh sản xuất làm giảm stock ERP và có thể ghi chi phí cho lệnh.

Phải kiểm tra **lượng đã staging**, **lượng đã GI**, **lượng sử dụng thực**, **phần hoàn lại** và **số còn trong production supply area**; không cộng hoặc trừ lại staging như thể mọi pallet đã xuất khỏi sổ tồn.

### 5.4. Chuyển hàng giữa các bin và giữa các storage location

| Tình huống | Tác động điển hình | Đối tượng cần kiểm tra |
| --- | --- | --- |
| Bin A → bin B trong cùng warehouse, không đổi stock category | Thay đổi vị trí vật lý, **thường không đổi tổng stock IM** | Transfer order/task, source bin, destination bin, confirmation |
| Storage location S001 → S002 trong cùng plant | Có thể là transfer posting làm đổi tồn theo sloc | Material document và warehouse follow-up theo mapping |
| Chuyển stock quality inspection → unrestricted | Đổi loại tồn; khả năng cấp phát có thể đổi | Chứng từ posting change, kiểm soát chất lượng, stock mapping |
| Plant A → plant B | Thay đổi tồn giữa plant, có thể có stock in transit và luồng vận chuyển | STO/transfer, GI/GR, stock in transit, valuation và documents |
| Chuyển hàng qua 3PL hoặc kho ngoài | Phụ thuộc ownership, loại stock, hợp đồng và tích hợp | Chứng từ chuyển quyền sở hữu/ghi nhận vật lý, interface và đối soát |

Không dùng một chuyển bin thuần túy để sửa chênh lệch stock IM; cũng không tạo transfer posting IM nếu cần chỉ sửa vị trí mà không thay plant/sloc/loại stock. Hai thao tác giải quyết các vấn đề khác nhau.

### 5.5. Sơ đồ dữ liệu xuyên các lớp

~~~mermaid
flowchart TD
    A["Mua hàng / bán hàng / sản xuất"] --> B["Chứng từ nguồn: PO, delivery, production order"]
    B --> C["MM-IM: material, plant, sloc, stock type"]
    C --> D["Goods movement / material document"]
    D --> E["FI/CO: bút toán giá trị hoặc chi phí nếu phát sinh"]
    B --> F["Quy trình kho WM hoặc EWM"]
    F --> G["Bin, stock/quant, HU và tác vụ kho"]
    G --> H["Xác nhận putaway, pick, staging, relocation"]
    H --> I["Đối soát trạng thái và số lượng"]
    D --> I
    I --> J{"Khớp cùng phạm vi và thời điểm?"}
    J -->|"Có"| K["Kết thúc kiểm soát"]
    J -->|"Không"| L["Kiểm tra stock category, open task, queue, chứng từ và kiểm kê"]
    L --> I
~~~

Mũi tên cho thấy **các điểm cần đối chiếu** chứ không áp đặt thứ tự kỹ thuật một chiều. EWM embedded có những nghiệp vụ trao đổi nội bộ hệ thống, EWM decentralized có thêm giao tiếp giữa hệ thống; cả hai đều cần phân định lúc nào IM được cập nhật và lúc nào warehouse task được xác nhận.

## 6. Phương pháp đối chiếu số lượng và giá trị tồn kho

### 6.1. Định nghĩa rõ đối tượng đối chiếu

Trước khi so, viết lại tập dữ liệu theo cùng **material, plant, storage location, batch, stock category, owner/special stock, đơn vị, thời điểm chốt**. Với warehouse data cần thêm **warehouse number, storage type/bin/HU** để phân tích chi tiết; chỉ cộng về cấp ERP sau khi đã xác nhận mapping.

Các câu hỏi cần trả lời:

- IM đang có tồn unrestricted, quality inspection, blocked hay stock đặc biệt? Warehouse data ánh xạ những loại này như thế nào?
- Các bin RECEIVING, RACK, STAGING, WORK CENTER, DAMAGED, INTERIM... có thuộc cùng phạm vi không?
- Có stock in transit, consignment, project stock hoặc stock tại bên nhận gia công không? Ai là chủ sở hữu và có nằm trong phạm vi đánh giá không?
- Có transaction nào chưa post hoàn chỉnh, transfer task chưa confirm, interface/queue đang lỗi hoặc chênh thời điểm chụp báo cáo?
- Đơn vị base UoM đã được quy đổi đúng chưa? Với vật tư quản lý batch/serial/HU, số lượng được cộng có cùng đối tượng không?

### 6.2. Ba phép đối chiếu khác nhau

**Đối chiếu ngang cấp số lượng:** so tổng IM với tổng WM/EWM được quy đổi về **cùng phạm vi** tại một thời điểm có thể đối sánh. Chỉ tính stock buckets hợp lệ và lưu danh sách ngoại lệ đang treo. Một số cấu hình tích hợp có thời điểm ghi nhận lệch nhau; khi đó cần ghi nhận **chênh lệch thời gian có giải thích** thay vì lập tức chỉnh stock.

**Đối chiếu vị trí vật lý:** so chi tiết bin/quant/HU với kiểm kê thực tế. Một item có thể nằm tại khu nhận chứ chưa được đưa lên rack, hoặc đã pick đưa vào staging mà chưa PGI; cần đọc trạng thái của các nhiệm vụ để không đánh dấu nhầm là mất hàng.

**Đối chiếu giá trị:** so số lượng, giá vật tư, phương pháp đánh giá, kỳ hạch toán, tài khoản tồn kho và bút toán chênh lệch kiểm kê. Số lượng khớp không tự bảo đảm giá trị FI đúng; ngược lại hai giá trị bằng nhau không chứng minh số lượng từng batch/bin đều khớp.

Một công thức kiểm tra biến động tồn số lượng ở cùng phạm vi:

~~~text
Closing stock quantity
  = Opening stock quantity
  + Goods receipts / transfers in thuộc phạm vi
  - Goods issues / transfers out thuộc phạm vi
  +/- Posting changes, returns, reversals và inventory adjustments
~~~

Đây là **công thức số lượng**, không phải công thức định giá FI. Phải phân biệt chuyển từ bin này sang bin khác (không thay tổng IM) và chuyển qua ranh giới plant/sloc hay stock category (có thể làm thay lượng ở từng bucket).

### 6.3. Ví dụ: số lượng khớp nhưng putaway còn mở

**Dữ liệu giả lập** cho vật tư **MAT-A100**, plant **P100**, sloc **S001** thuộc phạm vi kho **W01**; đơn vị **EA**. Sau khi nhận hàng và post GR phù hợp, MM-IM ghi tồn unrestricted **160 EA**. Kho báo:

| Vị trí kho được tính trong phạm vi | Số lượng hiện có | Tình trạng |
| --- | ---: | --- |
| Bin lưu trữ RACK | 100 EA | Đã putaway và xác nhận |
| Khu nhận RECEIVING | 40 EA | Chờ putaway |
| Khu chuẩn bị xuất STAGING | 20 EA | Đã pick nội bộ, chưa PGI |
| **Tổng stock theo vị trí** | **160 EA** | |

**Đối chiếu cùng phạm vi:** IM 160 − WM/EWM 160 = **0 EA**. Tồn giữa hai lớp khớp dù **40 EA chưa putaway** và **20 EA đang staging**. Các open tasks là **vấn đề vận hành** phải theo dõi; không tự ghi xuất/hủy 60 EA trên IM.

Giả sử trong kỳ kiểm kê sau đó, số đếm có xác nhận thực tế là **99 EA trong RACK**, **40 EA trong RECEIVING** và **20 EA trong STAGING**, tức **159 EA**. Chênh kiểm kê là **−1 EA** so với tổng ghi sổ 160 EA. Cần khóa phạm vi thời điểm, kiểm tra quét mã, batch, hàng chuyển đang mở và chứng từ chưa post, rồi phê duyệt chênh kiểm kê theo quy trình trước khi điều chỉnh. Nếu giá trị kiểm kê của vật tư giả định được tính đơn giản theo **75.000 VND/EA** và không có yếu tố định giá khác, tác động giá trị minh họa của thiếu 1 EA là **75.000 VND**. Bút toán thực tế phụ thuộc phương pháp đánh giá, giá hiện hành, loại movement, tài khoản được cấu hình và kỳ hạch toán.

**Điểm kiểm soát:** Không dùng tổng 100 EA tại rack để đối chiếu với 160 EA IM rồi báo thiếu 60 EA; phải xác định phạm vi của các khu nhận/chờ xuất. Nếu chưa hoàn tất posting differences và đồng bộ hai lớp, số IM và warehouse có thể khác trong thời gian xử lý; đó là trạng thái cần giải trình chứ chưa phải lỗi định giá.

### 6.4. Biểu mẫu đối soát đề xuất

| Trường bắt buộc | Ví dụ minh họa | Tác dụng |
| --- | --- | --- |
| Material / plant / sloc | MAT-A100 / P100 / S001 | Khóa đối tượng ERP |
| Warehouse / storage type / bin | W01 / RACK / R-01 | Xác định vị trí thực |
| Batch / serial / HU / owner | Giá trị thực tế nếu có | Không cộng sai stock của các chủ sở hữu/lô |
| Stock category / UoM | Unrestricted / EA | Chỉ so lượng cùng loại |
| Time/cutoff | Thời điểm chụp hai hệ thống | Phát hiện lệch thời điểm |
| IM quantity / WM-EWM quantity | 160 / 160 | Tính chênh số lượng cùng phạm vi |
| Open task / pending interface | WT hoặc TO; trạng thái và ID | Giải thích nghiệp vụ chưa hoàn tất |
| Counted physical quantity | 159 EA | Phát hiện chênh kiểm kê thực |
| Material/FI document | Số thực tế khi hạch toán | Truy từ điều chỉnh lượng đến giá trị |
| Chủ xử lý / quyết định | Kho, MM, FI, IT integration | Phê duyệt và lưu dấu vết |

Nếu dự án có **nhiều storage location ánh xạ một warehouse**, bản đối soát phải tách đúng stock identifiers để đưa số liệu warehouse về sloc tương ứng. Không đơn giản lấy một tổng warehouse number so với một storage location.

## 7. Điều tra khi IM, WM/EWM và kiểm kê không khớp

Thực hiện theo thứ tự có kiểm soát:

1. **Chốt thời điểm và ngừng thay đổi dữ liệu trong phạm vi kiểm kê nếu cần.** Ghi lại múi giờ, cutoff, số liệu trước/sau hạch toán; hạn chế so báo cáo được chạy ở hai thời điểm không tương thích.
2. **Kiểm tra phạm vi tổ chức**: material, plant, sloc, warehouse, batch, owner, stock category, UoM. Nhiều “chênh lệch” xuất phát từ khác phạm vi báo cáo.
3. **Truy chứng từ IM**: goods movements, GR/GI, posting changes, transfer postings, reversals, returns và kỳ hạch toán; xác định các transaction phát sinh quanh cutoff.
4. **Truy chứng từ warehouse**: bin/quant/HU, transfer order hoặc warehouse task, trạng thái confirm, open putaway/picking, negative/interim bins và chứng từ điều chỉnh.
5. **Kiểm tra tích hợp/queue** đối với EWM hoặc phần mềm kho khác: message chưa xử lý, lỗi mapping, lỗi master data, retry, xử lý trùng và trình tự đồng bộ.
6. **Đối chiếu kiểm kê vật lý** tại vị trí/lô nghi vấn; kiểm tra chứng từ đếm lại, yêu cầu phê duyệt, quét serial/HU và tình huống hàng đang di chuyển.
7. **Khắc phục đúng lớp**: xác nhận tác vụ kho còn mở, sửa dữ liệu chủ/ánh xạ, xử lý message lỗi, hoặc hạch toán chênh tồn đã duyệt. Đọc lại IM, WM/EWM và FI sau khi hoàn tất.

### Ma trận nguyên nhân và hướng xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh | Hướng xử lý hợp lệ |
| --- | --- | --- | --- |
| IM 100, rack 70 | 30 còn ở khu receiving/interim | Tổng quants/stock theo mọi storage type và open putaway | Hoàn tất putaway, không điều chỉnh IM nếu tổng đúng |
| IM đã giảm sau PGI, EWM vẫn báo hàng | Message lỗi, task chưa đóng hoặc báo cáo lệch cutoff | Kiểm tra delivery, GI status, queue và stock status | Sửa lỗi tích hợp và tái đối chiếu, không tự PGI lần hai |
| EWM ghi đúng HU nhưng IM không thấy receipt | GR chưa post, lỗi posting hoặc stock chưa thuộc phạm vi ERP đang xem | Inbound delivery, goods movement, posting status | Hoàn tất GR/integration theo thiết kế |
| IM/WMS lệch đúng một batch | Batch mapping sai, trả hàng/điều chỉnh thiếu | So batch, stock category, chứng từ reversal | Sửa mapping/chứng từ gốc hoặc xử lý difference được duyệt |
| Hai lần giảm cùng lượng | GI hoặc message bị retry/ghi trùng theo luồng tích hợp | So transaction ID, material documents, queue history | Đảo giao dịch trùng theo quyền, khắc phục idempotency |
| Thực đếm thiếu, hệ thống khớp nhau | Thất thoát, nhầm bin, xuất chưa ghi, sai kiểm đếm | Kiểm đếm lại, theo dấu HU/serial, chứng từ nhận/xuất | Phê duyệt và post inventory difference nếu xác nhận thiếu |
| Số lượng khớp, FI chênh | Sai giá, valuation class, thời điểm, movement/account determination | Material/accounting documents, material ledger/valuation | Kiểm tra định giá và điều chỉnh kế toán theo quy trình |
| Stock nằm quality/blocked nhưng bị hứa giao | Scope of check, stock type hoặc mapping availability sai | IM stock, EWM stock type, ATP/checking rule | Sửa cấu hình/điều kiện giải phóng hoặc kế hoạch giao |

**Không trực tiếp chỉnh bút toán FI để che đi số tồn lệch**, không tạo goods receipt giả để “bù” giao dịch chưa đồng bộ và không xóa message lỗi khi chưa xác định tác động. Phải khắc phục nguyên nhân và lưu nguyên chuỗi chứng từ, đặc biệt với nghiệp vụ có serial, batch, hạn sử dụng hoặc stock thuộc sở hữu bên thứ ba.

## 8. Tài liệu xác định phạm vi triển khai và trách nhiệm

### 8.1. Ma trận quyết định cho từng kho

Khi khảo sát dự án SAP, nên lập một ma trận **mỗi plant–storage location một dòng**, đồng thời mô tả nếu nhiều sloc có cùng warehouse number hoặc một plant phục vụ nhiều kho vật lý.

| Thuộc tính cần chốt | Kho nguyên liệu đơn giản | Trung tâm phân phối phức tạp |
| --- | --- | --- |
| Plant/sloc | P100 / RM01 | P100 / DC01 |
| Mục đích | Nhận và cấp vật tư với ít vị trí | Nhập, phân loại, lưu trữ, picking, packing, xuất nhiều chuyến |
| Theo dõi vị trí | Chỉ cần cấp sloc | Bắt buộc bin/HU, trạng thái tác vụ |
| Điều phối | Giấy hoặc xác nhận đơn giản | RF, wave, replenishment, nhiều nhóm nhân viên |
| Giao tiếp bên ngoài | PO, production order | Delivery, TMS/WCS, thiết bị tự động hóa theo nhu cầu |
| Giải pháp đưa vào đánh giá | MM-IM; có thể xem WM nếu cần bin | EWM; đối chiếu phương án embedded/decentralized |
| Chứng từ kiểm soát chính | Goods movement, material document, FI | Chứng từ IM + warehouse request/task/HU + integration status |
| Rủi ro nổi bật | Sai sloc/stock type, chứng từ chưa post | Mismatch cấp bin/HU, task còn mở, queue lỗi, PGI/GR lệch thời điểm |

Đây là **ví dụ lựa chọn sơ bộ**, không phải yêu cầu bắt buộc doanh nghiệp phải dùng EWM ở trung tâm phân phối. Quyết định cuối cùng cần tính tới hệ thống đang chạy, chuyển đổi dữ liệu, năng lực vận hành, tính sẵn có của tính năng và tổng chi phí.

### 8.2. Phân ranh quy trình và người chịu trách nhiệm

| Công việc | Chủ nghiệp vụ thường gặp | Bộ phận liên quan |
| --- | --- | --- |
| Định nghĩa plant/sloc, stock category, movement type và điểm post | MM-IM / nghiệp vụ kho | FI, PP, SD, MM Purchasing |
| Bố trí warehouse number, storage type/bin, chiến lược putaway/pick | Warehouse Operations / WM-EWM Functional | MM-IM, IT, an toàn kho |
| Lập đơn mua, lịch giao, trả hàng cho nhà cung cấp | Purchasing | Kho nhận, kế toán công nợ |
| Tạo outbound delivery và nhu cầu giao | Sales/Logistics | Warehouse, tài chính |
| Điều phối staging và cấp phát sản xuất | Production/PP + Warehouse | MM-IM, CO |
| Đối soát số lượng ERP–warehouse và kiểm kê | Kiểm soát tồn / Warehouse | MM-IM, WM/EWM Functional, Internal Control |
| Đối soát giá trị và hạch toán chênh | FI/CO | MM-IM, kiểm toán nội bộ |
| Sửa interface, queue, đồng bộ master data | IT Integration / Basis theo hệ thống | WM/EWM, MM-IM, chủ dữ liệu |

Ma trận phải nêu rõ **ai đề xuất, ai phê duyệt, ai thực hiện và ai xác nhận kết quả**. Chẳng hạn, nhân viên kho có thể kiểm đếm và tạo đề nghị điều chỉnh, nhưng quyền phê duyệt chênh lệch giá trị lớn có thể thuộc quản lý kho hoặc FI theo hạn mức doanh nghiệp.

### 8.3. Tiêu chí xác nhận thiết kế nghiệp vụ

Một bản thiết kế phạm vi được coi là đủ kiểm chứng khi trả lời được:

1. **Kho nào dùng giải pháp nào?** Có danh sách plant/sloc/warehouse và lý do lựa chọn.
2. **Chứng từ nào là điểm ghi tăng/giảm IM?** Có sơ đồ với mốc GR, GI, posting change, transfer và physical inventory.
3. **Tác vụ vật lý nào phát sinh?** Có nguồn, đích, stock type, HU/serial/batch cần theo dõi và trạng thái xác nhận.
4. **Dữ liệu chủ nào bắt buộc?** Mapping plant/sloc/warehouse, bin, product/warehouse data, UoM và owner.
5. **Giao tiếp với ERP hoặc hệ thống khác như thế nào?** Có quyền xử lý lỗi, cách nhận diện bản tin lặp và phương án khôi phục.
6. **Chốt tồn và chuyển đổi dữ liệu ra sao?** Xác định cutoff, kiểm kê, tồn ban đầu, chứng từ dang dở và giới hạn thay đổi trước/sau cutover.
7. **Đo lường và nghiệm thu bằng gì?** Có các báo cáo IM–WM/EWM–FI, bài test đối soát số lượng, tình huống ngoại lệ và trách nhiệm duyệt.

### 8.4. Rủi ro khi chuyển đổi từ WM sang EWM hoặc mở kho mới

Chuyển đổi giải pháp không chỉ là thay mã giao dịch. Cần thiết kế lại hoặc xác nhận ít nhất:

- Cấu trúc storage types/bins, chiến lược putaway, picking, replenishment, stock removal và kiểm kê.
- Mapping stock category, owner, HU, batch, serial, UoM, warehouse process type và các đối tượng tích hợp EWM.
- Các đơn đặt hàng, delivery, transfer orders/tasks hoặc công việc còn dang dở tại thời điểm cutover.
- Kế hoạch **freeze giao dịch**, kiểm kê chốt tồn, tải tồn và so khớp **ERP–warehouse–kiểm đếm** trước khi mở giao dịch.
- Kịch bản đảo/hủy, kiểm soát trùng dữ liệu, giám sát queue và hỗ trợ sau chuyển đổi.

Không nên đưa đồng thời toàn bộ tồn WM cũ và tồn IM vào một bài toán cộng lượng; phải thiết kế **một nguồn tồn mở đầu được đối chiếu theo cùng đối tượng** rồi phản ánh đúng sang hệ thống đích. Mọi sai lệch trong cutover cần có biên bản và owner, tránh sửa trực tiếp số liệu đã phát hành mà không lưu vết.

## 9. Thực hành phân định phạm vi và tìm nguyên nhân chênh lệch

### 9.1. Đề bài

Một doanh nghiệp có hai khu nghiệp vụ:

- **Khu A – kho phụ tùng:** plant P100/sloc SP01, 800 mã vật tư, mỗi ngày khoảng 20 phiếu nhập/xuất; hiện chỉ cần kiểm soát tổng tồn theo mã và sloc, không cần xác nhận bin hoặc RF.
- **Khu B – trung tâm phân phối:** plant P100/sloc DC01, 12.000 mã vật tư, quản lý hàng theo pallet/HU, nhiều lối picking, nhân viên RF, khu staging và thiết bị vận chuyển; yêu cầu truy vị trí, tác vụ đang mở và xử lý đơn giao nhiều đợt.

Tại khu B, cùng một thời điểm chốt số liệu, một mặt hàng có **MM-IM 240 EA unrestricted**. Báo cáo vị trí đã lọc đúng warehouse/sloc/batch/stock type cho thấy **RACK 150 EA**, **RECEIVING 60 EA**, **STAGING 30 EA**. Trong 60 EA ở RECEIVING có task putaway còn mở. Một outbound delivery đã picking 30 EA nhưng **PGI chưa post**. Ngày hôm sau, kiểm kê được thực hiện trên cùng phạm vi, sau khi kiểm soát mọi movement liên quan: tổng đếm **239 EA**, trong khi sổ ngay trước điều chỉnh vẫn là **240 EA**.

Hãy trả lời:

1. Khu A và B cần đánh giá MM-IM, WM hoặc EWM như thế nào? Điều kiện nào làm quyết định thay đổi?
2. Tại thời điểm đầu, tồn giữa IM và warehouse có chênh lệch không? 60 EA đang nhận và 30 EA staging xử lý thế nào?
3. Khi outbound delivery đã pick 30 EA nhưng chưa PGI, có được tự ghi IM còn 210 EA không?
4. Khi kiểm kê được 239 EA so với sổ 240 EA, cần làm gì và tác động giá trị có thể xuất hiện ở đâu?

### 9.2. Hướng tự đối chiếu

**Câu 1:** Với dữ liệu hiện tại, khu A có thể được quản lý bằng **MM-IM** nếu không có yêu cầu bin/task. Nếu phát sinh yêu cầu vị trí và putaway/picking cơ bản, đánh giá thêm WM/Stock Room Management theo hệ thống hiện hành. Khu B cần đánh giá **EWM** vì có HU, RF, staging, nhiều luồng thực hiện; chốt lựa chọn sau khi xem phiên bản, tính năng, tích hợp, chi phí và khối lượng.

**Câu 2:** 150 + 60 + 30 = **240 EA**. Với giả định cùng stock category và cutoff, **IM–warehouse = 0 EA**. 60 EA còn ở khu nhận và 30 EA ở staging nằm trong tổng tồn; cần theo dõi công việc kho còn mở, không xóa stock.

**Câu 3:** **Không.** Picking 30 EA không tự là PGI. Chỉ khi goods issue được post hợp lệ, MM-IM mới giảm tồn theo quy trình. Cần kiểm tra yêu cầu giao, trạng thái GI và chứng từ phát sinh trước khi tính lại tồn.

**Câu 4:** Chênh đếm là **−1 EA**. Phải kiểm tra di chuyển, chứng từ pending, bin/batch/HU, kiểm đếm lại nếu cần và quy trình phê duyệt. Sau khi chấp thuận, hạch toán điều chỉnh theo quy trình Inventory Management/EWM và đối chiếu lại stock ở hai lớp cùng chứng từ FI nếu nghiệp vụ có ảnh hưởng giá trị. Không thể suy ra số tiền khi chưa biết valuation data và loại stock.

## 10. Bộ ca kiểm thử nghiệp vụ/UAT

Chuẩn bị dữ liệu kiểm thử có chủ đích, ghi lại mã chứng từ và các số lượng theo đúng thời điểm. Tên ứng dụng và loại chứng từ áp dụng theo giải pháp **MM-IM, WM hoặc EWM thực tế**. Với kho chỉ dùng IM, bỏ qua thao tác bin/task nhưng giữ các kiểm soát số lượng và kế toán.

| Mã ca | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| INV-01 | Nhập PO 100 EA vào sloc không quản lý bin | IM tăng đúng 100 EA khi GR; có material document và FI theo cấu hình |
| INV-02 | Nhập 100 EA vào kho quản lý bin, 70 putaway, 30 ở receiving | Tổng kho đối soát đúng 100 EA; task 30 EA còn mở, không báo thiếu giả |
| INV-03 | Xác nhận putaway 30 EA còn mở | Vị trí thay đổi, tổng IM không bị tăng thêm 30 EA |
| INV-04 | Chuyển 20 EA từ bin A sang bin B cùng sloc/stock type | Stock bin thay đổi, tổng IM giữ nguyên; có dấu vết tác vụ |
| INV-05 | Chuyển 50 EA giữa hai sloc hoặc stock category | Material/warehouse documents và tổng từng bucket cập nhật đúng theo thiết kế |
| INV-06 | Picking outbound delivery, chưa PGI | Hàng thay vị trí/trạng thái kho; IM chưa bị giảm do PGI nếu quy trình yêu cầu bước này |
| INV-07 | PGI hợp lệ sau picking | IM giảm đúng, chứng từ FI/CO liên quan được ghi theo loại hàng và cấu hình |
| INV-08 | Staging nguyên liệu sản xuất, chưa goods issue | Kho ghi nhận vị trí, tồn IM không giảm chỉ vì staging nội bộ |
| INV-09 | Goods issue 261 hợp lệ cho production order theo thiết kế | IM giảm, chi phí lệnh/bút toán liên quan cập nhật và truy vết được |
| INV-10 | Quản lý batch/serial/HU: chuyển đúng số lượng nhưng sai lô/serial | Kiểm tra phát hiện sai đối tượng, không chấp nhận chỉ vì tổng EA bằng nhau |
| INV-11 | Chứng từ giữa EWM và ERP gặp lỗi tích hợp/queue | Có khả năng nhận biết, xử lý có kiểm soát; không tạo GR/GI trùng khi retry |
| INV-12 | PO GR bị đảo/hủy sau khi đã putaway một phần | Dòng liên quan được xử lý theo quy trình reversal; không tự xóa stock hoặc task thiếu tham chiếu |
| INV-13 | Kiểm kê thực tế 99 EA, sổ 100 EA | Có kiểm tra/duyệt chênh −1 EA; stock và FI được đối soát sau điều chỉnh |
| INV-14 | Stock quality/blocked hoặc thuộc owner khác | Báo cáo lọc đúng phạm vi; không hứa giao hoặc cộng stock không được phép |
| INV-15 | Cutover kho mới: tồn ban đầu và các task mở | ERP–warehouse–physical count cân bằng; các giao dịch treo có hướng xử lý và truy vết |

**Tiêu chí nghiệm thu:** Nghiệp vụ đúng nguồn, đúng đích, đúng loại tồn; mọi chuyển động số lượng hoặc giá trị có chứng từ phù hợp; tồn IM và tồn warehouse được so ở **cùng phạm vi, cùng cutoff**; open tasks/queue có giải trình; phân quyền điều chỉnh có kiểm soát; sai lệch kiểm kê và kế toán được kết thúc bằng chứng từ truy vết được.

## 11. Danh sách kiểm tra khi chốt phạm vi dự án

- [ ] Danh mục plant, storage location, warehouse number và mapping đã được xác nhận.
- [ ] Ghi rõ mỗi kho dùng IM-only, WM/Stock Room Management hay EWM; kiểm chứng release, tính năng và giấy phép.
- [ ] Xác định từng luồng nhập mua, cấp sản xuất, xuất bán, chuyển stock, kiểm kê và xử lý trả/hủy.
- [ ] Thống nhất mốc goods movement nào làm thay tồn IM/FI và tác vụ kho nào chỉ di chuyển vị trí.
- [ ] Chốt mức chi tiết bin, HU, batch, serial, stock type, owner và đơn vị tính.
- [ ] Kiểm tra dữ liệu chủ và mapping ERP–warehouse; xác định người sở hữu dữ liệu.
- [ ] Thiết kế báo cáo đối soát IM–WM/EWM–physical count–FI cùng cutoff và stock scope.
- [ ] Mô tả cơ chế giám sát task chưa hoàn tất, lỗi queue, posting lỗi, retry và reversal.
- [ ] Xác định vai trò kiểm đếm, duyệt chênh, post điều chỉnh và kiểm toán.
- [ ] Có kịch bản UAT, dữ liệu mở đầu, kỳ kế toán, quy trình cutover và biện pháp xử lý chênh lệch.

**Nguyên tắc tổng kết:** **MM-IM** là lớp quản lý số lượng/luồng tồn và liên kết kế toán ở ERP; **WM/EWM** quản lý chi tiết **vị trí và công việc kho** theo mô hình được triển khai. Một lượng hàng có thể cùng xuất hiện ở IM và warehouse như **hai cách nhìn của cùng stock**. Chỉ khi chốt đúng ranh giới tổ chức, trạng thái chứng từ, loại tồn và thời điểm, việc đối chiếu mới phân biệt được **giao dịch đang thực hiện, lỗi tích hợp và chênh lệch kiểm kê thật**.
