# Usage decision và tác động đến stock type hoặc nghiệp vụ tiếp theo trong SAP QM

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong nhà máy, việc **đã kiểm tra chất lượng** không có nghĩa là hàng hóa đã **được phép xuất sử dụng hoặc giao bán**. Khi một lô hàng có inspection lot trong **SAP QM (Quality Management)**, người có thẩm quyền cần đánh giá kết quả kiểm định, đưa ra **usage decision (UD – quyết định sử dụng)**, đồng thời xử lý số lượng hàng đang nằm ở loại tồn phù hợp hoặc kích hoạt nghiệp vụ tiếp theo như trả nhà cung cấp, sửa chữa, loại bỏ hay ghi nhận vấn đề chất lượng.

Đây là một phần của phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về mua hàng, sản xuất, logistics, kiểm soát chi phí và tài chính; truy vết dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Bài học thuộc chương **Quản lý chất lượng SAP QM**, tập trung vào mối liên hệ giữa **inspection lot → kết quả kiểm định → UD → stock posting / follow-up action** và tác động đối với **MM, PP, SD, FI/CO**.

Sau bài học, người học có thể:

1. Phân biệt **kết quả kiểm định**, **usage decision**, **stock posting**, **stock type** và **follow-up action**.
2. Giải thích vì sao một lô đã có UD vẫn có thể còn số lượng ở **quality inspection stock**.
3. Phân tích các phương án đưa hàng sang **unrestricted-use**, **blocked stock**, **scrap** hoặc xử lý tiếp theo; đọc các chứng từ vật tư và kế toán tương ứng.
4. Đối chiếu inspection lot với chứng từ nhập kho, lượng tồn thực tế, batch và giao dịch FI/CO để chẩn đoán sai lệch.
5. Thực hành phân bổ số lượng lô kiểm định, tính ảnh hưởng số lượng/giá trị tồn và xác minh kết quả trên SAP.

**Phạm vi kỹ thuật:** Các giao dịch như **QA11, QA12, QA13, QA32, QE51N, MMBE, MB51** là ví dụ quen thuộc trong hệ thống SAP ERP hoặc SAP S/4HANA có giao diện SAP GUI. Hệ thống có thể dùng ứng dụng Fiori tương đương; màn hình, movement type và kết quả tự động phụ thuộc phiên bản, inspection type, nghiệp vụ nguồn, cấu hình QM–MM và phân quyền.

## 2. Hiểu đúng năm đối tượng trong quy trình QM

| Đối tượng | Câu hỏi nó trả lời | Dấu vết dữ liệu |
|---|---|---|
| **Inspection lot (lô kiểm định)** | Hàng gì cần kiểm, từ nguồn nào, bao nhiêu và theo quy tắc nào? | Inspection lot number, material, plant, inspection type, origin, reference material document/order, lot quantity |
| **Inspection results (kết quả kiểm định)** | Các đặc tính được đo/quan sát có đạt tiêu chí? | Inspection characteristics, sample, measured values, valuation, defect records |
| **Usage decision (UD)** | Tổ chức quyết định chấp nhận, từ chối hoặc xử lý lô theo mã quyết định nào? | UD code, selected set/catalog, người và thời điểm quyết định, ghi chú, trạng thái lot |
| **Stock posting / stock disposition** | Bao nhiêu hàng được chuyển sang loại tồn nào hoặc bị loại khỏi tồn? | Posting quantities, movement type, material document, stock balances |
| **Follow-up action** | Sau quyết định, có phải thực hiện nghiệp vụ bổ sung nào? | Hành động theo cấu hình và chứng từ liên kết: notification, trả hàng, rework, thông báo/báo cáo hoặc tác vụ khác |

Hai kết luận phải luôn tách biệt:

> **UD là quyết định nghiệp vụ về chất lượng. Stock posting là nghiệp vụ thay đổi vị trí/trạng thái hoặc số lượng tồn.** Chúng có thể được xử lý cùng phiên thao tác nhưng có đối tượng dữ liệu, điều kiện và tác động khác nhau.

> **Mã UD “accepted” không bảo đảm toàn bộ hàng đã ở unrestricted-use stock.** Một phần có thể vẫn nằm trong quality inspection stock, được chuyển sang blocked stock hoặc loại bỏ theo số lượng được quyết định và hạch toán.

Ví dụ: một inspection lot có **100 chiếc**; kết quả kiểm định dẫn đến quyết định **chấp nhận có điều kiện** theo mã do doanh nghiệp định nghĩa, nhưng phân bổ thực tế là 85 chiếc dùng được, 10 chiếc phải giữ lại và 5 chiếc phải loại bỏ. Mã UD mô tả quyết định ở **cấp lô**; các số 85/10/5 mô tả **cách xử lý số lượng**. Không được thay 100 chiếc bằng một nhãn “Pass” rồi cho rằng tồn kho khả dụng tăng 100.

## 3. Inspection lot được tạo từ đâu?

Inspection lot có thể sinh từ những nghiệp vụ khác nhau; nguồn gốc quyết định cách xử lý hàng và các chứng từ tiếp theo:

| Nguồn lô | Ví dụ inspection type thường gặp | Liên kết nghiệp vụ | Điều cần kiểm tra |
|---|---|---|---|
| **Goods receipt từ purchase order** | **01** – kiểm định hàng mua, khi cấu hình phù hợp | PO/MM, goods receipt, supplier | PO item, material document, quantity, supplier, batch và quyền trả hàng |
| **Goods receipt từ production order** | **04** – kiểm định thành phẩm sau sản xuất, khi cấu hình phù hợp | Production order/PP, goods receipt/MM | Order, production quantity, batch, chi phí lệnh và khả năng xuất thành phẩm |
| **Các quá trình khác** | Theo inspection type/origin được doanh nghiệp kích hoạt | Chuyển kho, kiểm định định kỳ, giao hàng hoặc kiểm định thủ công tùy kịch bản | Lot có stock relevance hay chỉ ghi nhận kết quả chất lượng? Nghiệp vụ nguồn có thật sự làm thay đổi tồn kho? |

Không phải mọi material có QM active đều luôn tạo inspection lot. Phải xét **QM view của material master tại plant**, inspection type đang active, quy tắc lựa chọn, thiết lập inspection lot và đặc điểm giao dịch.

### 3.1. Stock-relevant inspection và non-stock-relevant inspection

Trong các quy trình nhận hàng phổ biến, inspection type có thể được thiết lập **post to inspection stock**. Khi đó goods receipt có thể đưa hàng vào **quality inspection stock** và tạo inspection lot có chức năng xử lý lượng tồn. Tuy nhiên, cũng có những inspection lot **không có stock liên quan** hoặc không quản lý chuyển lượng tồn qua lot. Với các trường hợp đó, UD vẫn có giá trị đánh giá chất lượng nhưng **không có chuyện chuyển 100% lượng lô từ quality stock sang unrestricted stock bằng QA11**.

Vì vậy, trước khi yêu cầu người dùng “release stock”, cần xem lot có chức năng stock posting không và kiểm tra loại tồn thực tế ngay sau nghiệp vụ nguồn.

### 3.2. Luồng tiêu biểu từ receipt đến UD

~~~mermaid
flowchart TD
    A["Goods receipt từ PO hoặc production order"] --> B{"QM inspection active và điều kiện tạo lot phù hợp?"}
    B -->|Có| C["Inspection lot được tạo"]
    B -->|Không| Z["Xử lý tồn theo quy trình receipt thông thường"]
    C --> D{"Có stock liên quan inspection lot?"}
    D -->|Có| E["Theo dõi stock to be posted / QI stock"]
    D -->|Không| F["Kiểm định và UD không gắn stock posting của lot"]
    E --> G["Lập mẫu / ghi kết quả / đánh giá đặc tính"]
    F --> G
    G --> H["Usage decision theo mã đã cấu hình"]
    H --> I{"Cần stock posting từ lot?"}
    I -->|Có| J["Phân bổ số lượng: unrestricted / blocked / scrap / phương án khác"]
    I -->|Không| K["Đóng quyết định và theo dõi hành động tiếp theo"]
    J --> L["Material document, stock type mới, FI nếu có tác động giá trị"]
    H --> M["Follow-up actions theo mã UD và cấu hình"]
    L --> N["Kiểm tra khả dụng cho PP / SD / MM"]
    M --> N
~~~

Sơ đồ mô tả các khả năng có thể xảy ra; việc stock posting và follow-up action có thể được người dùng thực hiện trong một thao tác, ngay sau UD, hoặc ở bước riêng theo thiết lập. Không mặc định mọi UD sinh đủ các nhánh.

## 4. Các stock type và ý nghĩa sau khi ra quyết định

| Trạng thái / nghiệp vụ | Ý nghĩa thực tế | Ảnh hưởng đến sử dụng hàng và định giá |
|---|---|---|
| **Quality inspection stock** | Hàng được giữ trong tồn kiểm định theo nghiệp vụ MM/QM | Thường chưa tự do cấp phát/giao hàng theo quy tắc tồn thông thường; hàng thuộc sở hữu và được định giá khi loại tồn/nguồn hàng được định giá |
| **Unrestricted-use stock** | Hàng đã được phép sử dụng trong quy trình tồn kho thông thường | Có thể tham gia cấp phát/kiểm tra khả dụng theo các điều kiện khác; không bảo đảm luôn được ATP xác nhận nếu có reservations, batch restrictions hoặc quy tắc khác |
| **Blocked stock** | Hàng đang bị giữ, chưa được phép sử dụng thông thường | Phải chờ phê duyệt/xử lý phù hợp; loại tồn blocked **có thể vẫn được định giá** khi là blocked stock thông thường của doanh nghiệp |
| **Scrap / loại bỏ** | Hàng bị ghi giảm khỏi tồn kho do không còn được giữ làm tài sản tồn kho | Thường tạo biến động giảm quantity và value, ghi nhận chi phí/lỗ liên quan khi stock được định giá |
| **Return to vendor** | Hàng được trả lại nhà cung cấp theo quy trình mua hàng | Liên quan chứng từ trả hàng, PO/GR, quyền sở hữu và đối soát nhà cung cấp; có thể kéo theo điều chỉnh FI và chứng từ tín dụng |
| **Rework / sửa chữa** | Hàng được đưa vào quy trình khắc phục rồi đánh giá lại | Cần quy trình sản xuất/chất lượng riêng để truy vết lượng, chi phí và kết quả kiểm định lại; **UD không tự tạo rework order** nếu chưa có cấu hình hay thao tác phù hợp |

**Phân biệt stock type với trạng thái batch:** Material có **batch management** có thể có thêm trạng thái batch như *restricted/unrestricted* theo batch status management. Dù 85 chiếc đã vào unrestricted-use stock, batch còn restricted vẫn có thể không sử dụng được theo quy tắc liên quan. Một **quality notification** đang mở cũng không tự chứng minh stock type là blocked. Phải xem từng cơ chế thực tế.

## 5. Movement type khi phân bổ stock từ inspection lot

Trong kịch bản quản lý tồn chất lượng tiêu chuẩn, các movement type sau thường xuất hiện khi stock posting từ inspection lot:

| Kết quả phân bổ | Movement type điển hình | Thay đổi lượng tồn | Tác động giá trị thường gặp |
|---|---|---|---|
| Chuyển từ **quality inspection** sang **unrestricted-use** | **321** | QI giảm, unrestricted tăng cùng số lượng | Nếu cùng valuation area/đối tượng định giá và stock đều được định giá, tổng giá trị tồn thường không đổi |
| Chuyển từ **quality inspection** sang **blocked** | **350** | QI giảm, blocked tăng | Thường không đổi tổng giá trị khi cả hai loại tồn vẫn được định giá tương tự |
| Loại bỏ hàng từ **quality inspection stock** | **553** | QI giảm, tổng lượng tồn giảm | Hàng có định giá thường ghi giảm giá trị tồn và có đối ứng vào tài khoản chi phí/đối tượng liên quan |
| Trả lại hàng cho supplier | Thường có nghiệp vụ return delivery, ví dụ **122** khi phù hợp | Giảm lượng tồn theo loại tồn và chứng từ nguồn | Phụ thuộc PO, loại chứng từ, valuation và quy trình MM/FI; cần đối chiếu material và accounting documents |
| Chuyển lại sang stock để kiểm định hoặc xử lý tiếp | Theo nghiệp vụ cụ thể | Lượng được điều chuyển có thể tiếp tục bị giới hạn sử dụng | Không có một movement type chung áp dụng cho mọi trường hợp tái kiểm định |

Các mã trên là **ví dụ tham chiếu**. Với split valuation, special stock, EWM, returns hay cấu hình mở rộng, đường đi chứng từ và movement type có thể khác. Khi stock được quản lý trong **SAP EWM**, cần đối chiếu tình trạng đồng bộ QM–EWM và warehouse tasks; một UD ở QM không có nghĩa mọi warehouse task liên quan đã hoàn tất.

### 5.1. Tại sao 321 và 350 thường không làm đổi tổng giá trị tồn?

Ví dụ nguyên vật liệu có định giá với **100 chiếc QI**, giá trị tổng **40.000.000 VND**, chuyển **85 chiếc** sang unrestricted và **10 chiếc** sang blocked. Nếu các stock type thuộc cùng phạm vi định giá và không có hoạt động revaluation:

~~~text
QI stock giảm        = 85 + 10 = 95 chiếc
Unrestricted tăng    = 85 chiếc
Blocked tăng         = 10 chiếc
Tổng lượng tồn       = 100 chiếc trước và sau hai bước
Tổng giá trị tồn     = 40.000.000 VND trước và sau hai bước
~~~

Tài khoản FI **không nhất thiết** phát sinh bút toán giá trị mới chỉ vì chuyển giữa các loại tồn được định giá như nhau. Trái lại, scrap 5 chiếc ở cùng đơn giá **400.000 VND/chiếc** làm giảm hàng tồn trị giá **2.000.000 VND**, nếu không có yếu tố giá hoặc cấu hình đặc biệt. Bút toán ví dụ:

| Tài khoản minh họa khi scrap 5 chiếc | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí tổn thất/hủy hàng theo tài khoản hệ thống xác định | 2.000.000 | — |
| Tài khoản tồn kho được định giá | — | 2.000.000 |
| **Tổng** | **2.000.000** | **2.000.000** |

Tên tài khoản cụ thể, account assignment và đối tượng CO cần được kiểm tra trên chứng từ FI thật và thiết lập automatic account determination. Không tự khẳng định mọi posting 553 đều vào cùng một GL hoặc cùng một cost center.

## 6. Ví dụ xuyên suốt: UD cho thành phẩm sau sản xuất

Giả sử doanh nghiệp sản xuất **FG-Q100** ở **plant 1000**, một lô thành phẩm 100 chiếc được nhận từ **production order** bằng goods receipt **101** và đưa vào **quality inspection stock** vì inspection type **04** được cấu hình phù hợp.

Các giả định cụ thể:

- Inspection lot **LQ-1001** liên kết với GR này và **toàn bộ 100 chiếc** thuộc lượng cần phân bổ trong inspection lot; chưa có stock posting trước đó.
- FG-Q100 được định giá theo **standard price 400.000 VND/chiếc** ở plant 1000, cùng valuation area và valuation class; không có đổi giá, xuất kho, chuyển plant, tồn khác hay nghiệp vụ chênh giá trong khoảng ví dụ.
- Lô đã được kiểm định theo inspection plan hợp lệ. Người có thẩm quyền đưa ra mã UD **chấp nhận có phân loại** được định nghĩa trong selected set của doanh nghiệp.
- Căn cứ kết quả kiểm định: **85 chiếc đạt**, **10 chiếc tạm giữ để đánh giá lại**, **5 chiếc loại bỏ**. Doanh nghiệp cho phép phân bổ cả ba loại tại bước xử lý stock của lô.

### 6.1. Phân bổ số lượng

| Diễn biến | QI (chiếc) | Unrestricted (chiếc) | Blocked (chiếc) | Scrap lũy kế (chiếc) |
|---|---:|---:|---:|---:|
| Sau GR 101 vào QI, trước xử lý UD | 100 | 0 | 0 | 0 |
| Chuyển 85 chiếc sang unrestricted, ví dụ 321 | 15 | 85 | 0 | 0 |
| Chuyển 10 chiếc sang blocked, ví dụ 350 | 5 | 85 | 10 | 0 |
| Loại bỏ 5 chiếc từ QI, ví dụ 553 | **0** | **85** | **10** | **5** |

Kiểm tra cân đối:

~~~text
Lượng đầu lô                          = 100 chiếc
Lượng phân bổ                          = 85 + 10 + 5 = 100 chiếc
Tồn kho còn lại của lô sau stock posting = 0 QI + 85 unrestricted + 10 blocked
                                     = 95 chiếc
Lượng ra khỏi tồn kho vì scrap          = 5 chiếc
95 + 5                                = 100 chiếc
~~~

**Điểm dễ sai:** số lượng **85 chiếc unrestricted** không phải lượng “đã nhận thêm lần hai”. GR 101 đã ghi nhận 100 chiếc trước đó; 321 và 350 là thay đổi phân loại tồn trong ví dụ. Ghi thêm một GR 101 để “giải phóng” 85 chiếc sẽ tạo tăng tồn sai.

### 6.2. Diễn giải giá trị hàng tồn kho

Ngay sau **GR 101**, với các giả định trên, lượng hàng mới tăng vào tồn kho là 100 chiếc, giá trị **40.000.000 VND**. Đây là mốc định giá của ví dụ; GR và posting vào QI không tạo ra “hàng miễn phí” chỉ vì đang bị kiểm định.

| Bước | Tổng tồn của lô (chiếc) | Giá trị tồn của lô (VND) | Diễn giải |
|---|---:|---:|---|
| Sau GR 101 | 100 | 40.000.000 | Đã ghi nhận tồn kho thành phẩm vào QI |
| Sau 321 (85 chiếc) | 100 | 40.000.000 | Chuyển QI → unrestricted; tổng giá trị không đổi |
| Sau 350 (10 chiếc) | 100 | 40.000.000 | Chuyển QI → blocked; tổng giá trị không đổi |
| Sau 553 (5 chiếc) | **95** | **38.000.000** | Scrap giảm tồn **2.000.000 VND** |

Sau xử lý, trong điều kiện được định giá như nhau: unrestricted còn **85 × 400.000 = 34.000.000 VND**; blocked còn **10 × 400.000 = 4.000.000 VND**. Tổng **38.000.000 VND** khớp giá trị tồn của lô sau loại bỏ.

Số **2.000.000 VND** là giá trị giảm tồn do scrap, **không mặc nhiên** là production variance trên production order. Nếu doanh nghiệp muốn quy trách nhiệm chất lượng hoặc tập hợp chi phí phế phẩm lên đối tượng CO cụ thể, cần xem nghiệp vụ và account assignment tương ứng. Chi phí sản xuất đã có trước thời điểm UD vẫn phải được đối chiếu theo quy trình PP/CO riêng.

### 6.3. Trường hợp đã có UD nhưng còn QI stock

Giả sử người kiểm định lưu UD cho **LQ-1001**, nhưng trong lúc xử lý chỉ post 85 chiếc sang unrestricted và chưa xử lý 15 chiếc còn lại:

~~~text
Sau khi post 85 chiếc:
QI stock còn phải xử lý = 100 - 85 = 15 chiếc
Unrestricted            = 85 chiếc
Blocked                 = 0 chiếc
Scrap                   = 0 chiếc
~~~

Tùy thiết lập và trạng thái lot, hệ thống có thể còn thể hiện **stock to be posted** hoặc chứng từ chưa hoàn tất. Người dùng phải kiểm tra lot status, lượng chưa phân bổ và hướng xử lý tiếp theo; **không tạo thêm inspection lot hoặc đảo GR 101 chỉ vì thấy vẫn có QI stock**. Việc bổ sung stock posting sau UD phải tuân thủ chức năng QA12/luồng nghiệp vụ được hệ thống cho phép và thẩm quyền.

## 7. Thực hiện và kiểm chứng UD trên SAP

### Bước 1. Xác định inspection lot và nguồn tạo

Tìm lô qua **QA32** hoặc ứng dụng danh sách inspection lots. Mở chi tiết lô để ghi nhận:

- Inspection lot number; material; plant; inspection type/origin; batch hoặc serial number nếu có.
- Material document/PO item hoặc production order liên quan; số lượng nguồn và số lượng inspection lot.
- Chỉ báo lot có **stock-relevant inspection** hay không, số lượng **stock to be posted** và trạng thái hiện tại.
- Số lượng đã có các movement phát sinh sau receipt, nếu có.

Không gộp nhầm nhiều inspection lots của cùng vật tư trong cùng plant. Lô có thể tách do batch, nghiệp vụ receipt, điều kiện tạo lot hay nguồn chứng từ khác.

### Bước 2. Kiểm tra dữ liệu kiểm định trước khi quyết định

Xem inspection plan, inspection characteristics, sampling procedure và kết quả trong chức năng recording như **QE51N** hoặc giao dịch phù hợp. Kiểm tra các đặc tính bắt buộc đã được đánh giá, số lượng mẫu, defects và kết quả ngoài giới hạn; nếu có quy trình **quality notification**, liên kết notification được lưu để xử lý nguyên nhân và hành động khắc phục.

Một số hệ thống cho phép tự động đề xuất UD khi đáp ứng điều kiện (ví dụ automatic UD); một số buộc phê duyệt thủ công. Không nên nhấn “accepted” chỉ vì không có dòng lỗi hiển thị: số liệu chưa nhập hoặc các đặc tính bắt buộc chưa đánh giá cũng có thể là vấn đề.

### Bước 3. Thực hiện UD

Với SAP GUI truyền thống:

- **QA11**: ghi usage decision cho inspection lot.
- **QA12**: thay đổi/bổ sung thao tác được hệ thống cho phép trên usage decision hoặc xử lý stock posting còn lại; quyền thay đổi UD đã lưu có thể bị hạn chế.
- **QA13**: hiển thị usage decision.

Người quyết định chọn **UD code** từ **selected set** tương ứng; selected set và code group/plant phải đúng với quy trình. Kiểm tra **valuation** của UD code (chấp nhận/từ chối theo cách doanh nghiệp định nghĩa), ngày và người ra quyết định. Ghi lý do rõ ràng nếu có ngoại lệ, đặc biệt khi kết quả kiểm định không đạt nhưng một phần hàng được phép sử dụng có điều kiện.

**UD code là master/customizing cho quyết định chất lượng, không phải movement type.** Một mã “A” hoặc tên “Accepted” có thể dẫn tới hành động tiếp theo khác nhau giữa các plant; không suy đoán ý nghĩa chỉ từ ký tự mã.

### Bước 4. Phân bổ stock nếu lot có liên quan tồn

Trên màn hình stock posting của inspection lot hoặc chức năng tương đương, kiểm tra:

1. **Số lượng khả dụng để phân bổ** trong lot tại thời điểm post.
2. **Đơn vị tính**, batch, plant/storage location, special stock hoặc valuation type.
3. **Số lượng từng kết quả phân bổ**: unrestricted, blocked, scrap và các phương án khác thực tế được cấu hình.
4. **Tổng lượng phân bổ** không vượt stock to be posted và không hạch toán trùng với material documents đã tồn tại.
5. **Ngày hạch toán** và kỳ MM/FI; kiểm tra thông báo lỗi và chứng từ được sinh sau thao tác.

Một lô có thể có **UD đã lưu** nhưng **stock posting chưa hoàn tất**. Tùy quy trình, thao tác stock posting có thể được tự động hóa theo follow-up action hoặc thực hiện thủ công. Phải đọc chứng từ phát sinh để biết kết quả thực sự.

### Bước 5. Đọc chứng từ vật tư và số lượng tồn

Dùng **MB51** hoặc báo cáo/material document list phù hợp để xem các movement liên quan, chẳng hạn **101**, **321**, **350**, **553** trong ví dụ. Mở từng material document để đối chiếu movement type, quantity, UoM, posting date, material, plant, storage location, batch và reference.

Xem **MMBE** hoặc ứng dụng Stock Overview để đối chiếu stock type sau post. Nếu dùng báo cáo tại thời điểm khác, xác định mốc ngày vì tồn có thể đã biến động bởi xuất sử dụng, chuyển kho hoặc nghiệp vụ khác.

Trong SAP S/4HANA, chứng từ vật tư có thể được truy vết qua ứng dụng Material Documents hoặc các màn hình tương đương; đừng dựa duy nhất vào tên bảng dữ liệu của ERP cũ.

### Bước 6. Kiểm tra tác động FI/CO khi có biến động giá trị

Đối với stock được định giá, đối chiếu accounting document liên kết với material document có tác động giá trị. Ví dụ, **553 scrap** có thể ghi giảm tồn và ghi chi phí theo account determination; **321/350** trong cùng valuation area và không đổi giá trị thường không phát sinh bút toán làm thay đổi tổng tồn kho. Xác minh material master (price control, valuation class), valuation area, GL thực tế, account assignment và posting period trước khi kết luận.

Nếu lô đến từ production order, tiếp tục xác minh chi phí vật tư/scrap nếu nghiệp vụ liên quan CO; nếu đến từ PO, đối chiếu GR/IR, supplier return, invoice hoặc credit memo **khi thực sự phát sinh**. UD tự nó không đồng nghĩa đã ghi sổ tiền phải thu hoặc phải trả.

### Bước 7. Kiểm tra follow-up action

Mã UD/selected set có thể được gắn với **follow-up action** theo cấu hình, hoặc quy trình yêu cầu người dùng tạo nghiệp vụ tiếp theo:

| Quyết định chất lượng | Ví dụ công việc tiếp theo | Điểm kiểm tra |
|---|---|---|
| Chấp nhận hàng | Giải phóng stock, cho phép cấp phát cho sản xuất hoặc giao bán | Unrestricted stock thực sự tăng, batch không bị restricted, điều kiện ATP/phân bổ hàng đáp ứng |
| Từ chối hàng mua | Giữ blocked, return to vendor, yêu cầu supplier trả lời hoặc đổi hàng | Chứng từ return delivery, PO và accounting/credit memo liên quan nếu có |
| Hàng có thể sửa chữa | Quality notification, rework order hoặc quy trình khắc phục | Chủ sở hữu xử lý, trạng thái lô/đơn, chi phí rework và điều kiện kiểm định lại |
| Hàng loại bỏ | Scrap và điều tra nguyên nhân | Material document ghi giảm tồn, chi phí/lỗ, disposition được phê duyệt |
| Cần phân tích thêm | Giữ stock và mở vấn đề chất lượng | Ai chịu trách nhiệm, thời hạn xử lý, stock bị giữ và quy trình ra quyết định lại |

**Lưu ý:** Đặt tên một follow-up action trong cấu hình chưa chứng minh chứng từ downstream đã tạo thành công. Người làm SAP Functional phải kiểm tra log, số chứng từ và trạng thái đối tượng đích.

## 8. Phân biệt các điểm kiểm soát liên phân hệ

| Phân hệ | Trước hoặc trong UD | Sau stock posting / follow-up action | Kiểm tra điển hình |
|---|---|---|---|
| **QM** | Inspection lot, characteristics, kết quả, defects, UD code | Lot status, lượng đã phân bổ/chưa phân bổ, notification/action | QA32, QA11/QA12/QA13, kết quả QE51N |
| **MM – inventory** | GR 101, stock type, plant/storage location, batch | Chuyển loại tồn, scrap, return delivery; tồn còn lại | Material documents và MMBE/MB51 |
| **PP** | Production order và GR thành phẩm vào inspection stock | Thành phẩm khả dụng cho công đoạn tiếp theo; rework/scrap tùy quy trình | Production order, movement history, xác nhận, kho sử dụng |
| **SD** | Nhu cầu giao bán và điều kiện khả dụng | Có thể cấp hàng từ unrestricted stock phù hợp khi các điều kiện khác thỏa | Schedule lines, ATP, batch availability, delivery status |
| **FI/CO** | Giá trị tồn và hạch toán GR của nguồn hàng | Hạch toán scrap/return nếu có, chi phí rework, account assignment, giá vốn khi phát sinh nghiệp vụ bán hàng | Accounting document liên kết, GL/CO line items, kỳ hạch toán |

### 8.1. Khi hàng ở QI nhưng đội kinh doanh cần giao gấp

Không nên “giải phóng bằng một phiếu 321 tự tạo” mà bỏ qua inspection lot nếu quy trình đã yêu cầu quản lý stock qua QM. Cần kiểm tra: kết quả kiểm định đủ chưa, ai có thẩm quyền UD, số lượng nào được chấp nhận, stock posting có chức năng QM quản lý, batch/serial có còn hạn chế và SD đã tính lại khả dụng chưa. Một chuyển kho ngoài quy trình có thể làm lệch stock to be posted và lịch sử truy vết của lô.

### 8.2. Khi PP cần cấp một linh kiện đang trong kiểm định

Nguyên vật liệu ở quality inspection stock thường không được coi như unrestricted stock để cấp phát thông thường. Người lập kế hoạch có thể thấy đủ tổng tồn nhưng production order vẫn thiếu stock có thể dùng. Truy QM lot, thời điểm UD, movement chuyển stock và quy tắc cấp phát hiện hành; không sửa BOM hoặc tăng tồn ảo để khắc phục tình huống thiếu vật tư.

### 8.3. Khi hàng bị scrap nhưng có người quy trách nhiệm sai cho PP

Chi phí giảm tồn do scrap sau UD là một diễn biến kho/kế toán tại thời điểm loại bỏ. Production order có thể đã ghi nhận giá trị nhập thành phẩm trước đó. Cần phân biệt **giá trị GR**, **chi phí sản xuất trên order**, **scrap posting** và **variance/settlement** theo kỳ. Chỉ khi phân tích đủ chứng từ nguồn, người phụ trách mới xác định được chi phí nào đang nằm ở tài khoản/đối tượng nào và có cần chuyển trách nhiệm theo quy trình hay không.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân cần xác minh | Cách xử lý có kiểm soát |
|---|---|---|
| UD đã lưu nhưng hàng vẫn ở quality inspection stock | Chưa stock posting; lot không stock-relevant; chỉ post một phần; lỗi posting | Xem lot status, stock to be posted, material documents và loại tồn; xử lý đúng chức năng QM còn được phép |
| UD “accepted” nhưng hàng không thể giao | Batch restricted, QI/blocked còn hàng, ATP/reservation hoặc quy trình kiểm soát khác | Đối chiếu unrestricted stock thực tế, batch status và điều kiện giao từ SD |
| Không thể nhập số lượng stock posting | Đã post hết, số lượng vượt còn lại, sai đơn vị, batch, trạng thái lot hoặc dữ liệu tồn | Kiểm tra số lượng gốc, postings đã phát sinh, UoM và thông báo lỗi chi tiết |
| Người dùng đã post 321 bằng MM nhưng QM vẫn hiển thị lượng chưa xử lý | Chuyển kho ngoài quy trình QM, lệch cách gắn stock posting vào inspection lot | Truy material documents và lot, đánh giá quy trình phục hồi phù hợp; không post trùng |
| MMBE cho thấy blocked stock tăng dù UD chấp nhận | UD code và stock posting là các quyết định khác nhau; partial acceptance hay tự động theo cấu hình | Xem UD code, stock posting quantities, selected set và follow-up action |
| Hàng bị scrap nhưng không có tài khoản chi phí như mong đợi | Stock không được định giá, account determination, posting period hoặc đối tượng chi phí đặc biệt | Xem accounting document, material/valuation master và GL thực tế |
| Có 321/350 nhưng không có FI document giá trị | Điều chuyển giữa stock type cùng valuation area không đổi tổng giá trị | Xác minh material document và stock quantity; thiếu FI không nhất thiết là lỗi |
| Quality lot không xuất hiện sau 101 | Inspection type chưa active, lot creation rule, nghiệp vụ GR, material/plant không hợp lệ | Đối chiếu QM view, source document, config inspection type và log receipt |
| Return to vendor không thực hiện được sau UD | Thiếu PO/GR reference, quyền/ngày/loại tồn, credit process hoặc hàng đã chuyển sai stock type | Xem nguồn receipt, eligibility cho return, material documents và quy trình MM |
| Lô/stock ở EWM khác trạng thái QM | Warehouse task chưa hoàn tất, tích hợp đồng bộ hoặc chênh thời điểm | Kiểm tra luồng chứng từ QM, IM và EWM ở cùng thời điểm |
| Có cùng một lượng hàng bị “release” hai lần | Trùng stock posting, thao tác thủ công ngoài QM, hoặc nhầm nhiều lot cùng material | So material document list, inspection lots và số lượng theo batch/reference |

Các cách xử lý an toàn bắt đầu từ việc **truy chứng từ gốc**, xác định chính xác sai lệch ở **UD**, **stock posting**, **physical stock** hay **FI/CO**. Nếu cần đảo movement hoặc điều chỉnh stock, phải đánh giá các nghiệp vụ theo sau và tuân thủ quyền/phê duyệt; tuyệt đối không ghi thêm một movement để “cho khớp số” mà không rõ nguồn sai.

## 10. Tình huống thực hành và đáp án tự đối chiếu

**Bối cảnh độc lập:** Nhà máy 1000 nhận **120 chiếc FG-200** từ production order bằng goods receipt 101 vào **quality inspection stock**. Hệ thống tạo inspection lot **LQ-2001**, thuộc inspection type 04 đang active và có stock posting qua lot. Thành phẩm được định giá theo **standard price 250.000 VND/chiếc**; cùng một valuation area, không có split valuation, special stock, biến động tồn khác hoặc thay đổi giá. Toàn bộ 120 chiếc chưa được post khỏi QI khi bắt đầu tình huống.

Kiểm tra xác định **95 chiếc đạt sử dụng**, **15 chiếc cần giữ blocked để đánh giá thêm**, **10 chiếc phải scrap**. Người có thẩm quyền chọn mã UD phù hợp với quyết định lô này và thực hiện stock posting theo quy trình đã được cấu hình. Giả sử hệ thống cho phép các luồng 321, 350, 553 trong cùng một phiên xử lý.

**Yêu cầu thực hành:**

1. Lập bảng phân bổ số lượng từ QI sang unrestricted, blocked và scrap; xác định QI còn lại.
2. Tính giá trị tồn ngay sau GR 101, giá trị sau stock posting và chi phí scrap theo giá tiêu chuẩn.
3. Giải thích movement nào thường **không** thay đổi tổng giá trị tồn và movement nào **có thể** phát sinh bút toán giảm tồn.
4. Nếu UD đã lưu nhưng người dùng mới post 95 chiếc sang unrestricted, bao nhiêu chiếc vẫn ở QI và cần xem điều gì trước khi xử lý tiếp?
5. Kể tên ít nhất bốn bằng chứng/trường dữ liệu để đối chiếu QM–MM–FI/CO và lý do không được phát sinh thêm GR 101.

<details>
<summary><strong>Đáp án tự đối chiếu</strong></summary>

1. Phân bổ **95 chiếc QI → unrestricted**, **15 chiếc QI → blocked**, **10 chiếc QI → scrap**. QI cuối = 120 − 95 − 15 − 10 = **0 chiếc**. Tồn còn trên sổ = 95 + 15 = **110 chiếc**; 10 chiếc rời tồn do scrap.
2. Giá trị sau GR 101 = 120 × 250.000 = **30.000.000 VND**. Giá trị giảm do scrap = 10 × 250.000 = **2.500.000 VND**. Giá trị tồn còn lại = 30.000.000 − 2.500.000 = **27.500.000 VND**, trong đó unrestricted = **23.750.000 VND** và blocked = **3.750.000 VND**.
3. **321**, **350** trong giả định chuyển stock type cùng phạm vi định giá **không đổi tổng giá trị tồn**; **553** scrap hàng được định giá làm giảm tồn 2.500.000 VND và thường có bút toán chi phí/đối ứng tùy account determination. Các mã phải được kiểm chứng trên chứng từ thực tế.
4. Sau khi chỉ post 95 chiếc, **QI còn 25 chiếc**, không phải 15 chiếc. Cần kiểm tra inspection lot status, **stock to be posted = 25**, material documents đã phát sinh, phân bổ còn dự kiến 15 blocked và 10 scrap, quyền/chức năng xử lý stock sau UD và posting period; không post thêm 25 unrestricted chỉ để làm QI về 0.
5. Ví dụ: **inspection lot number LQ-2001**, UD code/người/ngày quyết định, material document **101**, các material documents **321/350/553**, posting date, material/plant/batch, MMBE theo stock type, accounting document giảm tồn khi scrap và account assignment nếu có. Không thêm **GR 101** vì 120 chiếc đã được ghi nhận là tồn kho từ production order; các movement tiếp theo chỉ phân loại hoặc giảm lượng tồn đó.

</details>

## 11. Checklist rà soát và bàn giao kết quả QM

- [ ] Xác minh **material, plant, batch/serial, inspection lot, inspection type** và chứng từ nguồn.
- [ ] Đảm bảo kết quả kiểm định, đặc tính bắt buộc, sample và ngoại lệ đã được ghi nhận phù hợp.
- [ ] Xác minh **UD code** được chọn đúng selected set, thẩm quyền và thời điểm.
- [ ] Kiểm tra **lot có stock-relevant hay không**; không mặc định UD sẽ thay đổi tồn.
- [ ] Đối soát **stock to be posted**, lượng unrestricted, blocked, scrap/return và phần còn lại; không post vượt hoặc post trùng.
- [ ] Đọc lại **material documents** phát sinh và stock overview tại đúng plant, storage location và stock type.
- [ ] Nếu có batch status hoặc EWM, đối chiếu trạng thái batch/warehouse để bảo đảm khả năng sử dụng thực tế.
- [ ] Kiểm tra **FI/CO** khi có scrap, return hay nghiệp vụ tác động giá trị; không mặc định chuyển stock type luôn tạo bút toán FI.
- [ ] Xác minh **follow-up actions** đã tạo được chứng từ/quy trình đích hoặc có người phụ trách xử lý.
- [ ] Ghi nhận **nguyên nhân sai lệch**, bằng chứng chứng từ và tình trạng xử lý còn mở để bàn giao cho MM, PP, SD hoặc FI/CO.

**Điểm then chốt:** Đối với SAP QM, một **usage decision** cho biết doanh nghiệp đã đánh giá lô hàng ra sao; **stock posting** cho biết từng số lượng được sử dụng, giữ lại hay loại bỏ; **follow-up action** cho biết công việc tiếp theo đã được kích hoạt và hoàn tất đến đâu. Muốn kết luận hàng đã sẵn sàng cho sản xuất hoặc giao bán, người làm SAP Functional phải kiểm tra đồng thời **inspection lot/UD**, **stock type và material documents**, cùng **bút toán hoặc chứng từ liên phân hệ thực sự phát sinh**.
