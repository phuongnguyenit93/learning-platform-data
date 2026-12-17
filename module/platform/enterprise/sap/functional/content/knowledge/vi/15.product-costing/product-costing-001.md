# Liên kết material master, BOM, routing và dữ liệu định giá trong tính giá thành

## 1. Mục tiêu và phạm vi

Một cost estimate chỉ đáng tin khi có thể giải thích được cả **số lượng đầu vào** lẫn **giá dùng để quy đổi đầu vào thành tiền**. Tổng giá thành hợp lý về mặt số học chưa chứng minh SAP đã chọn đúng phương án sản xuất hoặc đúng nguồn giá.

Trong phạm vi SAP Functional và chương Giá thành sản phẩm, bài này nối dữ liệu MM, PP và CO để người học có thể:

- Truy từ một dòng chi phí vật tư về material, plant, BOM item, đơn vị tính và nguồn giá.
- Truy từ chi phí sản xuất về routing operation, work center, công thức tính activity và activity price.
- Phân biệt lỗi chọn cấu trúc, lỗi lượng, lỗi giá và lỗi phân loại chi phí.
- Lập một bảng đối chiếu có thể kiểm chứng trước khi đề nghị cập nhật giá chuẩn.

Material cost estimate có quantity structure dùng BOM và routing hoặc master recipe để tính chi phí dự kiến của sản phẩm, không gắn trực tiếp với một lệnh sản xuất cụ thể. Quy trình gồm xác định cấu trúc, định giá, bổ sung các khoản được cấu hình, tính overhead và phân tích kết quả. Nguồn: [SAP Help – Cost Estimate with Quantity Structure: Process Flow](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/c4a4b9537cceb44ce10000000a174cb4.html).

Bài dùng mô hình sản xuất rời rạc với routing. Các mã material, plant, production version, work center, cost center, activity type và các số tiền trong ví dụ đều **giả định để học tập**. Chưa có thao tác hay kết quả chạy thực tế trên một hệ thống SAP. Khi áp dụng, cần đối chiếu edition, release, ứng dụng được cấp quyền và cấu hình của hệ thống đang dùng; không coi tên trường, mã tùy chỉnh hoặc cách chọn dữ liệu trong ví dụ là cấu hình chuẩn của mọi doanh nghiệp.

### 1.1. Bốn câu hỏi phải trả lời được

| Câu hỏi | Bằng chứng cần thu thập |
|---|---|
| Đang tính cho đối tượng nào? | Material, plant, bối cảnh định giá, currency, costing variant và costing version |
| Đang tính theo cách sản xuất nào? | Production version nếu được dùng; BOM usage/alternative; task list type/group/counter thực sự được chọn |
| Lượng và giá đến từ đâu? | BOM/routing sau quy đổi; công thức work center; nguồn giá vật tư; activity price và kỳ liên quan |
| Kết quả đã tác động gì? | Cost estimate đã lưu hay chưa; có marking/release hay chưa; bằng chứng cập nhật giá nếu có |

Một hồ sơ chỉ có ảnh chụp tổng giá thành không đủ để trả lời bốn câu hỏi trên.

## 2. Bản đồ liên kết dữ liệu

~~~mermaid
flowchart TD
    M["Material + plant và dữ liệu costing/MRP"] --> Q["Xác định quantity structure"]
    V["Costing variant và các tham số kiểm soát"] --> Q
    D["Ngày, cỡ lô và tiêu chí lựa chọn"] --> Q
    Q --> B["BOM được chọn: thành phần và lượng"]
    Q --> R["Routing được chọn: operation và standard values"]
    B --> U["Quy đổi đơn vị và lượng cho costing lot"]
    U --> PM["Giá vật tư theo valuation strategy"]
    R --> W["Work center: công thức và activity types"]
    W --> C["Cost center và activity price"]
    PM --> I["Itemization"]
    C --> I
    I --> O["Overhead theo costing sheet"]
    O --> S["Cost component split và tổng chi phí"]
    S --> A["Đối chiếu và lưu kết quả"]
~~~

Sơ đồ là cách đọc quan hệ nghiệp vụ, không biểu diễn toàn bộ chương trình nội bộ của SAP. Hai nhánh vật tư và hoạt động cùng hội tụ vào kết quả nhưng có nguồn dữ liệu khác nhau. Vì vậy không thể sửa mọi sai lệch bằng cách thay giá ở material master.

### 2.1. Material master đặt bối cảnh, không chứa toàn bộ công thức giá thành

Material master chứa dữ liệu theo nhiều cấp tổ chức. Khi kiểm chứng, luôn ghi material cùng plant và bối cảnh định giá tương ứng. Hai plant cùng dùng một mã vật tư vẫn có thể có dữ liệu mua/sản xuất, nguồn cung và định giá khác nhau.

Trong các trường accounting/costing, valuation class phục vụ xác định tài khoản; price control liên quan cách định giá biến động vật tư; costing lot size là lượng mặc định nếu lúc tạo estimate không nhập lượng riêng. Các trường này có mục đích khác nhau. Nguồn: [SAP Help – Create Material Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9f94d7531a4d414de10000000a174cb4.html?locale=de-DEversion%3D1909.000).

Không suy rằng material có price control S thì mọi cost estimate bắt buộc lấy current standard price. Để giải thích một giá được chọn, phải đọc strategy định giá của chính estimate đó.

Dùng bảng sau làm phiếu điều tra; đây là nhóm kiểm tra đề xuất, không phải danh sách trường bắt buộc của một màn hình duy nhất:

| Nhóm kiểm tra | Cần ghi nhận | Câu hỏi nghiệp vụ |
|---|---|---|
| Nhận diện | Material, mô tả, plant | Đúng sản phẩm và nơi sản xuất chưa? |
| Đơn vị | Base UoM, conversion với UoM của BOM | Hai lượng đang so sánh có cùng đơn vị chưa? |
| Nguồn cung | Procurement và special procurement liên quan costing | Mua ngoài, tự sản xuất hay lấy giá từ nguồn khác? |
| Cấu trúc | Các chỉ định production version/BOM/task list nếu có | Có ép chọn một phương án cụ thể không? |
| Phạm vi tính | Chỉ báo costing, trạng thái material | Đối tượng có được đưa vào costing theo cấu hình không? |
| Định giá | Các loại giá, ngày hiệu lực, price unit, currency | Có dữ liệu phù hợp với strategy và ngày không? |
| Phân tích | Origin group, overhead group nếu dùng | Phân biệt nguồn chi phí và nhóm overhead ra sao? |

Các thông tin về production version, BOM/routing, procurement, scrap và costing lot có thể nằm trong dữ liệu costing/MRP. SAP cũng phân biệt special procurement cho costing với special procurement dùng trong MRP; không nên chỉ kiểm tra một view rồi kết luận chúng đồng nhất. Nguồn: [SAP Help – Entries for the Quantity Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/fb96d7531a4d414de10000000a174cb4.html?locale=en-US).

### 2.2. Hai chỉ báo dễ bị đọc nhầm

**With quantity structure** không có nghĩa “BOM và routing chắc chắn đầy đủ, đúng và sẽ được chọn”. Nó thể hiện cách costing thông thường và còn liên quan việc tìm dữ liệu costing để chuyển dùng.

**No costing hoặc trạng thái chặn costing** cần được phân biệt với không tìm thấy giá. Một đối tượng bị loại hoặc bị chặn từ đầu không được chẩn đoán giống một dòng có quantity nhưng không có valuation. Origin group có thể tách các vật tư cùng cost element cho mục đích phân tích; overhead group tham gia xác định điều kiện overhead. Nguồn: [SAP Help – General Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9994d7531a4d414de10000000a174cb4-1584.html).

Khi thu thập bằng chứng, ghi đúng giá trị hiện có và chức năng của trường. Không thay cờ chỉ để estimate “chạy xanh” khi chưa xác định lý do nghiệp vụ.

## 3. Chọn đúng quantity structure trước khi xem giá

### 3.1. Production version là mối nối của một phương án sản xuất

Production version xác định một phương thức sản xuất qua alternative BOM/BOM usage, task list type/group/counter, cùng giới hạn cỡ lô và hiệu lực. Nó giúp người kiểm chứng nhận diện cặp BOM và routing thuộc cùng một phương án. Nguồn: [SAP Help – Production Versions in Cost Object Controlling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/f3c7d8530439414de10000000a174cb4.html).

Ví dụ giả định: version PV01 dùng dây chuyền thủ công và PV02 dùng dây chuyền tự động. Nếu PV02 tốn ít giờ lao động hơn nhưng có setup lớn hơn, việc estimate chọn PV01 hay PV02 có thể làm thay đổi giá thành dù bảng giá vật tư giống hệt nhau.

Không kết luận “SAP dùng PV02” chỉ vì PV02 đang hiển thị trong một danh sách master data. Cần đọc ID cấu trúc đã đi vào estimate và lưu lại bằng chứng chọn.

### 3.2. Có nhiều nguồn ảnh hưởng đến lựa chọn

Trong cơ chế costing được SAP ERP mô tả, quantity structure control trong costing variant liên kết với BOM application và routing selection. Tiêu chí lựa chọn xét usage, status, ngày hợp lệ và phạm vi lot size; một cấu trúc không thỏa có thể bị bỏ qua để tiếp tục tìm phương án khác. Nguồn: [SAP Help – Quantity Structure Control Through Customizing](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/ee94d7531a4d414de10000000a174cb4.html).

Người phân tích nên kiểm tra theo chuỗi:

1. Đầu vào của estimate có chỉ định production version hoặc BOM/task list không?
2. Material master có chỉ định cấu trúc hay special procurement cho costing không?
3. Costing variant sử dụng quantity structure control nào?
4. Ngày và costing lot có phù hợp với phương án mong muốn không?
5. Estimate thực sự chọn BOM alternative và routing group/counter nào?

Đây là thứ tự điều tra để tìm nguyên nhân; không phải tuyên bố một thứ tự ưu tiên giống nhau trong mọi edition.

Với màn hình đầu vào được tài liệu SAP ERP mô tả, có thể nhập production version hoặc bộ dữ liệu BOM/routing cho header material. Khi đồng thời nhập version và thêm dữ liệu cấu trúc, version được ưu tiên trong luồng đó. Nguồn: [SAP Help – Quantity Structure Control Through the Initial Screen](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/f794d7531a4d414de10000000a174cb4.html?q=CPP4).

Điều có ích cho thực hành là tránh một bộ đầu vào mơ hồ. Ghi rõ phương án muốn kiểm tra, cách yêu cầu chọn phương án và kết quả hệ thống đã chọn; không dựa vào phỏng đoán từ giá trị mặc định.

### 3.3. Tách ba nhóm ngày

| Nhóm ngày | Vai trò chính |
|---|---|
| Quantity structure date | Làm mốc chọn cấu trúc BOM/routing hợp lệ |
| Valuation date | Làm mốc tìm dữ liệu giá hợp lệ cho vật tư, activity và nguồn mua liên quan |
| Costing date from/to | Thể hiện khoảng hiệu lực của cost estimate theo costing type/date control |

Date control gắn với costing variant quyết định ngày đề xuất và khả năng thay đổi ngày. Không mặc định ngày mở màn hình, ngày cấu trúc và ngày định giá phải bằng nhau. Nguồn: [SAP Help – Costing Dates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/0395d7531a4d414de10000000a174cb4.html).

Ví dụ giả định: một thành phần mới có hiệu lực từ 01/01/2027 nhưng quantity structure date vẫn là 15/12/2026. Việc không thấy thành phần mới trong estimate chưa chứng minh BOM bị mất dữ liệu. Cần kiểm tra mốc lựa chọn trước.

### 3.4. Costing lot không phải luôn là lượng mặc định trên material

Nếu nhập một costing lot riêng khi tạo estimate thì lượng này được sử dụng thay cho costing lot mặc định của material trong cơ chế được nguồn SAP mô tả. Nguồn: [SAP Help – Entries for the Quantity Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/fb96d7531a4d414de10000000a174cb4.html?locale=en-US).

Vì vậy hồ sơ so sánh phải có **lot thực tế của từng estimate**. Chỉ nhìn thấy material master vẫn ghi 100 EA không đủ để kết luận hai estimate đều được tính cho 100 EA.

Một thay đổi lot có thể gây hai loại tác động khác nhau:

- Vẫn dùng cùng phương án nhưng phân bổ các khoản theo lô trên nhiều hoặc ít sản phẩm hơn.
- Vượt qua ngưỡng lựa chọn và chuyển sang BOM/routing hoặc production version khác.

Khi giải thích biến động đơn giá, phải xác định loại tác động nào đã xảy ra.

## 4. Từ BOM sang lượng vật tư được định giá

### 4.1. Đọc lượng theo base quantity của BOM

BOM liệt kê vật tư cần cho sản phẩm; thành phần cũng có thể là một cụm có BOM riêng. Cấu trúc này tạo quan hệ giữa cấp thành phẩm và các cấp vật tư bên dưới. Nguồn: [SAP Help – Bills of Material](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/a594d7531a4d414de10000000a174cb4.html?locale=en-US).

Với ví dụ đơn giản không scrap, không fixed quantity và không quy tắc đặc biệt:

~~~text
Lượng thành phần cho costing lot
= Lượng thành phần trên BOM × Costing lot / Base quantity của BOM
~~~

Giả sử BOM cần 25 KG cho base quantity 10 EA. Costing lot 100 EA cần 250 KG. Nếu đọc nhầm 25 KG là lượng cho 1 EA, lượng và chi phí bị phóng đại mười lần.

SAP điều chỉnh lượng BOM theo base quantity và costing lot; khi BOM dùng đơn vị khác đơn vị tồn kho, cần chuyển đổi lượng phù hợp trước định giá. Ngày hiệu lực item và costing relevancy cũng ảnh hưởng việc item có được đưa vào estimate. Nguồn: [SAP Help – Information in the BOM Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ae94d7531a4d414de10000000a174cb4.html?locale=en-US).

Phiếu đối chiếu nên tách rõ ba cột lượng:

| Thành phần | Lượng gốc và UoM trên BOM | Lượng cho lot và UoM định giá |
|---|---|---|
| RM-A, ví dụ | 25.000 G cho 10 EA | 250 KG cho 100 EA |
| Ý nghĩa | Dữ liệu kết cấu sản phẩm | Lượng được nhân với giá theo KG |

Không so trực tiếp số 25.000 với 250 để kết luận lượng giảm. Hai số đang thể hiện hai cơ sở khác nhau.

### 4.2. Không áp công thức tuyến tính cho mọi BOM item

Trước khi nhân tỷ lệ, kiểm tra item category, tính chất lượng cố định, costing relevance, ngày hiệu lực và các yếu tố scrap. Non-stock item có thể lấy dữ liệu giá từ dữ liệu mua trên chính BOM item; stock item và non-stock item không nên được điều tra giá theo cùng một giả định. Nguồn: [SAP Help – Information in the BOM Items](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/ae94d7531a4d414de10000000a174cb4.html?locale=en-US).

Với phantom hoặc special procurement, cần theo dõi cách cấu trúc thực sự được bung và cách chi phí được chuyển vào cấp trên. Không tự thêm một giá cho “cụm trung gian” khi itemization đã chứa các thành phần của cụm đó.

Đối với fixed quantity, không suy từ tên cờ rằng “luôn một lần cho toàn bộ mọi lô, bất kể cỡ lô và cấu trúc”. Hãy đọc quy tắc áp dụng của item và kiểm tra lượng được hệ thống tạo ra. Bài toán số ở phần sau loại trừ fixed-quantity BOM items để tập trung vào liên kết dữ liệu.

### 4.3. Scrap là giả định lượng, không phải phụ phí giá

SAP phân biệt assembly scrap, component scrap và operation scrap; product costing dùng scrap để xác định tiêu hao thêm của vật tư và dịch vụ. Nguồn: [SAP Help – Scrap Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b305c453f57eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Ví dụ tách riêng: theo quy tắc component scrap được SAP Learning minh họa, lượng cơ sở 100 KG với component scrap 10% thành 110 KG. Đây là ví dụ về tăng lượng; không phải tăng đơn giá mỗi KG thêm 10%. Khi có cả scrap ở nhiều vị trí, cần xét vị trí khai báo, quy tắc ưu tiên và net indicator thay vì cộng mọi tỷ lệ một cách máy móc. Nguồn: [SAP Learning – Calculating Scrap](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/calculating-scrap).

Phương pháp kiểm tra đề xuất là lập cầu nối:

~~~text
Lượng BOM quy về costing lot
→ tác động scrap theo quy tắc áp dụng
→ quy đổi sang đơn vị dùng để định giá
→ lượng cuối cùng trên itemization
~~~

Nếu chưa giải thích được cầu nối lượng, chưa nên đổ nguyên nhân cho giá mua.

### 4.4. Cost rollup và nguy cơ cộng hai lần

Khi tính nhiều cấp, chi phí của cấp dưới được đưa vào cấp trên; transfer control còn có thể cho phép dùng dữ liệu costing đã có hoặc dữ liệu từ plant khác theo điều kiện cấu hình. Do đó không phải mọi estimate đều tính mới mọi cấp từ đầu. Nguồn: [SAP Help – Valuation of Materials](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/caf14b5399b57425e10000000a44176d-144.html).

Ví dụ độc lập, giả định một cụm SUB có giá thành 40.000 VND/EA, gồm 30.000 vật tư và 10.000 gia công. Thành phẩm TOP cần 2 SUB, thêm 10.000 vật tư riêng và 5.000 hoạt động riêng:

~~~text
TOP = 2 × 40.000 + 10.000 + 5.000 = 95.000 VND/EA
~~~

Chi tiết vật tư 60.000 bên trong 2 SUB đã nằm trong 80.000 chi phí cụm. Nếu cộng thêm 60.000 vào 95.000 thì đã đếm hai lần. Khi đọc báo cáo nhiều cấp, cần phân biệt dòng tổng của cụm với dòng phân rã giải thích tổng đó.

## 5. Từ routing sang chi phí hoạt động

### 5.1. Routing cung cấp lượng công việc; work center nối sang CO

Trong costing có quantity structure, routing đưa work center vào estimate. Work center liên kết với cost center và các activity type; standard value key xác định ý nghĩa và chiều đơn vị của standard values. Control key ảnh hưởng việc operation có được tính và xử lý nội bộ hay bên ngoài. Nguồn: [SAP Help – Work Centers and Resources](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b1a5b953495bb44ce10000000a174cb4.html).

Chuỗi cần giải thích đối với một hoạt động nội bộ:

~~~text
Operation được chọn
→ Standard value và operation base quantity
→ Work center + costing formula
→ Lượng activity và UoM
→ Cost center/activity type + dữ liệu giá phù hợp
→ Chi phí activity
~~~

Một con số 0,50 H trong routing chưa tự nói rằng estimate phải dùng 0,50 H, 5 H hay một lượng khác. Cần biết cơ sở lượng và công thức thực tế.

Work center gán formula key cho activity type; formula quyết định cách tính lượng activity đầu vào cho operation và phải được phép dùng cho costing. Một cost center có thể liên kết nhiều work center. Nguồn: [SAP Help – Linking of Cost Centers and Business Processes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/cd94d7531a4d414de10000000a174cb4-1581.html?q=OBYA&version=2023.latest).

### 5.2. Tách lượng activity và activity price

Trong mô hình đơn giản:

~~~text
Chi phí activity = Lượng activity × Đơn giá activity / Price unit
~~~

Ví dụ giả định: 5 H máy × 300.000 VND/H = 1.500.000 VND. Nếu chi phí báo cáo là 1.650.000, cần phân biệt hai giả thuyết:

- Lượng vẫn 5 H nhưng rate là 330.000 VND/H.
- Rate vẫn 300.000 VND/H nhưng lượng là 5,5 H.

Hai trường hợp cho cùng một tổng nhưng cần sửa hoặc giải thích ở các nguồn khác nhau. Không đủ căn cứ để yêu cầu CO thay giá khi chưa đối chiếu lượng.

SAP mô tả định giá hoạt động dựa trên standard values của routing, formula và efficiency key của work center, cùng activity prices trong CO. Valuation variant điều khiển cách lấy giá; trong tài liệu ERP có tham số planned/actual version. Nguồn: [SAP Help – Valuation of Production Activities](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/0a95d7531a4d414de10000000a174cb4-276.html?locale=en-US&q=CPP4&state=PRODUCTION&version=6.18.latest).

Đơn giá activity là đơn giá phân bổ của một loại hoạt động; không mặc định bằng tiền lương theo giờ của một nhân viên. Với một rate được cung cấp, hồ sơ vẫn cần chỉ rõ cost center, activity type, kỳ/năm, bối cảnh kế hoạch hoặc thực tế theo cấu hình, đơn vị và price unit.

### 5.3. Setup theo lô và chạy theo sản lượng

Bài toán sau chủ động đặt công thức giả định:

~~~text
Machine run hours = Machine standard hours × Lot / Operation base quantity
Labor run hours   = Labor standard hours × Lot / Operation base quantity
Setup hours       = 2 H cho một costing lot trong phạm vi ví dụ
~~~

Đây là công thức của tình huống học, không phải khẳng định mọi work center dùng công thức như vậy. Số splits, efficiency, scrap, routing alternative hoặc công thức khác có thể làm kết quả khác.

“Chi phí setup không đổi khi tăng lot trong ví dụ” cũng không đồng nghĩa “setup luôn thuộc fixed cost trong mọi báo cáo SAP”. Tính phụ thuộc vào cỡ lô của lượng hoạt động và cách tách fixed/variable của activity price là hai câu hỏi cần đọc riêng.

Trong điều tra, hãy lấy công thức costing đang được dùng để giải thích lượng. Không dùng thời gian lịch hoặc capacity requirements thay thế trực tiếp cho activity input chỉ vì chúng cùng xuất phát từ operation.

### 5.4. Có operation nhưng không có chi phí

Điểm cần phân biệt là: operation có tồn tại trong routing, operation có được chọn vào cấu trúc và operation có relevant to costing là các điều kiện khác nhau. Tài liệu SAP về quantity structure control còn lưu ý costing indicator ở control key và costing relevance của operation. Nguồn: [SAP Help – Parameters for Quantity Structure Control](https://help.sap.com/docs/PRODUCT_ID/92419cca24534eaebb91b731261d911a/eb94d7531a4d414de10000000a174cb4.html).

Nếu routing có bước kiểm tra chất lượng nhưng estimate không có dòng hoạt động tương ứng, hãy kiểm tra cấu trúc và phạm vi costing trước, rồi mới kiểm tra rate. Một bước được xử lý bằng external processing cũng cần điều tra theo nguồn giá mua phù hợp, thay vì cố gán một internal activity price.

## 6. Từ giá nguồn đến giá trị được tính

### 6.1. Costing variant và valuation variant có vai trò khác nhau

Costing variant tập hợp các tham số phục vụ mục đích và cách tính; valuation variant bên trong điều khiển định giá vật tư, hoạt động và các nhóm chi phí liên quan. Nó còn có thể liên kết costing sheet cho overhead. Nguồn: [SAP Learning – Configuring the Costing Variant](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/configuring-the-costing-variant).

Vì vậy khi hai estimate có cùng BOM/routing nhưng tổng khác nhau, ngoài dữ liệu master đã thay đổi, cần so cả costing variant và bộ tham số được áp dụng.

Trong Public Edition 2608, SAP mô tả rằng nếu có nhiều material price strategies thì dùng giá đầu tiên có sẵn theo sequence; cấu hình valuation variant riêng cho plant ưu tiên hơn cấu hình không riêng plant. Dữ liệu internal activity còn có Plan Category trong phạm vi này. Nguồn: [SAP Help – Configuration of Valuation Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/63652bacb5b2443688fee1ed26f1d38f.html?locale=en-US).

Không biến ví dụ Public Edition đó thành hướng dẫn gán Plan Category cho mọi hệ ERP hoặc mọi hệ S/4HANA. Khi gặp một trường phiên bản/kế hoạch khác nhau giữa các hệ thống, phải xác định đúng mô hình hệ thống đang dùng.

### 6.2. Strategy sequence không phải phép chọn giá thấp nhất

Ví dụ giả định về sequence dùng trong bài:

| Thứ tự | Nguồn tìm kiếm | Dữ liệu của RM-B |
|---|---|---|
| 1 | Planned price 1 còn hợp lệ | 12.000 VND/EA |
| 2 | Current standard price dùng làm nguồn tiếp theo | 11.000 VND/EA |

Theo giả định “lấy giá hợp lệ đầu tiên”, RM-B được tính 12.000 VND/EA dù giá ở bước 2 thấp hơn. Nếu người đối chiếu dùng 11.000 chỉ vì đó là giá chuẩn đang nhìn thấy, bảng tính tay sẽ không khớp với logic đã đặt.

Với một dòng giá, ghi tối thiểu:

~~~text
Nguồn giá + giá trị + price unit + UoM + currency
+ ngày/kỳ liên quan + strategy đã dùng + bối cảnh tổ chức
~~~

Nếu định giá từ Purchasing, cần có strategy và dữ liệu mua phù hợp; “có một PO gần đây” chưa đủ chứng minh estimate sử dụng đúng PO đó. SAP mô tả việc truy dữ liệu Purchasing cho vật tư, subcontracting và external processing thông qua các thiết lập valuation tương ứng. Nguồn: [SAP Help – Master Data in Purchasing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/d096d7531a4d414de10000000a174cb4.html).

### 6.3. Price unit dễ làm sai nhiều bậc độ lớn

Trong ví dụ tự tạo:

~~~text
Giá ghi nhận: 4.800.000 VND cho 100 KG
Giá quy về 1 KG: 4.800.000 / 100 = 48.000 VND/KG
Lượng định giá: 250 KG
Chi phí: 250 × 48.000 = 12.000.000 VND
~~~

Nếu nhân 250 × 4.800.000, kết quả lớn hơn đúng 100 lần. Ngược lại, nếu giá đã được báo cáo theo 1 KG mà tiếp tục chia 100, chi phí sẽ bị giảm 100 lần.

Không dùng “hệ thống bị lỗi giá” để mô tả một chênh lệch khi chưa chuẩn hóa price unit, UoM và currency. Bảng reconciliation nên giữ cả giá gốc lẫn giá chuẩn hóa để người khác kiểm tra được phép chuyển.

### 6.4. Currency và nhiều bối cảnh định giá

Hai số tiền chỉ so sánh được khi cùng cơ sở tiền tệ và cùng phạm vi chi phí. Khi có nhiều currency hoặc ledger/valuation view, cần ghi rõ số đang đọc. Bài toán này chỉ dùng VND và một phạm vi định giá duy nhất; không giả định số liệu của các bối cảnh khác luôn bằng nhau.

Một ví dụ về khác biệt phạm vi là inventory costing trong Public Edition: tài liệu SAP mô tả các valuation alternative và costing variant theo ledger cho mục đích định giá bảng cân đối. Đây là mục đích khác với việc thiết lập giá chuẩn cho các biến động tương lai. Nguồn: [SAP Help – Inventory Costing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/e149d153c9684608e10000000a174cb4.html?form=mg0av3&locale=en-US).

## 7. Overhead và cost component: kiểm tra cả cơ sở lẫn phân loại

### 7.1. Overhead không chỉ là một tỷ lệ trên tổng

Costing sheet xác định base, overhead rate và điều kiện áp dụng; rate có thể theo phần trăm hoặc theo lượng. Credit key và cost element cũng là phần của cấu hình overhead. Nguồn: [SAP Help – Costing Sheet](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b412d553088f4308e10000000a174cb4-979.html?q=Deriving+the+Functional+Area&version=2023.latest).

Để kiểm tra một khoản overhead, cần trả lời:

- Base gồm những dòng/cost element/origin nào?
- Tỷ lệ hoặc số tiền theo lượng nào còn hiệu lực?
- Phạm vi sản phẩm, plant hoặc điều kiện liên quan nào được áp dụng?
- Base dùng full, fixed hay variable cost theo cấu hình?
- Dòng tổng có bao gồm overhead khác hay không?

Việc một khoản mang tên “material overhead” không tự chứng minh nó áp lên mọi vật tư. Trong ví dụ sắp dùng, packaging được chủ động loại khỏi base; đây là giả định rõ ràng của bài.

SAP Learning mô tả costing sheet tổ chức base theo cost elements và origins, cùng dependency và thời hạn của rate. Do đó cần đọc quy tắc cấu hình, không đoán base từ nhãn item category trên báo cáo. Nguồn: [SAP Learning – Applying Overhead Costs to a Product](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/applying-overhead-costs-to-a-product).

Với một cost estimate, dòng overhead là chi phí dự kiến trong phép tính. Không diễn giải nó thành bằng chứng rằng cost center đã có một bút toán credit thực tế; nếu cần kiểm tra actual allocation, phải xem chứng từ actual riêng.

### 7.2. Cost component split giải thích tổng chi phí

Cost component split trình bày kết quả theo cấu trúc nhóm chi phí được cấu hình. Việc gán cost elements vào components và chọn cost component view ảnh hưởng cách đọc các nhóm và phạm vi hiển thị. Nguồn: [SAP Learning – Explaining the Cost Component Split](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/explaining-the-cost-component-split).

Một khoản 1.500.000 VND hoạt động máy có thể được trình bày trong một component “Sản xuất” theo cấu hình ví dụ. Khi tổng đúng nhưng component sai, hướng điều tra là đường gán cost element/origin/component và cost view; chưa đủ căn cứ sửa lượng máy.

Primary cost component split có thể cho thấy chi phí hoạt động theo các yếu tố gốc như khấu hao, thay vì chỉ nằm trong nhóm chi phí phân bổ hoạt động. Nguồn: [SAP Help – Primary Cost Component Split](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a8a2d553088f4308e10000000a174cb4-1368.html?q=KEU5&version=2023.latest).

Không cộng tổng activity thêm một lần nữa với toàn bộ phần phân rã của chính nó. Phân rã là cách giải thích cấu thành, không phải khoản chi phí mới.

## 8. Ca minh họa tự chứa: nối dữ liệu để tính và giải thích kết quả

### 8.1. Bối cảnh và giới hạn của ca

Doanh nghiệp giả định muốn tính chi phí sản xuất dự kiến cho thành phẩm FG-PC01 tại plant P100. Mục tiêu là kiểm chứng nguồn dữ liệu và số học của một estimate; không thực hiện marking, release hay hạch toán.

Tất cả dữ kiện dưới đây chỉ thuộc ca FG-PC01. Dấu chấm phân nhóm hàng nghìn, dấu phẩy biểu thị phần thập phân.

| Tham số | Giá trị giả định |
|---|---|
| Material thành phẩm | FG-PC01 |
| Plant | P100 |
| Base UoM thành phẩm | EA |
| Costing lot được nhập | 100 EA |
| Quantity structure date | 01/01/2027 |
| Valuation date | 01/01/2027 |
| Costing validity dùng trong ca | 01/01/2027–31/12/2027 |
| Currency và phạm vi | VND; một phạm vi định giá để tính chi phí sản xuất |
| Costing variant | Một variant học tập được cấu hình theo các giả định của ca |
| Production version được chọn | PV01 |
| Cấu trúc PV01 | BOM usage phục vụ sản xuất, alternative 01; routing group RT-PC01, counter 01 |
| Hiệu lực PV01/BOM/routing | Có hiệu lực vào ngày chọn; lot 100 và 200 EA đều thuộc phạm vi áp dụng |

Các giả định loại trừ: không scrap, không co-product/by-product, không external processing/subcontracting, không foreign currency, không additive costs, không fixed-quantity BOM item, không transfer từ estimate cũ hoặc plant khác. Không có chi phí bán hàng và quản lý trong tổng được tính. Mọi BOM item trong bảng đều costing-relevant và còn hiệu lực.

### 8.2. Dữ liệu BOM và giá vật tư

BOM header có **base quantity 10 EA**.

| BOM item | Thành phần | Lượng cho 10 EA | Base UoM của thành phần | Quy đổi cần dùng |
|---|---|---:|---|---|
| 0010 | RM-A | 25.000 G | KG | 1.000 G = 1 KG |
| 0020 | RM-B | 20 EA | EA | Không cần đổi |
| 0030 | PK-C | 10 EA | EA | Không cần đổi |

Valuation strategy cho vật tư trong ca được giả định: tìm planned price 1 hợp lệ trước; nếu không có giá phù hợp thì tìm current standard price. Tất cả dữ liệu dưới đây đều thuộc P100 và ngày valuation đã nêu.

| Thành phần | Planned price 1 | Current standard price | Nguồn được dùng trong ca |
|---|---:|---:|---|
| RM-A | Không có giá phù hợp | 4.800.000 VND/100 KG | Current standard price |
| RM-B | 12.000 VND/EA, còn hiệu lực | 11.000 VND/EA | Planned price 1 |
| PK-C | Không có giá phù hợp | 350.000 VND/100 EA | Current standard price |

Bảng trên cố ý để RM-B có giá kế hoạch cao hơn giá chuẩn. Người học phải đi theo sequence đã cho, không tự chọn giá thấp hơn.

### 8.3. Dữ liệu routing và liên kết CO

Routing RT-PC01/counter 01 có operation 0010 sử dụng work center WC-PC01. Operation được tính chi phí nội bộ, relevant to costing. Work center liên kết cost center CC-PC01 và ba activity type trong ca.

| Thành phần hoạt động | Standard value | Công thức giả định cho ca | Activity type |
|---|---:|---|---|
| Máy chạy | 0,50 H cho operation base 10 EA | 0,50 × costing lot / 10 | MACH |
| Lao động chạy | 1,20 H cho operation base 10 EA | 1,20 × costing lot / 10 | LAB |
| Setup | 2,00 H cho một costing lot | Giữ 2,00 H trong cả lot 100 và 200 EA | SET |

Giả định efficiency không điều chỉnh lượng, không có splits làm thay đổi công thức và không có operation khác. Công thức đã được cho đầy đủ nên không cần suy diễn từ một mã formula chuẩn nào.

| Cost center | Activity type | Rate được valuation chọn cho kỳ học tập | Price unit |
|---|---|---:|---|
| CC-PC01 | MACH | 300.000 VND/H | 1 H |
| CC-PC01 | LAB | 150.000 VND/H | 1 H |
| CC-PC01 | SET | 250.000 VND/H | 1 H |

Các rate là đầu vào đã được xác định cho bài toán. Trong hệ thống thật, phải ghi thêm thông tin kỳ/năm và bối cảnh plan/actual theo cách cấu hình áp dụng; không lấy bảng này làm bằng chứng CO đã có dữ liệu.

### 8.4. Quy tắc overhead và nhóm kết quả

Giả định costing sheet của ca có hai khoản độc lập, không tính chồng lên nhau:

| Khoản overhead | Base chính xác | Rate |
|---|---|---:|
| Overhead vật tư | Chi phí RM-A + RM-B; loại PK-C | 2% |
| Overhead sản xuất | Chi phí MACH + LAB; loại SET | 5% |

Giả định cost component cho bài gồm bốn nhóm: nguyên liệu RM-A/RM-B, bao bì PK-C, hoạt động nội bộ MACH/LAB/SET, overhead. Tên và ranh giới này chỉ dùng để trình bày ca; cấu trúc của doanh nghiệp có thể khác.

### 8.5. Bước 1 — Chuyển BOM về lot 100 EA

Hệ số lượng = 100 / 10 = 10.

| Thành phần | Phép tính lượng | Lượng sau quy đổi |
|---|---|---:|
| RM-A | 25.000 G × 10 = 250.000 G | 250 KG |
| RM-B | 20 EA × 10 | 200 EA |
| PK-C | 10 EA × 10 | 100 EA |

Ba kiểm tra ở đây độc lập với nguồn giá: base quantity của BOM, costing lot của estimate và conversion G/KG. Nếu một trong ba yếu tố sai, giá đúng vẫn cho chi phí sai.

### 8.6. Bước 2 — Định giá vật tư

| Thành phần | Giá quy về một đơn vị | Phép tính | Chi phí cho lot 100 EA |
|---|---:|---|---:|
| RM-A | 4.800.000 / 100 = 48.000 VND/KG | 250 × 48.000 | 12.000.000 |
| RM-B | 12.000 VND/EA | 200 × 12.000 | 2.400.000 |
| PK-C | 350.000 / 100 = 3.500 VND/EA | 100 × 3.500 | 350.000 |
| **Tổng vật tư** | | | **14.750.000 VND** |

Ở RM-B, current standard price 11.000 không được dùng vì planned price 1 hợp lệ đã thỏa strategy đầu tiên của ca. Nếu bảng tính tay dùng 11.000 thì cần sửa giả định nguồn giá của bảng tính, chưa có căn cứ thay master data.

### 8.7. Bước 3 — Tính lượng và chi phí activity

| Activity | Lượng tính được | Rate | Chi phí |
|---|---:|---:|---:|
| MACH | 0,50 × 100 / 10 = 5 H | 300.000 VND/H | 1.500.000 |
| LAB | 1,20 × 100 / 10 = 12 H | 150.000 VND/H | 1.800.000 |
| SET | 2 H theo công thức ca | 250.000 VND/H | 500.000 |
| **Tổng hoạt động nội bộ** | | | **3.800.000 VND** |

Ví dụ này không lấy số nhân viên để nhân thêm vào 12 H lao động. Nếu formula thật có hệ số nhân lực, hệ số đó phải được thể hiện trong nguồn lượng; không được tự chèn ngoài công thức đã cho.

### 8.8. Bước 4 — Kiểm tra base overhead rồi mới tính

~~~text
Base overhead vật tư
= 12.000.000 + 2.400.000
= 14.400.000 VND

Overhead vật tư
= 14.400.000 × 2%
= 288.000 VND

Base overhead sản xuất
= 1.500.000 + 1.800.000
= 3.300.000 VND

Overhead sản xuất
= 3.300.000 × 5%
= 165.000 VND

Tổng overhead = 453.000 VND
~~~

Nếu dùng 2% trên toàn bộ 14.750.000, người tính đã đưa PK-C vào base trái giả định. Nếu dùng 5% trên 3.800.000, người tính đã đưa SET vào base trái giả định. Cả hai lỗi đều có thể xảy ra dù người học nhớ đúng tỷ lệ.

### 8.9. Bước 5 — Tổng và đối chiếu theo component

| Nhóm chi phí trong ca | Lot 100 EA | Quy về 1 EA |
|---|---:|---:|
| Nguyên liệu RM-A + RM-B | 14.400.000 | 144.000 |
| Bao bì PK-C | 350.000 | 3.500 |
| Hoạt động MACH + LAB + SET | 3.800.000 | 38.000 |
| Overhead vật tư + sản xuất | 453.000 | 4.530 |
| **Tổng chi phí sản xuất dự kiến** | **19.003.000** | **190.030 VND/EA** |

Hai phép cộng phải thống nhất:

~~~text
Theo nguồn đầu vào:
14.750.000 + 3.800.000 + 453.000 = 19.003.000

Theo nhóm trình bày:
14.400.000 + 350.000 + 3.800.000 + 453.000 = 19.003.000
~~~

190.030 VND/EA là **kết quả kỳ vọng tính tay theo dữ kiện ca**, chưa phải kết quả quan sát từ SAP và chưa phải standard price đã release.

### 8.10. Tăng costing lot lên 200 EA: phải tính lại theo công thức

Giữ nguyên phương án, nguồn giá và rate; cả lot 200 vẫn thỏa hiệu lực và phạm vi lựa chọn.

| Khoản | Lot 100 EA | Lot 200 EA |
|---|---:|---:|
| RM-A | 12.000.000 | 24.000.000 |
| RM-B | 2.400.000 | 4.800.000 |
| PK-C | 350.000 | 700.000 |
| MACH | 1.500.000 | 3.000.000 |
| LAB | 1.800.000 | 3.600.000 |
| SET | 500.000 | 500.000 |
| Overhead vật tư | 288.000 | 576.000 |
| Overhead sản xuất | 165.000 | 330.000 |
| **Tổng** | **19.003.000** | **37.506.000** |
| **Chi phí một EA** | **190.030** | **187.530** |

SET được giữ 2 H vì công thức ca đã quy định. Các khoản còn lại tăng gấp đôi. Setup trên một EA giảm từ 5.000 xuống 2.500, giải thích toàn bộ mức giảm 2.500 VND/EA.

Chỉ đổi cách hiển thị cost base của estimate cũ không đồng nghĩa tái tính với lot mới. SAP Help lưu ý việc đổi cost base hiển thị phân bổ tỷ lệ các dòng, kể cả fixed costs như setup. Muốn đánh giá tác động lot, cần dùng kết quả được tính với lot mới theo công thức và cấu trúc tương ứng. Nguồn: [SAP Help – Analyzing the Results](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/7b85d7531a4d424de10000000a174cb4.html).

### 8.11. Kiểm tra độ nhạy để xác nhận nguyên nhân

Các nhánh sau **độc lập**, đều bắt đầu từ lot 100 EA và tổng gốc 19.003.000. Không cộng dồn các thay đổi.

| Chỉ thay một dữ kiện | Tác động trực tiếp | Tác động overhead | Tổng mới | Đơn giá mới |
|---|---:|---:|---:|---:|
| RM-A giảm còn 45.000 VND/KG | Giảm 750.000 | Overhead vật tư giảm 15.000 | 18.238.000 | 182.380 |
| MACH tăng rate lên 330.000 VND/H | Tăng 150.000 | Overhead sản xuất tăng 7.500 | 19.160.500 | 191.605 |
| LAB tăng standard lên 1,50 H/10 EA | Tăng 450.000 do tăng 3 H | Overhead sản xuất tăng 22.500 | 19.475.500 | 194.755 |

Mỗi nhánh cho một “dấu vết” gồm dòng gốc thay đổi và overhead đi theo base. Nếu quan sát được một biến động tổng tương tự nhưng các dòng thành phần khác nhau, chưa thể khẳng định cùng nguyên nhân.

## 9. Quy trình kiểm chứng trong hệ thống học tập

Các bước dưới đây là quy trình nghiệp vụ đề xuất. Dùng chức năng display và mô phỏng/costing phù hợp với hệ thống được cấp; tên ứng dụng và bố cục có thể khác giữa các edition. Không có yêu cầu cập nhật giá trong bài.

### 9.1. Chốt khóa so sánh

Lập một phiếu cho từng estimate với material, plant, costing variant/version, lot, ngày cấu trúc, ngày valuation, thời hạn costing, currency và cost view đang đọc. Nếu dùng dữ liệu costing đã có, bổ sung nguồn chuyển và ngày của nguồn.

Tài liệu SAP phân biệt transfer control với reference variant: một cơ chế quyết định dùng dữ liệu costing đã tồn tại, cơ chế kia có thể lấy quantity structure của estimate tham chiếu thay vì bung mới. Nguồn: [SAP Help – Parameters for Quantity Structure Control](https://help.sap.com/docs/PRODUCT_ID/92419cca24534eaebb91b731261d911a/eb94d7531a4d414de10000000a174cb4.html).

Vì vậy một BOM đã sửa hôm nay chưa đủ chứng minh estimate đang xem đã dùng BOM mới. Trước khi yêu cầu sửa lại lần nữa, cần xác định estimate được tạo thế nào và đang tham chiếu dữ liệu nào.

### 9.2. Đi từ header xuống itemization

1. Xác nhận BOM usage/alternative, routing group/counter và production version thực sự được chọn nếu có.
2. Với vật tư, đối chiếu lượng BOM, base quantity, UoM conversion và lượng trên itemization.
3. Với hoạt động, đối chiếu operation, work center, formula, activity quantity và rate.
4. Với overhead, đối chiếu base, rate, điều kiện và số tiền.
5. Cộng các dòng cùng phạm vi rồi đối chiếu cost component split.
6. Đọc log và phân biệt thông báo kỹ thuật với kết luận nội dung đúng.

Trong báo cáo kết quả, SAP có các góc nhìn như itemization, cost component split, costed multilevel BOM, dữ liệu cấu trúc và valuation. Dùng chúng để thu bằng chứng ở độ chi tiết phù hợp. Nguồn: [SAP Help – Analyzing the Results](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/7b85d7531a4d424de10000000a174cb4.html).

### 9.3. Tách expected và observed

| Dòng | Expected từ dữ kiện học tập | Observed từ hệ thống | Chênh lệch | Giải thích/bằng chứng |
|---|---:|---:|---:|---|
| RM-A quantity | 250 KG | Chưa quan sát | Chưa xác định | BOM, conversion, lot |
| RM-A cost | 12.000.000 VND | Chưa quan sát | Chưa xác định | Quantity và giá/100 KG |
| MACH quantity | 5 H | Chưa quan sát | Chưa xác định | Standard value và formula |
| MACH cost | 1.500.000 VND | Chưa quan sát | Chưa xác định | CC/activity/rate |
| Total | 19.003.000 VND | Chưa quan sát | Chưa xác định | Tổng các dòng cùng phạm vi |

Không điền expected vào observed để làm bảng “khớp”. Khi không có quyền hoặc không có hệ thống, kết luận đúng là đã tính được expected và còn thiếu bằng chứng quan sát.

### 9.4. Lưu estimate không đồng nghĩa cập nhật standard price

Marking standard cost estimate cập nhật future price; release cập nhật standard price theo quy trình price update. SAP phân biệt tác động và điều kiện của hai bước này. Nguồn: [SAP Help – Price Update](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/8696d7531a4d414de10000000a174cb4.html).

Release có thể thay đổi giá trị tồn kho và làm giá chuẩn mới có hiệu lực cho valuation của material movements. Đây là thay đổi nghiệp vụ, cần kết quả đã kiểm chứng và quy trình áp dụng của doanh nghiệp. Nguồn: [SAP Help – Releasing Standard Cost Estimates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/48b24fbadbee4e0b9dae0e2b72762e68/9d96d7531a4d414de10000000a174cb4.html).

Trong bài, điểm dừng là hồ sơ đối chiếu cost estimate. Không dùng release như một bước “thử xem có đúng không”. Nếu muốn nối sang actual order cost, cần một tập chứng từ phát sinh riêng; bảng planned hiện tại không chứng minh đã xuất vật tư, xác nhận hoạt động hay phân bổ overhead thực tế.

## 10. Thực hành độc lập: tự dựng cầu nối lượng–giá

### 10.1. Đề bài và dữ kiện

Ca này dùng FG-PC02, **độc lập với FG-PC01**. Không mang giá, rate, overhead base hay setup của ca trước sang ca này.

Một cost analyst cần đối chiếu chi phí dự kiến của FG-PC02 tại plant P200. Chưa có kết quả SAP thực tế; hãy lập expected và chỉ ra các bằng chứng cần thu khi truy cập hệ thống học tập.

| Tham số | Dữ kiện giả định |
|---|---|
| Thành phẩm/plant | FG-PC02/P200 |
| Base UoM thành phẩm | EA |
| Costing lot ban đầu | 50 EA |
| Quantity structure date | 01/02/2027 |
| Valuation date | 01/02/2027 |
| Phạm vi tiền tệ | VND, một phạm vi định giá |
| Phương án được chọn | PV02, BOM alternative 02, routing RT-PC02/counter 01 |
| Điều kiện hiệu lực | Cấu trúc và giá hợp lệ; cùng phương án áp dụng cho lot 50 và 100 EA |
| Yếu tố loại trừ | Không scrap, không fixed BOM quantity, không additive cost, không ngoại tệ, không chuyển giá từ estimate khác |
| Phạm vi tổng | Chi phí sản xuất dự kiến; không thêm chi phí bán hàng/quản lý |

BOM base quantity là **5 EA**.

| Thành phần | Lượng trên BOM cho 5 EA | Giá nguồn và strategy |
|---|---:|---|
| RM-X | 15 KG | Planned price 1 hợp lệ: 2.000.000 VND/100 KG; current standard price: 1.800.000 VND/100 KG |
| RM-Y | 5 EA | Không có planned price phù hợp; current standard price: 8.000 VND/EA |

Strategy giả định lấy planned price 1 hợp lệ trước, sau đó current standard price. Không cần quy đổi UoM vật tư trong ca này.

Routing đã chọn có operation relevant to costing, work center WC-PC02 liên kết cost center CC-PC02. Công thức và rate được cung cấp đầy đủ:

| Activity | Lượng/công thức | Rate |
|---|---|---:|
| MACH | 0,40 H × costing lot / 5 EA | 200.000 VND/H |
| LAB | 0,75 H × costing lot / 5 EA | 120.000 VND/H |
| SET | 1 H cho một costing lot, giữ nguyên với cả lot 50 và 100 EA | 180.000 VND/H |

Efficiency và splits không điều chỉnh các lượng trên. Mọi rate có price unit 1 H và phù hợp với bối cảnh định giá của ca.

Quy tắc overhead:

- Overhead vật tư: 3% trên **chi phí RM-X**, không gồm RM-Y.
- Overhead sản xuất: 10% trên **MACH + LAB**, không gồm SET.
- Hai overhead không áp chồng lên nhau.

Nhiệm vụ:

1. Lập bảng lượng, giá chuẩn hóa, chi phí vật tư, activity và overhead cho lot 50 EA; xác định tổng và chi phí một EA.
2. Tính lại cho lot 100 EA, giữ nguyên phương án và các giả định; giải thích biến động đơn giá.
3. Một bảng tính của đồng nghiệp cho lot 50 có tổng 5.231.000 VND, dùng RM-X ở mức 18.000 VND/KG. Xác định lý do không khớp với expected; tính cả tác động trực tiếp và overhead.
4. Điền cấu trúc hồ sơ đối chiếu với observed để trống; nêu bằng chứng nào có thể xác nhận hoặc bác bỏ giả thuyết về nguồn giá RM-X.

Không xem phần tự đối chiếu trước khi dựng bảng lượng–giá.

### 10.2. Mẫu làm bài

| Dòng | Lượng cho lot | UoM | Giá quy về một đơn vị | Chi phí expected | Bằng chứng cần lấy |
|---|---:|---|---:|---:|---|
| RM-X | | | | | BOM/base quantity, nguồn giá và price unit |
| RM-Y | | | | | BOM và valuation source |
| MACH | | | | | Operation, formula, activity type/rate |
| LAB | | | | | Operation, formula, activity type/rate |
| SET | | | | | Công thức theo lô và rate |
| OH vật tư | Base: | VND | 3% | | Base chứa RM-X |
| OH sản xuất | Base: | VND | 10% | | Base chứa MACH và LAB |
| Tổng | | VND | | | Cùng cost view và phạm vi |

Để kết luận, người học cần một đoạn giải thích nguồn biến động, không chỉ một con số tổng. Nếu đang làm ngoài hệ thống, ghi “expected theo dữ kiện giả định, observed chưa có”.

### 10.3. Tự đối chiếu — lot 50 EA

Hệ số BOM = 50 / 5 = 10.

| Dòng | Lượng | Giá dùng | Chi phí expected |
|---|---:|---:|---:|
| RM-X | 150 KG | 2.000.000 / 100 = 20.000 VND/KG | 3.000.000 |
| RM-Y | 50 EA | 8.000 VND/EA | 400.000 |
| **Vật tư** | | | **3.400.000** |
| MACH | 0,40 × 50 / 5 = 4 H | 200.000 VND/H | 800.000 |
| LAB | 0,75 × 50 / 5 = 7,5 H | 120.000 VND/H | 900.000 |
| SET | 1 H | 180.000 VND/H | 180.000 |
| **Hoạt động** | | | **1.880.000** |
| OH vật tư | Base 3.000.000 | 3% | 90.000 |
| OH sản xuất | Base 1.700.000 | 10% | 170.000 |
| **Overhead** | | | **260.000** |
| **Tổng lot 50 EA** | | | **5.540.000 VND** |

Chi phí một EA = 5.540.000 / 50 = **110.800 VND/EA**.

RM-X dùng planned price 1 vì nguồn này thỏa strategy của ca; current standard price thấp hơn không làm nó được ưu tiên.

### 10.4. Tự đối chiếu — lot 100 EA

| Khoản | Lot 50 EA | Lot 100 EA |
|---|---:|---:|
| RM-X | 3.000.000 | 6.000.000 |
| RM-Y | 400.000 | 800.000 |
| MACH | 800.000 | 1.600.000 |
| LAB | 900.000 | 1.800.000 |
| SET | 180.000 | 180.000 |
| OH vật tư | 90.000 | 180.000 |
| OH sản xuất | 170.000 | 340.000 |
| **Tổng** | **5.540.000** | **10.900.000** |
| **Chi phí/EA** | **110.800** | **109.000** |

Chi phí setup trên một EA giảm từ 3.600 xuống 1.800. Vì overhead ca này không lấy SET làm base, không có tác động overhead bổ sung từ việc phân bổ setup. Mức giảm đơn giá 1.800 VND/EA được giải thích hết bởi yếu tố setup theo lô.

### 10.5. Tự đối chiếu — bảng tính 5.231.000 VND

Dùng RM-X 18.000 thay vì 20.000 VND/KG làm chi phí nguyên liệu giảm:

~~~text
150 KG × (18.000 − 20.000) = −300.000 VND
~~~

Overhead vật tư cũng giảm theo base:

~~~text
−300.000 × 3% = −9.000 VND

Tổng chênh lệch = −309.000 VND
5.540.000 − 309.000 = 5.231.000 VND
~~~

Bảng tính đó nhất quán số học với nguồn current standard price nhưng không theo strategy đã cho. Trong phạm vi đề bài, cần sửa nguồn giá của bảng tính về planned price 1. Trong hệ thống thật, chưa được kết luận bảng tính sai hay SAP sai nếu chưa xác minh strategy, hiệu lực giá và nguồn giá thực tế trên estimate.

Bằng chứng cần lấy để kiểm tra giả thuyết:

- Valuation variant và sequence có hiệu lực cho estimate/P200.
- Planned price 1 của RM-X, ngày hiệu lực, currency, UoM và price unit.
- Giá và nguồn giá thực sự được ghi nhận trên costing item.
- Quantity structure date, valuation date, costing lot và cost view.
- Thông tin về dữ liệu chuyển dùng nếu estimate không lấy giá mới như người kiểm tra giả định.

Không cần sửa BOM để xử lý một sai lệch chỉ xuất phát từ nguồn giá.

## 11. Khoanh vùng sai lệch theo dấu vết

Bảng dưới đây là hướng dẫn điều tra đề xuất. Mỗi dấu hiệu chỉ mở ra giả thuyết, không tự chứng minh nguyên nhân.

| Dấu hiệu quan sát | Giả thuyết cần kiểm tra trước | Bằng chứng để phân biệt |
|---|---|---|
| Không có một thành phần trong itemization | Chọn BOM khác, item chưa có hiệu lực, không costing-relevant hoặc cách bung cấu trúc khác | ID BOM thực tế, item status/validity, dữ liệu cấu trúc |
| Chi phí vật tư lệch khoảng 10/100/1.000 lần | Nhầm BOM base quantity, UoM hoặc price unit | Cầu nối lượng và phép chuẩn hóa giá |
| Lượng đúng nhưng giá trị vật tư khác | Strategy, giá nguồn, validity, currency hoặc dữ liệu chuyển dùng | Source price trên item cùng tham số valuation |
| Giờ activity bằng 0 hoặc không xuất hiện | Sai routing, operation bị loại, formula/standard value không tạo lượng | Routing selected, control/costing relevance, formula và input |
| Giờ đúng nhưng activity cost khác | Cost center/activity type, kỳ hoặc price strategy/rate khác | Rate và khóa tổ chức/kế hoạch thực sự dùng |
| Overhead lệch nhưng rate giống nhau | Base, origin, cost view hoặc điều kiện áp dụng khác | Các dòng/cost element trong base |
| Tổng đúng, cost component khác | Mapping hoặc cost view khác | Cost element/origin/component và view đang đọc |
| Lot tăng nhưng đơn giá không giảm như kỳ vọng | Setup có cách tính khác, đổi phương án hoặc chỉ đổi display base | Lot dùng để tính, công thức, cấu trúc và cách hiển thị |
| Material master đã sửa nhưng estimate đang xem không đổi | Đang xem kết quả đã lưu trước đó hoặc dữ liệu được chuyển/tham chiếu | Thời điểm tạo, nguồn estimate và tham số tính |
| Estimate đúng nhưng standard price khác | Chưa cập nhật giá hoặc đang so khác kỳ/phạm vi | Trạng thái và lịch sử price update phù hợp |

### 11.1. Khi hệ thống báo không tìm được giá

Phân loại đối tượng trước:

~~~text
Không có giá cho vật tư?
→ kiểm tra strategy vật tư, dữ liệu giá và ngày/đơn vị/bối cảnh

Không có giá cho hoạt động?
→ kiểm tra cost center/activity type, kỳ, strategy và dữ liệu rate

Có giá nhưng một dòng không được tính?
→ quay lại cấu trúc, relevance và công thức lượng
~~~

SAP có tài liệu FAQ riêng cho các lỗi không xác định được material price hoặc activity price; các nguyên nhân phụ thuộc đối tượng và cấu hình. Không dùng chung một cách xử lý “nhập giá chuẩn bất kỳ” cho mọi lỗi. Nguồn: [SAP Help – Material Cost Estimates: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/cc8739dc617e4a799437935883c1f838.html?q=manage+material+valuation).

Giá bằng không cũng cần điều tra riêng. Một dòng 0 không mặc nhiên chứng minh không tìm thấy giá, và không mặc nhiên được phép bỏ qua. Hãy kiểm tra quantity, nguồn giá, quy tắc định giá và thông báo liên quan của chính dòng đó.

### 11.2. So sánh hai estimate theo một cầu nối chung

Một cách lập báo cáo biến động hữu ích là tách:

1. **Thay đổi cấu trúc:** thành phần hoặc operation được thêm/bớt, phương án sản xuất thay đổi.
2. **Thay đổi lượng trong cùng cấu trúc:** standard quantity, conversion, scrap, formula hoặc lot.
3. **Thay đổi giá:** giá vật tư hoặc activity rate.
4. **Thay đổi overhead:** base hoặc rate.
5. **Thay đổi cách nhìn:** currency, cost view hoặc cách phân loại.

Thứ tự này giúp tránh giải thích một thay đổi phương án hoàn toàn bằng “giá mua tăng”.

Nếu quantity và price cùng thay đổi ở một dòng, có thể dùng cầu nối số học tự chọn sau, với Q và P đã chuẩn hóa cùng đơn vị:

~~~text
Chi phí cũ = Q0 × P0
Ảnh hưởng lượng tại giá cũ = (Q1 − Q0) × P0
Ảnh hưởng giá tại lượng mới = Q1 × (P1 − P0)
Chi phí mới = Chi phí cũ + ảnh hưởng lượng + ảnh hưởng giá
~~~

Ví dụ độc lập: 100 KG × 20.000 thành 110 KG × 22.000.

~~~text
Cũ: 2.000.000
Lượng: 10 × 20.000 = 200.000
Giá: 110 × 2.000 = 220.000
Mới: 2.420.000 VND
~~~

Đây là cách phân rã phục vụ giải thích, không phải tên một variance category được khẳng định do SAP tạo. Nếu đổi thứ tự phân rã, phần giao thoa được phân cho nhánh khác; cần nhất quán phương pháp khi so báo cáo. Overhead phát sinh từ base thay đổi phải được nối tiếp sau khi đã giải thích dòng trực tiếp.

### 11.3. Phân công xử lý dựa trên nguồn sai lệch

| Nguồn vấn đề đã có bằng chứng | Nhóm thường cần phối hợp | Đầu ra cần bàn giao |
|---|---|---|
| BOM, routing, phương án và ngày hiệu lực | PP/chủ dữ liệu kỹ thuật | Cấu trúc mong muốn và ID/hiệu lực đã xác nhận |
| UoM, dữ liệu material hoặc nguồn mua | MM/chủ dữ liệu vật tư, Purchasing | Conversion hoặc dữ liệu giá có nguồn và hiệu lực rõ |
| Work center-cost center-activity rate | PP và CO | Khóa liên kết, công thức, lượng và rate phù hợp |
| Costing variant, valuation, overhead/component | CO Product Cost Planning | Quy tắc áp dụng và dòng kết quả chịu tác động |
| Price update và tác động tồn kho | CO, FI/MM theo tổ chức | Kết quả đã đối chiếu, phạm vi và bằng chứng cập nhật |

Đây là cách phân công tham khảo; trách nhiệm thực tế tùy tổ chức. Hồ sơ bàn giao nên có một ví dụ dòng sai, expected, observed và nguồn bằng chứng. Tránh bàn giao chỉ bằng nhận xét “giá thành có vẻ cao”.

## 12. Kết quả cần đạt sau bài học

Người học hoàn thành bài khi có thể xây dựng một chuỗi giải thích liên tục:

~~~text
Đúng material/plant và tham số
→ đúng cấu trúc theo ngày và lot
→ đúng lượng BOM và activity
→ đúng nguồn giá, đơn vị và price unit
→ đúng base/rate overhead
→ đúng tổng và cost component trong cùng phạm vi
→ biết estimate đã dừng ở bước nào của quá trình cập nhật giá
~~~

Một bản đối chiếu dùng được cần có:

- Khóa nhận diện estimate và cấu trúc đã được chọn.
- Ít nhất một vật tư được truy đến BOM, lượng quy đổi và nguồn giá.
- Ít nhất một hoạt động được truy đến operation, formula, cost center/activity type và rate.
- Giải thích base overhead cùng phép cộng về tổng.
- Expected tách khỏi observed và các khoảng trống bằng chứng được ghi rõ.
- Kết luận cụ thể về sai lệch, nguồn cần kiểm tra và phạm vi tác động.

Với ca FG-PC01, mốc tính tay là **19.003.000 VND cho 100 EA**, tương ứng **190.030 VND/EA**. Với ca thực hành FG-PC02, mốc tính tay là **5.540.000 VND cho 50 EA**, tương ứng **110.800 VND/EA**. Hai ca độc lập và đều chỉ là dữ kiện giả định. Khả năng truy nguồn từng dòng và giải thích được biến động mới là kết quả học tập cần mang sang công việc cấu hình, kiểm chứng và xử lý sai lệch giữa các phân hệ.
