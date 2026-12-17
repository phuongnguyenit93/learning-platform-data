# Mã công ty, chi nhánh, nhà máy, kho và địa điểm trong thiết kế cấu trúc tổ chức ERP

## 1. Vai trò của cấu trúc tổ chức trong ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Một nền tảng ERP chỉ có thể phản ánh đúng hoạt động khi cấu trúc tổ chức được thiết kế chính xác: giao dịch thuộc pháp nhân nào, hạch toán vào sổ nào, phát sinh tại nhà máy/kho nào, do chi nhánh nào quản lý và người dùng được phép thao tác ở đâu.

Các khái niệm **công ty, pháp nhân, mã công ty, chi nhánh, nhà máy, kho và địa điểm** thường bị dùng thay thế cho nhau trong trao đổi dự án. Tuy nhiên, chúng đại diện cho những câu hỏi khác nhau:

- **Ai là chủ thể pháp lý chịu trách nhiệm?**
- **Đơn vị nào ghi nhận kế toán và lập báo cáo tài chính?**
- **Hoạt động kinh doanh hoặc vận hành diễn ra ở đâu?**
- **Hàng hóa được quản lý tại kho/vị trí nào?**
- **Đơn vị nào chịu trách nhiệm mua, bán, sản xuất, vận chuyển hoặc cung cấp dịch vụ?**
- **Người dùng được cấp quyền theo phạm vi tổ chức nào?**

Nếu mô hình hóa sai, ERP có thể ghi nhận giao dịch vào sai pháp nhân, tính tồn kho sai, tạo giao dịch liên công ty không đúng, áp dụng nhầm thuế hoặc cho người dùng xem dữ liệu ngoài phạm vi. Những sai lệch này thường lan sang kế toán, mua hàng, bán hàng, kho, sản xuất, báo cáo hợp nhất, phân quyền và migration.

Sau bài học, người học có thể:

1. Phân biệt nhóm đơn vị pháp lý, đơn vị kế toán, đơn vị vận hành, đơn vị logistics và địa điểm vật lý.
2. Thiết kế hệ mã ổn định cho company/legal entity, branch, plant, warehouse, storage location và site.
3. Mô hình hóa quan hệ giữa các đơn vị mà không ép mọi thứ vào một cây phân cấp duy nhất.
4. Xác định owner, thuộc tính, ngày hiệu lực, quy tắc tạo/sửa/đóng và phạm vi phân quyền.
5. Xây bảng mapping từ hiện trạng sang ERP, xử lý giao dịch đang mở và đối soát dữ liệu tổ chức.
6. Chuyển mô hình thành cấu hình, master data, test case, cutover và tiêu chí nghiệm thu.

**Phạm vi:** bài tập trung vào cấu trúc tổ chức phục vụ tài chính, mua hàng, bán hàng, kho và sản xuất. Tên gọi và quan hệ kỹ thuật của từng đối tượng có thể khác giữa các sản phẩm ERP, edition và phiên bản; phải xác minh trên giải pháp được chọn. Bài không đưa ra kết luận pháp lý về việc một địa điểm có phải đăng ký thành chi nhánh, cơ sở thường trú hay đơn vị thuế hay không. Những nội dung đó cần pháp chế, thuế và chủ sở hữu pháp nhân xác nhận theo nguồn áp dụng.

## 2. Phân biệt các lớp cấu trúc

### 2.1. Nhóm pháp lý và kế toán

**Tập đoàn (Group)** là phạm vi quản trị chung của nhiều pháp nhân hoặc đơn vị. Tập đoàn có thể có chính sách, báo cáo hợp nhất, chuẩn dữ liệu và cơ chế quản trị toàn cầu.

**Pháp nhân (Legal Entity)** là chủ thể pháp lý được thành lập/đăng ký theo quy định áp dụng và có quyền/nghĩa vụ pháp lý riêng. Pháp nhân có thể ký hợp đồng, sở hữu tài sản, phát hành hóa đơn, chịu nghĩa vụ thuế hoặc lập báo cáo theo phạm vi được xác định.

**Mã công ty/Company Code hoặc Accounting Entity** là đối tượng trong ERP dùng để tổ chức ghi nhận và báo cáo kế toán theo thiết kế của sản phẩm. Trong nhiều triển khai, company code thường được ánh xạ gần với một pháp nhân hoặc đơn vị kế toán; tuy nhiên, **không mặc định mọi sản phẩm đều có quan hệ một-một**. Phải kiểm tra mô hình ledger, sổ phụ, yêu cầu báo cáo và cách nhà cung cấp định nghĩa đối tượng.

### 2.2. Nhóm đơn vị vận hành và logistics

**Chi nhánh (Branch)** có thể là đơn vị được đăng ký pháp lý, một địa điểm kinh doanh, văn phòng vùng hoặc đơn vị tổ chức nội bộ. Cần xác định rõ đang nói về **chi nhánh pháp lý** hay **chi nhánh vận hành**. Hai khái niệm có thể liên quan nhưng không tự động đồng nhất.

**Nhà máy (Plant)** là đơn vị tổ chức phục vụ sản xuất, cung ứng, lập kế hoạch vật tư, nhận hàng, xuất hàng hoặc vận hành logistics tùy sản phẩm. Plant thường có vai trò trong quản lý vật tư và chuỗi cung ứng, nhưng không nhất thiết là pháp nhân hoặc địa điểm đăng ký.

**Kho (Warehouse)** là đơn vị quản lý hàng hóa trong một mô hình logistics. Kho có thể đại diện một cơ sở vật lý hoặc một kho logic. Một warehouse có thể quản lý nhiều khu/vùng/vị trí; một cơ sở có thể có nhiều kho theo chức năng hoặc quyền sở hữu.

**Storage Location / Subinventory / Stockroom** là cấp phân vùng tồn kho nằm dưới hoặc liên kết với plant/warehouse theo mô hình sản phẩm. Đây không nhất thiết là một kho độc lập về mặt pháp lý hoặc địa điểm.

**Địa điểm (Site/Location)** là thông tin nơi chốn như địa chỉ văn phòng, nhà máy, kho, cửa hàng hoặc điểm giao nhận. Một địa điểm vật lý có thể chứa nhiều đơn vị tổ chức logic; một đơn vị tổ chức cũng có thể chuyển địa chỉ theo thời gian.

### 2.3. Các đơn vị chức năng không phải địa điểm

Một số đối tượng khác cần phân biệt:

- **Sales Organization / Sales Office / Sales Group:** tổ chức và trách nhiệm bán hàng.
- **Purchasing Organization / Purchasing Group:** tổ chức mua hàng và nhóm phụ trách mua.
- **Business Unit:** phạm vi quản trị sản phẩm/dịch vụ hoặc kết quả kinh doanh.
- **Cost Center:** nơi tập hợp và kiểm soát chi phí.
- **Profit Center:** đơn vị chịu trách nhiệm kết quả lợi nhuận theo thiết kế quản trị.
- **Segment / Financial Dimension:** chiều phân tích báo cáo.
- **Ledger / Accounting Book:** sổ kế toán hoặc cơ sở ghi nhận theo mô hình tài chính.

Những đối tượng này có thể được liên kết với company code, plant, branch hoặc người dùng nhưng không nên biến chúng thành mã địa điểm. Ví dụ một sales organization có thể bán hàng từ nhiều kho; cost center có thể phân bổ cho nhiều địa điểm; profit center có thể phản ánh một dòng kinh doanh xuyên nhiều nhà máy.

### 2.4. Bảng phân biệt nhanh

| Đối tượng | Câu hỏi chính | Dữ liệu/kiểm soát thường gắn với |
|---|---|---|
| Group | Doanh nghiệp/tập đoàn nào quản trị? | Chính sách chung, hợp nhất, governance. |
| Legal Entity | Chủ thể pháp lý nào chịu trách nhiệm? | Đăng ký pháp lý, hợp đồng, thuế, báo cáo. |
| Company Code / Accounting Entity | Giao dịch ghi sổ vào đơn vị kế toán nào? | Ledger, currency, kỳ, tài khoản, báo cáo. |
| Branch | Đơn vị chi nhánh nào hoạt động/được đăng ký? | Phạm vi quản lý, đăng ký địa phương, báo cáo nếu áp dụng. |
| Plant | Đơn vị vận hành/sản xuất/cung ứng nào xử lý? | MRP, sản xuất, nhận/xuất hàng, định giá hoặc logistics. |
| Warehouse | Hàng được quản lý trong kho nào? | Tồn kho, tác vụ kho, kiểm kê, xuất/nhập. |
| Storage Location | Hàng thuộc phân vùng tồn kho nào? | Tồn theo khu, trạng thái hoặc loại hàng. |
| Site/Location | Hoạt động diễn ra tại địa chỉ nào? | Địa chỉ, timezone, giao nhận, an toàn, điều kiện vận hành. |

## 3. Không ép toàn bộ cấu trúc vào một cây phân cấp

Sơ đồ tổ chức có thể trông như một cây, nhưng quan hệ nghiệp vụ thực tế thường là **nhiều-nhiều**. Một pháp nhân có nhiều plant; một plant có nhiều warehouse; một kho có thể phục vụ nhiều đơn vị bán hàng; một địa điểm có thể chứa nhiều đơn vị vận hành; một đơn vị mua hàng có thể phục vụ nhiều company code.

~~~mermaid
flowchart TB
    G["Group / Tập đoàn"]
    G --> LE1["Legal Entity A"]
    G --> LE2["Legal Entity B"]
    LE1 --> CC1["Company Code A1"]
    LE2 --> CC2["Company Code B1"]
    CC1 --> P1["Plant P01"]
    CC1 --> P2["Plant P02"]
    CC2 --> P3["Plant P03"]
    P1 --> W1["Warehouse WH01"]
    P1 --> W2["Warehouse WH02"]
    P2 --> W3["Warehouse WH03"]
    P3 --> W4["Warehouse WH04"]
    W1 --> S1["Storage Location / Zone"]
    W1 --> S2["Storage Location / Zone"]
    L1["Physical Site: Địa điểm X"] -. "đặt tại" .-> P1
    L1 -. "đặt tại" .-> W1
~~~

Sơ đồ là ví dụ đơn giản để hình dung; cấu trúc và cardinality phải căn cứ mô hình ERP được chọn. Đặc biệt, **địa điểm vật lý không phải cấp cha bắt buộc** của mọi plant/warehouse trong dữ liệu. Nên lưu quan hệ **located_at** hoặc địa chỉ tham chiếu riêng để phản ánh đúng thực tế.

### 3.1. Mô hình quan hệ cần thiết kế

| Quan hệ | Ví dụ | Câu hỏi cần xác nhận |
|---|---|---|
| Group → Legal Entity | Tập đoàn sở hữu/kiểm soát pháp nhân A và B. | Phạm vi hợp nhất và hiệu lực quan hệ? |
| Legal Entity → Company Code | Pháp nhân A ánh xạ mã kế toán A1. | Một pháp nhân có bao nhiêu đơn vị kế toán/sổ? |
| Company Code → Plant | A1 vận hành plant P01, P02. | Plant có thuộc đúng company code theo giới hạn sản phẩm? |
| Plant → Warehouse | P01 dùng WH01 và WH02. | Kho có được gán nhiều plant hay ngược lại? |
| Warehouse → Storage Location/Bin | WH01 có khu hàng đạt, hàng chờ QC và vị trí kệ. | Cấp quản lý tồn và tác vụ thực tế nằm ở đâu? |
| Branch → Legal Entity | Chi nhánh vận hành thuộc pháp nhân A. | Chi nhánh có đăng ký pháp lý riêng hay chỉ là đơn vị nội bộ? |
| Site → Organization Unit | Plant P01 và WH01 cùng ở một cơ sở. | Địa chỉ, timezone và thời gian hiệu lực của địa điểm? |
| Purchasing Org → Company Code/Plant | Một tổ chức mua phục vụ nhiều đơn vị. | Quan hệ mua tập trung hay mua theo pháp nhân? |
| Sales Org → Company Code/Plant | Một tổ chức bán hàng giao từ nhiều plant. | Ai chịu trách nhiệm hợp đồng, giao hàng và doanh thu? |

### 3.2. Phân biệt cấu trúc pháp lý với cấu trúc quản trị

Một **branch** trong sơ đồ nhân sự có thể không phải chi nhánh được đăng ký theo pháp luật. Một **plant** có thể là cơ sở thuê ngoài hoặc địa điểm logistics. Một **warehouse** có thể là kho của bên thứ ba mà doanh nghiệp chỉ quản lý hàng gửi giữ. Vì vậy, cần có thuộc tính phân loại và quan hệ với pháp nhân thay vì suy ra nghĩa vụ pháp lý từ tên đối tượng.

## 4. Xác định ranh giới pháp nhân và company code

### 4.1. Câu hỏi thiết kế cho mỗi pháp nhân

Với từng pháp nhân, thu thập:

- Tên pháp lý, mã đăng ký, quốc gia/jurisdiction, địa chỉ đăng ký và trạng thái hoạt động.
- Chủ sở hữu/đơn vị kiểm soát trong tập đoàn và quan hệ hợp nhất.
- Nghĩa vụ kế toán, thuế, báo cáo, kiểm toán và lưu trữ được chuyên gia xác nhận.
- Đồng tiền chức năng/đồng tiền báo cáo, lịch tài chính, kỳ và ledger theo mô hình ERP.
- Tài khoản ngân hàng, điều khoản thanh toán và quy trình ký duyệt thuộc phạm vi nào.
- Hợp đồng, khách hàng, nhà cung cấp, nhân viên, kho, tài sản và giao dịch nào thuộc pháp nhân.
- Giao dịch liên công ty và cơ chế đối soát với pháp nhân khác.

### 4.2. Khi nào cần company code riêng?

Đây là quyết định thiết kế tài chính, không nên dựa vào số lượng văn phòng hoặc số lượng kho. Các yếu tố thường cần đánh giá:

1. Có một chủ thể pháp lý/bộ báo cáo riêng cần ghi sổ và lập báo cáo độc lập không?
2. Có yêu cầu tách sổ, kỳ, đồng tiền, thuế, tài khoản ngân hàng hoặc kiểm toán không?
3. Có giao dịch liên công ty, tài sản, công nợ hoặc hợp đồng phải phân định rõ không?
4. Sản phẩm ERP tổ chức ledger/company code như thế nào và có đáp ứng báo cáo hợp nhất không?
5. Việc dùng chung company code có làm mất khả năng kiểm soát hoặc tạo báo cáo sai phạm vi không?

Nếu một pháp nhân có nhiều chi nhánh hoặc nhiều kho, điều đó **không tự động** có nghĩa cần một company code cho mỗi chi nhánh/kho. Có thể dùng các chiều branch, profit center, cost center, plant hoặc location để quản lý vận hành nếu mô hình tài chính và quy định áp dụng cho phép.

Ngược lại, không nên gộp hai pháp nhân độc lập vào một company code chỉ để giảm số cấu hình nếu điều đó làm sai chủ thể ghi nhận, báo cáo, thuế hoặc quyền sở hữu giao dịch.

### 4.3. Company code và ledger

Một company code có thể ghi nhận vào một hoặc nhiều ledger/book theo cách thiết kế sản phẩm, ví dụ ledger chính và ledger phục vụ yêu cầu báo cáo khác. Cần xác định:

- Ledger nào là nguồn báo cáo chính và ledger nào phục vụ mục đích bổ sung.
- Accounting principle/chuẩn ghi nhận nào áp dụng và ai phê duyệt.
- Đồng tiền công ty, đồng tiền giao dịch và đồng tiền báo cáo.
- Quy tắc đánh giá tỷ giá, kỳ, bút toán điều chỉnh và consolidation.
- Cách giữ quan hệ giữa chứng từ nguồn và bút toán trên từng ledger.

Không tự tạo company code để giải quyết mọi khác biệt về chuẩn kế toán nếu ERP có mô hình ledger hoặc reporting book phù hợp; cũng không ép nhiều chủ thể pháp lý vào một ledger nếu không đáp ứng nghĩa vụ của họ.

## 5. Thiết kế mã tổ chức ổn định

Mã tổ chức là khóa được dùng trong giao dịch, tích hợp, phân quyền, báo cáo và migration. Đổi mã tùy tiện có thể làm hỏng mapping, liên kết lịch sử, giao diện đối tác và truy vấn báo cáo.

### 5.1. Nguyên tắc đặt mã

- **Duy nhất trong phạm vi đã định:** nêu rõ unique toàn tập đoàn, theo quốc gia hay theo loại đối tượng.
- **Ổn định theo thời gian:** không mã hóa địa chỉ, tên giám đốc, số điện thoại hoặc thông tin dễ thay đổi.
- **Ngắn và có quy ước:** dễ đọc, không chứa ký tự gây lỗi trong API/file, có quy tắc hoa/thường.
- **Không tái sử dụng:** đơn vị đóng hoặc sáp nhập vẫn giữ mã lịch sử; mã không được gán cho đơn vị mới.
- **Tách mã nội bộ và mã pháp lý:** mã ERP không thay thế số đăng ký doanh nghiệp, mã số thuế hoặc mã địa điểm theo cơ quan quản lý.
- **Có owner và quy trình cấp mã:** tránh tạo trùng từ nhiều phòng ban hoặc hệ thống.
- **Không suy ra thuộc tính từ prefix nếu chưa có quy tắc:** prefix chỉ giúp nhận diện, không thay thế trường country/entity/type.

### 5.2. Ví dụ quy ước mã

| Loại | Mã ví dụ | Ghi chú |
|---|---|---|
| Group | **GRP01** | Mã phạm vi tập đoàn. |
| Legal Entity | **LE-VN01** | Pháp nhân tại quốc gia VN theo danh mục nội bộ. |
| Company Code | **AP01** | Mã kế toán trong ERP. |
| Branch | **BR-HCM01** | Chi nhánh/đơn vị vận hành; cần trường loại pháp lý riêng. |
| Plant | **PL-HCM** | Nhà máy/đơn vị vận hành. |
| Warehouse | **WH-HCM01** | Kho. |
| Storage Location | **SL-QC** | Phân vùng tồn kho trong phạm vi cha. |
| Site | **SITE-HCM01** | Địa điểm vật lý. |
| Cost Center | **CC-OPS-010** | Đơn vị tập hợp chi phí. |
| Profit Center | **PC-RETAIL** | Đơn vị phân tích lợi nhuận. |

Mã chỉ là ví dụ, không bắt buộc dùng cấu trúc này. Nếu một warehouse code chỉ duy nhất trong plant chứ không duy nhất toàn hệ thống, khóa đầy đủ có thể là **warehouse_id + bin_code**; phải thống nhất với giao diện và báo cáo.

### 5.3. Không nhúng quá nhiều ý nghĩa vào mã

Ví dụ mã **VN-HCM-2027-WH01** có thể trông hữu ích nhưng sẽ trở nên sai khi kho chuyển địa chỉ, đổi quốc gia quản lý, tái tổ chức hoặc năm tạo mã không còn ý nghĩa. Tốt hơn nên dùng mã ổn định như **WH001**, còn country, city, site, owner và ngày hiệu lực là thuộc tính riêng.

### 5.4. Thuộc tính tối thiểu của một organizational master

| Thuộc tính | Mục đích |
|---|---|
| Organization ID | Khóa kỹ thuật/kinh doanh ổn định. |
| Organization Type | Legal Entity, Company Code, Branch, Plant, Warehouse, Site… |
| Name / Local Name | Tên hiển thị đa ngôn ngữ nếu cần. |
| Parent/Relationship IDs | Quan hệ pháp nhân, tổ chức, địa điểm và đơn vị kế toán. |
| Country / Region | Phạm vi quốc gia và địa bàn. |
| Address / Timezone | Địa chỉ và múi giờ có hiệu lực. |
| Status | Draft, active, blocked, closing, retired… theo mô hình. |
| Valid From / Valid To | Thời gian có hiệu lực của quan hệ/đơn vị. |
| Owner / Approver | Chủ sở hữu dữ liệu và người phê duyệt. |
| External Registration IDs | Mã đăng ký pháp lý/thuế hoặc mã bên ngoài theo phạm vi. |
| Currency / Calendar / Ledger | Thuộc tính tài chính nếu áp dụng cho loại đơn vị. |
| Source / Change Reference | Nguồn yêu cầu, ticket, quyết định và lịch sử thay đổi. |

## 6. Mô hình chi nhánh (Branch)

### 6.1. Xác định branch là gì trong dự án

Trước khi tạo mã branch, hỏi:

- Đây là **chi nhánh đăng ký pháp lý** hay chỉ là văn phòng/đơn vị kinh doanh nội bộ?
- Chi nhánh thuộc pháp nhân nào? Có mã đăng ký, mã thuế hoặc nghĩa vụ báo cáo riêng được xác nhận không?
- Chi nhánh có được ký hợp đồng, xuất hóa đơn, thu tiền, tuyển dụng hoặc quản lý tài sản không?
- Chi nhánh có cần tài khoản ngân hàng, kho, sales office hoặc cost center riêng không?
- Có hoạt động xuyên địa bàn hoặc nhiều pháp nhân tại cùng một địa chỉ không?

Nếu chi nhánh chỉ là cấu trúc quản lý, có thể được mô hình hóa bằng business unit, sales office, cost center hoặc location tùy mục đích. Không tạo legal branch chỉ vì người dùng quen gọi văn phòng là “chi nhánh”.

### 6.2. Thuộc tính branch

- Branch ID, tên chính thức/tên hiển thị, loại branch (legal/operational/administrative).
- Legal Entity cha và company code liên quan nếu có.
- Địa chỉ, địa bàn, timezone, thông tin liên hệ và ngày hiệu lực.
- Vai trò: bán hàng, dịch vụ, thu mua, quản lý nhân sự, giao nhận hoặc hỗ trợ.
- Mã đăng ký/mã thuế bên ngoài nếu được xác nhận áp dụng.
- Cost center/profit center hoặc đơn vị quản lý liên quan.
- Người quản lý, người duyệt, nhóm người dùng và phạm vi quyền.
- Trạng thái hoạt động, ngày mở/đóng và lý do.

### 6.3. Một pháp nhân, nhiều branch

Ví dụ một pháp nhân có văn phòng tại TP.HCM và Hà Nội. Hai branch có thể chia sẻ một company code nếu được Finance xác nhận mô hình hạch toán chung; doanh thu/chi phí có thể được phân tích theo branch, cost center hoặc profit center. Nhưng nếu một branch là chủ thể có nghĩa vụ pháp lý/báo cáo riêng, cần phân tích riêng và không chỉ dùng chiều báo cáo nội bộ để thay thế cấu trúc pháp lý.

## 7. Mô hình nhà máy (Plant)

### 7.1. Plant phục vụ nghiệp vụ nào?

Tùy ERP và ngành, plant có thể tham gia vào:

- Lập kế hoạch nhu cầu vật tư và bổ sung tồn.
- Mua hàng/nhận hàng hoặc cung ứng dịch vụ.
- Sản xuất, định mức, lệnh sản xuất và tính giá thành.
- Quản lý tồn, chất lượng, xuất hàng và giao hàng.
- Điều phối giữa các cơ sở và chuyển kho.

Không phải mọi văn phòng hoặc địa chỉ đều cần plant. Chỉ tạo plant khi nó có ý nghĩa trong quy trình vận hành và được hỗ trợ bởi mô hình dữ liệu sản phẩm.

### 7.2. Các thuộc tính cần chốt

| Thuộc tính | Câu hỏi |
|---|---|
| Plant ID / Name | Mã ổn định và tên đơn vị. |
| Company Code / Legal Entity | Plant thuộc phạm vi tài chính/pháp nhân nào? |
| Site / Address | Plant đặt tại đâu; có timezone và địa chỉ giao nhận nào? |
| Plant Type | Sản xuất, phân phối, service, cross-dock hay loại khác? |
| Planning Responsibility | Ai lập kế hoạch vật tư, năng lực và bổ sung tồn? |
| Procurement Assignment | Plant mua hàng từ purchasing organization nào? |
| Sales/Delivery Assignment | Plant có được dùng làm điểm xuất hàng/fulfillment không? |
| Valuation/Inventory Rules | Định giá và kế toán tồn kho theo cấp nào trong ERP? |
| Quality/Production Scope | Có quản lý kiểm tra chất lượng, lệnh sản xuất hoặc WIP không? |
| Status/Validity | Ngày bắt đầu, tạm ngừng, chuyển đổi hoặc đóng plant. |

Các thuộc tính tài chính như valuation area, ledger hoặc company assignment phụ thuộc sản phẩm và thiết kế; phải xác minh bằng tài liệu đúng edition và thử nghiệm.

### 7.3. Một plant không nhất thiết là một nhà máy vật lý

Trong một số mô hình, plant có thể đại diện trung tâm phân phối, điểm cung ứng hoặc đơn vị logistics. Ngược lại, một khuôn viên sản xuất có thể được chia thành nhiều plant logic để tách quy trình hoặc trách nhiệm. Cần dùng tên hiển thị dễ hiểu và thuộc tính loại để người dùng không suy ra sai từ từ “nhà máy”.

## 8. Mô hình kho và cấp vị trí tồn

### 8.1. Warehouse và Storage Location

ERP có thể quản lý tồn kho ở cấp warehouse, storage location, subinventory, bin, zone hoặc một cấu trúc nhiều tầng. Cần xác định **đâu là cấp quản lý tồn**, **đâu là cấp thực hiện tác vụ kho** và **đâu là địa điểm vật lý**.

Ví dụ:

~~~mermaid
flowchart TB
    SITE["Site: Cơ sở Bình Dương"]
    SITE --> WH["Warehouse WH-BD"]
    WH --> Z1["Zone: Receiving"]
    WH --> Z2["Zone: Storage"]
    WH --> Z3["Zone: Dispatch"]
    Z1 --> BIN1["Bin R-01"]
    Z2 --> BIN2["Bin A-01"]
    Z2 --> BIN3["Bin A-02"]
    Z3 --> BIN4["Bin D-01"]
~~~

Sơ đồ chỉ minh họa cấu trúc vật lý/logistics. Trong ERP, một storage location có thể nằm dưới plant, còn warehouse/bin có thể được quản lý bởi WMS riêng. Không giả định tất cả các cấp phải là object ERP độc lập.

### 8.2. Các câu hỏi thiết kế kho

- Tồn được theo dõi theo **pháp nhân, plant, warehouse, storage location, bin, lot, serial, trạng thái chất lượng** ở cấp nào?
- Kho thuộc quyền sở hữu của pháp nhân nào? Có kho thuê ngoài, kho ký gửi, kho bên thứ ba hoặc hàng đang vận chuyển không?
- Một kho có phục vụ nhiều plant/pháp nhân không? Nếu có, giao dịch liên công ty, quyền sở hữu và định giá được xử lý ra sao?
- Hàng chờ QC, hàng lỗi, hàng cách ly, hàng trả, hàng ký gửi và hàng không được bán có phân vùng/trạng thái riêng không?
- WMS có là nguồn điều hành vị trí và tác vụ, ERP là nguồn kế toán tồn hay không? Đồng bộ theo event nào?
- Ai được phép nhập, xuất, điều chuyển, kiểm kê và điều chỉnh tồn?
- Cấp nào dùng cho kiểm kê, đối soát, báo cáo tồn và tính giá?

### 8.3. Không nhầm kho logic với địa chỉ kho

Một địa chỉ vật lý có thể chứa kho hàng bán, kho nguyên vật liệu, kho hàng lỗi và khu hàng trả. Ngược lại, một warehouse logic có thể quản lý tồn ở nhiều khu vật lý. Vì vậy cần lưu **Warehouse ID** và **Site/Address ID** riêng, có quan hệ thời gian nếu kho chuyển địa điểm.

### 8.4. Quy tắc mã kho và vị trí

Mã warehouse nên ổn định và duy nhất theo phạm vi được xác định. Mã bin có thể chỉ duy nhất trong warehouse, khi đó khóa đầy đủ gồm **warehouse_id + bin_code**. Nếu dùng QR/barcode, cần mapping giữa mã vật lý, mã WMS và mã ERP, tránh thay mã quét làm mất lịch sử giao dịch.

## 9. Mô hình địa điểm (Site/Location)

### 9.1. Một địa điểm có thể chứa nhiều đơn vị

Ví dụ khuôn viên Bình Dương có plant sản xuất, warehouse nguyên vật liệu, warehouse thành phẩm, phòng QC và văn phòng. Tất cả có thể dùng chung địa chỉ vật lý nhưng khác đơn vị tổ chức và quyền nghiệp vụ.

Do đó, nên quản lý:

- **Site ID:** định danh cơ sở vật lý.
- **Address ID:** địa chỉ có cấu trúc và loại địa chỉ (đăng ký, giao dịch, giao nhận, hóa đơn, thư tín).
- **Organization assignment:** plant/warehouse/branch đặt tại site nào.
- **Valid time:** từ ngày nào đến ngày nào quan hệ có hiệu lực.
- **Geographic/time attributes:** quốc gia, vùng, mã bưu chính, timezone và thông tin địa lý cần thiết.

### 9.2. Địa chỉ đăng ký và địa chỉ vận hành

Không dùng một trường địa chỉ chung cho mọi mục đích. Có thể cần địa chỉ đăng ký pháp lý, địa chỉ nhận hóa đơn, địa chỉ giao hàng, địa chỉ kho, địa chỉ liên hệ và địa chỉ trả hàng. Mỗi loại cần owner, nguồn và thời gian hiệu lực. Khi thay đổi địa chỉ, phải xác định giao dịch cũ giữ địa chỉ lịch sử hay dùng địa chỉ hiện tại theo quy tắc chứng từ.

### 9.3. Timezone và lịch hoạt động

Địa điểm có thể thuộc timezone khác với pháp nhân hoặc máy chủ. Cut-off nhận hàng, ngày giao, ca sản xuất và SLA cần xác định theo timezone vận hành. Không dùng timezone máy chủ làm mặc định cho tất cả site. Lịch ngày nghỉ, giờ mở cửa và lịch sản xuất nên là dữ liệu được quản lý riêng, có hiệu lực và owner.

## 10. Các cấu trúc chức năng liên quan

Để tránh nhầm lẫn, hãy lập riêng các nhóm đối tượng:

| Nhóm | Ví dụ | Quan hệ cần làm rõ |
|---|---|---|
| Sales | Sales Organization, Sales Office, Sales Group, Channel, Division | Pháp nhân xuất hóa đơn, plant giao hàng, phạm vi bán và credit control. |
| Procurement | Purchasing Organization, Purchasing Group | Mua tập trung hay theo company code/plant; quyền ký hợp đồng và PO. |
| Finance | Ledger, Chart of Accounts, Cost Center, Profit Center, Segment | Đơn vị ghi sổ, trách nhiệm chi phí/lợi nhuận và báo cáo. |
| Manufacturing | Production Line, Work Center, Resource, Production Version | Plant sở hữu, lịch, năng lực, định mức và chi phí. |
| HR | Personnel Area, Personnel Subarea, Work Location | Pháp nhân sử dụng lao động, địa điểm làm việc và quyền dữ liệu. |
| Service | Service Organization, Service Center, Field Location | Đơn vị chịu trách nhiệm hợp đồng, nhân sự và hoàn thành dịch vụ. |

Các tên trên là khái niệm phổ biến, không phải danh sách object có sẵn trong mọi ERP. Phải đối chiếu với mô hình sản phẩm cụ thể và quyết định thiết kế đã phê duyệt.

## 11. Quy tắc liên kết giữa các đơn vị

### 11.1. Bảng quan hệ tham chiếu

| Từ | Đến | Ví dụ cardinality thường gặp | Kiểm soát |
|---|---|---|---|
| Group | Legal Entity | Một-nhiều | Phạm vi hợp nhất, ngày hiệu lực và ownership. |
| Legal Entity | Company Code | Một-một thường gặp, nhưng cần xác minh mô hình | Finance xác nhận sổ, ledger và báo cáo. |
| Company Code | Plant | Một-nhiều | Plant thuộc đúng phạm vi tài chính và logistics. |
| Plant | Warehouse | Một-nhiều hoặc theo thiết kế sản phẩm | Kiểm tra gán kho, quyền và tồn. |
| Warehouse | Storage Location/Bin | Một-nhiều | Mã con duy nhất trong phạm vi cha, mapping WMS. |
| Legal Entity | Branch | Một-nhiều | Phân biệt branch pháp lý/vận hành. |
| Site | Plant/Warehouse/Branch | Một-nhiều hoặc nhiều-nhiều theo thực tế | Quan hệ đặt tại, ngày hiệu lực và địa chỉ. |
| Purchasing Organization | Company Code/Plant | Một-nhiều hoặc nhiều-nhiều | Phạm vi mua, quyền phê duyệt và hợp đồng. |
| Sales Organization | Company Code/Plant | Theo mô hình bán hàng | Pháp nhân bán, plant giao hàng, thuế và doanh thu. |

Không sao chép cardinality ví dụ vào cấu hình khi chưa kiểm tra giới hạn ERP. Một số sản phẩm áp đặt quan hệ một-nhiều, một số hỗ trợ nhiều-nhiều qua assignment. Nếu mô hình thực tế không khớp khả năng sản phẩm, cần xử lý fit-gap.

### 11.2. Nguyên tắc assignment

Assignment phải trả lời:

- Đơn vị nào được gán cho đơn vị nào?
- Ai phê duyệt việc gán và thay đổi?
- Gán có hiệu lực từ ngày nào?
- Assignment có tác động đến posting, tồn, thuế, quyền hay chỉ báo cáo?
- Khi thay đổi, giao dịch đang mở tiếp tục theo quan hệ cũ hay mới?
- Có cần đồng bộ assignment sang CRM/WMS/BI/MDM không?

### 11.3. Ví dụ giao dịch liên pháp nhân

Pháp nhân A sở hữu hàng trong kho K01; pháp nhân B cần hàng để bán cho khách. Nếu hai bên là các chủ thể kế toán độc lập, việc điều chuyển có thể cần giao dịch mua/bán nội bộ, chứng từ xuất/nhập, định giá và đối soát liên công ty theo chính sách. Không thể chỉ đổi company code trên phiếu kho rồi coi là điều chuyển hoàn tất.

Thiết kế phải xác định **bên xuất, bên nhận, thời điểm chuyển quyền, giá trị, tiền tệ, thuế, chứng từ liên công ty, hàng đang vận chuyển và cách xử lý chênh lệch**. Các kết luận về kế toán/thuế phải được Finance/Tax xác nhận.

## 12. Phân quyền theo cấu trúc tổ chức

Cấu trúc tổ chức là một trong các chiều quan trọng để cấp quyền. Một vai trò “Warehouse Clerk” không nên tự động có quyền trên mọi kho; một kế toán pháp nhân A không nên xem hoặc ghi sổ cho pháp nhân B nếu không được ủy quyền.

### 12.1. Các chiều quyền

- **Legal Entity/Company Code:** quyền xem, tạo, duyệt, post và báo cáo theo pháp nhân/sổ.
- **Plant/Warehouse:** quyền nhận, xuất, chuyển, kiểm kê và điều chỉnh tồn.
- **Branch/Site:** quyền thao tác hoặc xem dữ liệu thuộc địa điểm.
- **Purchasing/Sales Organization:** phạm vi tạo/duyệt PO, SO, giá và hợp đồng.
- **Cost Center/Profit Center:** quyền nhập, duyệt hoặc xem chi phí/kết quả.
- **Data domain:** nhà cung cấp, khách hàng, nhân viên, ngân hàng, thuế và dữ liệu nhạy cảm.

### 12.2. Ma trận quyền minh họa

| Vai trò | Phạm vi | Quyền phù hợp | Kiểm soát |
|---|---|---|---|
| AP Accountant | Company Code AP01 | Nhập/matching invoice, xem AP và chứng từ liên quan. | Không tự duyệt thanh toán hoặc sửa tài khoản nhà cung cấp. |
| Warehouse Clerk | Plant PL-HCM, Warehouse WH01 | Nhận/xuất/kiểm kê theo tác vụ được giao. | Không post bút toán GL hoặc điều chỉnh ngoài quyền. |
| Plant Manager | Plant PL-HCM | Duyệt một số giao dịch vận hành theo hạn mức. | SoD với người tạo/ghi nhận nếu chính sách yêu cầu. |
| Procurement Buyer | Purchasing Org PUR01, plant được gán | Tạo PR/PO theo quyền và hạn mức. | Không tự duyệt vượt ngưỡng. |
| Group Controller | Các company code được ủy quyền | Xem báo cáo hợp nhất, kiểm soát close. | Quyền post/open period phải được tách riêng. |

Đây chỉ là ví dụ phân quyền. Phải xây Role Matrix và SoD Matrix dựa trên chính sách thực tế, thử cả trường hợp người dùng thuộc nhiều đơn vị và tình huống điều chuyển nhân sự.

### 12.3. Thay đổi tổ chức phải kích hoạt rà soát quyền

Khi đóng kho, đổi plant, sáp nhập chi nhánh hoặc chuyển nhân viên, quyền cũ có thể còn tồn tại. Quy trình thay đổi master phải liên kết **access review**, thu hồi role, chuyển quyền phê duyệt, kiểm tra tài khoản dịch vụ và quyền báo cáo.

## 13. Quản trị vòng đời organizational master

Không nên để mỗi dự án con hoặc bộ phận tự tạo mã tổ chức. Cần quy trình quản trị master data với owner và phê duyệt rõ.

### 13.1. Vai trò quản trị

| Vai trò | Trách nhiệm |
|---|---|
| Group Organization/Data Owner | Quản trị chuẩn cấu trúc, quy ước mã và nguyên tắc dùng chung. |
| Legal Entity Owner | Xác nhận thông tin pháp nhân và thay đổi pháp lý thuộc phạm vi. |
| Finance Controller | Xác nhận company code, ledger, currency, calendar và tác động ghi sổ. |
| Operations/Logistics Owner | Xác nhận plant, warehouse, storage location và luồng hàng. |
| Site/Facility Owner | Xác nhận địa chỉ, timezone, trạng thái và điều kiện địa điểm. |
| Master Data Steward | Tạo/sửa dữ liệu, kiểm trùng, mapping và lưu hồ sơ. |
| Security/IAM Owner | Cập nhật quyền theo thay đổi tổ chức. |
| Approver/Design Authority | Phê duyệt tạo mới, sáp nhập, đổi quan hệ hoặc đóng theo thẩm quyền. |

### 13.2. Quy trình tạo mới

1. Đơn vị đề xuất gửi yêu cầu với mục đích kinh doanh, loại đơn vị và ngày cần hiệu lực.
2. Kiểm tra trùng mã, trùng địa chỉ, trùng pháp nhân và phạm vi có thể dùng lại.
3. Xác minh hồ sơ pháp lý/đăng ký nếu tạo pháp nhân hoặc branch pháp lý.
4. Finance/Operations/Security xác nhận các assignment và tác động liên quan.
5. Kiến trúc/MDM xác nhận mô hình và quy ước mã.
6. Người có thẩm quyền phê duyệt.
7. Steward tạo master trong môi trường phù hợp, kiểm tra assignment và tích hợp.
8. UAT/validation xác nhận giao dịch đúng đơn vị; sau đó mới kích hoạt theo ngày hiệu lực.

### 13.3. Thay đổi và đóng đơn vị

Khi đổi tên, địa chỉ, người quản lý, quan hệ parent hoặc trạng thái:

- Xác định thay đổi nào chỉ là thuộc tính hiển thị và thay đổi nào ảnh hưởng pháp lý/kế toán/giao dịch.
- Giữ lịch sử và ngày hiệu lực; không sửa dữ liệu cũ theo thông tin hiện tại nếu làm sai chứng từ đã phát hành.
- Kiểm tra open PO, SO, GR, AP/AR, tồn kho, tài sản, hợp đồng, giao dịch liên công ty và tác vụ tích hợp.
- Xác định cách chuyển giao hàng tồn, số dư, tài sản, nhân sự và quyền.
- Chặn giao dịch mới sau ngày đóng nhưng vẫn cho phép xử lý nghiệp vụ tồn theo quy trình được duyệt.
- Thu hồi role, tài khoản dịch vụ, endpoint và báo cáo không còn cần.
- Đối soát và lưu quyết định đóng/sáp nhập.

**Không xóa organizational master đã được tham chiếu trong giao dịch lịch sử.** Dùng trạng thái đóng/retired và ngày hiệu lực để bảo toàn truy vết.

## 14. Ngày hiệu lực và quản lý tái tổ chức

Một đơn vị có thể tồn tại qua nhiều giai đoạn với tên, địa chỉ, owner hoặc quan hệ tổ chức khác nhau. Dữ liệu nên quản lý **valid from/to** cho những thuộc tính/assignment cần lịch sử.

### 14.1. Ví dụ chuyển địa điểm kho

Kho **WH01** chuyển từ Site A sang Site B từ ngày **01/07/2028** (giả định). Không nên chỉ sửa địa chỉ hiện tại rồi làm cho báo cáo lịch sử thể hiện hàng tháng 6 được lưu ở Site B. Cần xác định:

- WH01 giữ nguyên mã hay tạo warehouse mới theo quy tắc thiết kế?
- Ngày đóng nhận/xuất ở Site A và ngày mở tại Site B?
- Tồn kho, lô/serial, hàng cách ly, hàng đang nhận và tác vụ picking được chuyển thế nào?
- WMS, ERP, barcode, máy quét, vận tải và đối tác nhận địa chỉ mới khi nào?
- Chứng từ phát sinh trước ngày 01/07 dùng địa chỉ/assignment nào?
- Ai xác nhận kiểm kê, cutover và đối soát?

Nếu kho vẫn là cùng đơn vị logic nhưng chuyển địa chỉ, có thể giữ mã và quản lý lịch sử site assignment; nếu thay đổi bản chất vận hành, quyền sở hữu hoặc mô hình quản lý tồn, có thể cần đơn vị mới. Quyết định phải dựa trên tác động dữ liệu/giao dịch và giới hạn ERP.

### 14.2. Tái cấu trúc pháp nhân hoặc sáp nhập

Khi hai pháp nhân hợp nhất, không chỉ đổi tên hoặc đổi mã company code. Cần đánh giá:

- Ngày hiệu lực pháp lý và ngày hiệu lực kế toán/vận hành theo xác nhận chuyên môn.
- Số dư, tài sản, hợp đồng, nhà cung cấp/khách hàng, nhân viên, tồn kho và giao dịch đang mở.
- Mã đăng ký, tài khoản ngân hàng, thuế, hóa đơn, chứng từ và báo cáo.
- Quan hệ liên công ty trước/sau sáp nhập và xử lý giao dịch còn treo.
- Hệ thống nào là SoR trong giai đoạn chuyển tiếp.
- Cách giữ báo cáo lịch sử và truy vết chứng từ trước ngày hợp nhất.

Không dùng mã mới để ghi đè lịch sử pháp nhân cũ. Nên giữ quan hệ **successor/predecessor** và mapping có ngày hiệu lực.

## 15. Tích hợp cấu trúc tổ chức với hệ thống ngoài

Các hệ thống như CRM, WMS, MES, POS, HR, TMS, ngân hàng và BI có thể lưu mã tổ chức riêng. Cần có **Organization Mapping Register** để quản lý ánh xạ giữa mã ERP và mã hệ thống ngoài.

### 15.1. Trường mapping

| Trường | Mục đích |
|---|---|
| Source System | Hệ thống nguồn. |
| Source Organization ID | Mã đơn vị trong nguồn. |
| ERP Organization ID | Mã đơn vị đích. |
| Organization Type | Legal Entity, Plant, Warehouse, Site… |
| Mapping Rule | Quan hệ 1:1, 1:n, n:1 hoặc rule chuyển đổi. |
| Valid From/To | Ngày hiệu lực của mapping. |
| Owner/Approver | Người quản trị và người duyệt. |
| Status | Active, pending, retired, conflict. |
| Evidence/Change ID | Ticket, quyết định và test. |

### 15.2. Các rủi ro mapping

- Một mã kho cũ được dùng cho hai kho mới mà không phân biệt ngày hiệu lực.
- Một plant ERP được map tới nhiều warehouse WMS nhưng consumer chỉ chấp nhận một mã.
- Mã branch bị dùng làm company code ở hệ thống báo cáo, dẫn tới tổng hợp sai.
- Đổi mã pháp nhân nhưng các giao diện ngân hàng/hóa đơn vẫn gửi mã cũ.
- Một đơn vị đóng nhưng message đến muộn vẫn được xử lý như đang hoạt động.
- Dữ liệu master đồng bộ trước assignment hoặc ngược thứ tự, làm giao dịch bị từ chối.

Phải xác định thứ tự đồng bộ: **tạo pháp nhân/company code → assignment → plant/warehouse/site → mapping → quyền → giao dịch** hoặc trình tự khác theo phụ thuộc sản phẩm. Có cơ chế phát hiện consumer chưa nhận master trước khi nhận giao dịch tham chiếu.

## 16. Migration cấu trúc tổ chức và dữ liệu liên quan

Migration organizational master thường là tiền đề cho các đợt nạp master data và giao dịch. Nếu nạp sai company code, plant hoặc warehouse, các dữ liệu phía sau có thể bị gán sai hàng loạt.

### 16.1. Các bước migration

1. **Inventory:** lập danh sách company/legal entity, branch, plant, warehouse, storage location, site và các đơn vị chức năng.
2. **Profile:** phát hiện mã trùng, đơn vị không còn hoạt động, địa chỉ thiếu, quan hệ cha sai và dữ liệu không có owner.
3. **Design mapping:** quyết định giữ mã, đổi mã, gộp, tách, tạo mới hoặc retire; có mapping source-target.
4. **Approve:** Legal/Finance/Operations/Security xác nhận theo loại đơn vị.
5. **Load sequence:** nạp các đối tượng cha trước đối tượng con và assignment theo phụ thuộc.
6. **Validate:** kiểm số lượng, khóa duy nhất, quan hệ, ngày hiệu lực, currency/calendar và trạng thái.
7. **Reconcile:** so nguồn–đích theo từng loại, từng pháp nhân và các assignment trọng yếu.
8. **Freeze/cutover:** chốt thời điểm thay đổi, ngăn nguồn cũ tiếp tục tạo mã và xác định SoR sau chuyển đổi.
9. **Post-load review:** kiểm giao dịch mẫu, quyền người dùng, báo cáo và interface.

### 16.2. Bảng mapping mẫu

| Loại | Mã nguồn | Mã ERP đích | Quyết định | Lý do/kiểm soát |
|---|---|---|---|---|
| Company | COMP-HCM | AP01 | Giữ ánh xạ | Đơn vị kế toán được Finance xác nhận. |
| Branch | CN01 | BR-HCM01 | Đổi mã | Chuẩn hóa mã; giữ source ID để truy vết. |
| Plant | FACTORY-A | PL-HCM | Đổi mã | Plant vận hành thuộc AP01. |
| Warehouse | KHO-TP | WH-HCM01 | Đổi mã | Map theo tồn và vị trí WMS. |
| Warehouse | KHO-OLD | — | Retire | Không còn hoạt động; vẫn giữ lịch sử và giao dịch. |

Ví dụ chỉ minh họa. Không tự gộp hai kho chỉ vì chúng cùng địa chỉ; phải kiểm tồn, lô/serial, quyền sở hữu, vị trí, open task và cách vận hành.

### 16.3. Đối soát sau nạp

Các kiểm tra tối thiểu:

- Tổng số đơn vị theo loại, trạng thái và pháp nhân.
- Mã duy nhất và quan hệ parent/assignment hợp lệ.
- Company code có ledger, currency, calendar và chart of accounts đúng thiết kế.
- Plant/warehouse được gán đúng company code/pháp nhân theo quy tắc sản phẩm.
- Site/address và timezone đầy đủ, đúng ngày hiệu lực.
- Mapping sang WMS/CRM/MES/BI và hệ thống ngoài không có duplicate/conflict.
- Người dùng được gán đúng role và phạm vi tổ chức.
- Báo cáo tồn, chi phí, doanh thu và tài chính phân tách đúng đơn vị.

Không chỉ đếm record. Một file có 100% số dòng nạp thành công vẫn có thể sai nếu quan hệ company code–plant hoặc warehouse–site bị gán nhầm.

## 17. Thiết kế tổ chức trong rollout nhiều quốc gia/pháp nhân

Trong chương trình nhiều quốc gia, cần tách **global baseline**, **country structure** và **entity/site detail**:

- **Global baseline:** quy ước mã, loại object, governance, nguyên tắc phân quyền và mô hình báo cáo.
- **Country layer:** quốc gia, địa chỉ, tiền tệ, lịch, localization và yêu cầu đã được chuyên gia xác nhận.
- **Legal entity layer:** pháp nhân, company code/ledger, đăng ký, thuế, tài khoản và báo cáo.
- **Operational layer:** branch, plant, warehouse, store, site và các đơn vị vận hành.
- **Functional/analytical layer:** sales/purchasing org, cost center, profit center và dimension.

### 17.1. Tránh tạo quá nhiều đơn vị

Tạo một plant hoặc company code cho từng địa chỉ có thể khiến cấu hình, phân quyền, báo cáo, migration và bảo trì tăng mạnh. Trước khi tạo mới, hỏi:

- Có cần phân tách pháp lý/kế toán không?
- Có cần lập kế hoạch hoặc quản lý tồn độc lập không?
- Có cần phân quyền/kiểm soát độc lập không?
- Có thể dùng dimension hoặc assignment thay cho một object mới không?
- ERP có giới hạn số lượng/quan hệ hay tác động đến hiệu năng?
- Đơn vị có owner, quy trình và vòng đời đủ rõ không?

### 17.2. Tránh gộp quá nhiều đơn vị

Ngược lại, gộp nhiều địa điểm hoặc đơn vị vào một mã chỉ để giảm master data có thể làm mất:

- Tồn kho và trách nhiệm kiểm kê theo kho.
- Khả năng lập kế hoạch và điều độ theo plant.
- Phân quyền theo site/branch.
- Báo cáo chi phí/lợi nhuận theo đơn vị.
- Địa chỉ giao nhận, timezone và lịch hoạt động.
- Bằng chứng kiểm soát và nghĩa vụ riêng đã được xác nhận.

**Mục tiêu là số lượng đơn vị tối thiểu nhưng đủ phản ánh ranh giới pháp lý, kế toán, vận hành và kiểm soát.**

## 18. Ví dụ tổng hợp: mô hình tổ chức giả định của An Phát

### 18.1. Bối cảnh

Tập đoàn giả định **An Phát** có một pháp nhân tại Việt Nam, một company code kế toán, hai cơ sở vận hành và ba kho. Pháp nhân và thông tin địa phương trong ví dụ chỉ dùng để học thiết kế; không khẳng định bất kỳ nghĩa vụ pháp lý cụ thể nào.

| Lớp | Mã | Tên/ý nghĩa | Quan hệ |
|---|---|---|---|
| Group | GRP-AP | An Phát Group | Tập đoàn |
| Legal Entity | LE-VN01 | An Phát Việt Nam | Thuộc GRP-AP |
| Company Code | AP01 | Đơn vị ghi sổ ERP | Ánh xạ với LE-VN01 theo xác nhận Finance |
| Branch | BR-HCM01 | Chi nhánh/đơn vị vận hành HCM | Thuộc LE-VN01; loại pháp lý cần xác nhận |
| Branch | BR-HN01 | Chi nhánh/đơn vị vận hành HN | Thuộc LE-VN01; loại pháp lý cần xác nhận |
| Plant | PL-HCM | Cơ sở vận hành HCM | Gán AP01 theo thiết kế |
| Plant | PL-BD | Cơ sở sản xuất Bình Dương | Gán AP01 theo thiết kế |
| Warehouse | WH-HCM01 | Kho thành phẩm HCM | Phục vụ PL-HCM |
| Warehouse | WH-BD01 | Kho nguyên liệu Bình Dương | Phục vụ PL-BD |
| Warehouse | WH-BD02 | Kho thành phẩm Bình Dương | Phục vụ PL-BD |
| Site | SITE-HCM01 | Địa chỉ cơ sở HCM | Đặt PL-HCM và WH-HCM01 |
| Site | SITE-BD01 | Địa chỉ cơ sở Bình Dương | Đặt PL-BD, WH-BD01, WH-BD02 |

### 18.2. Sơ đồ quan hệ

~~~mermaid
flowchart TB
    G["GRP-AP"]
    G --> LE["LE-VN01"]
    LE --> CC["AP01"]
    LE --> BR1["BR-HCM01"]
    LE --> BR2["BR-HN01"]
    CC --> P1["PL-HCM"]
    CC --> P2["PL-BD"]
    P1 --> W1["WH-HCM01"]
    P2 --> W2["WH-BD01"]
    P2 --> W3["WH-BD02"]
    S1["SITE-HCM01"] -. "địa điểm" .-> P1
    S1 -. "địa điểm" .-> W1
    S2["SITE-BD01"] -. "địa điểm" .-> P2
    S2 -. "địa điểm" .-> W2
    S2 -. "địa điểm" .-> W3
~~~

### 18.3. Các quyết định phải được xác nhận

1. Finance xác nhận LE-VN01 và AP01 có quan hệ ánh xạ phù hợp; xác định ledger, currency, fiscal calendar và chart of accounts.
2. Legal/Tax xác nhận branch nào có đăng ký hoặc nghĩa vụ riêng; không suy từ mã BR-HCM01 hay BR-HN01.
3. Operations xác nhận plant nào lập kế hoạch, sản xuất, nhận hàng và xuất hàng.
4. Warehouse Owner xác nhận tồn theo kho, khu, bin, lot/serial và trạng thái chất lượng.
5. Site Owner xác nhận địa chỉ, timezone, lịch hoạt động và quan hệ đặt tại.
6. Security xác nhận người dùng HCM/HN/Bình Dương chỉ được thao tác trong phạm vi được ủy quyền.
7. Integration Owner xác nhận mã plant/warehouse mapping sang WMS và BI.

### 18.4. Kiểm tra bằng giao dịch mẫu

- Tạo PO cho pháp nhân AP01, plant nhận hàng PL-BD, warehouse WH-BD01; xác nhận chứng từ và tồn gắn đúng đơn vị.
- Chuyển hàng từ WH-BD01 sang WH-BD02; xác nhận số lượng giảm/tăng và audit đúng.
- Người dùng chỉ có quyền WH-HCM01 thử xem hoặc điều chỉnh WH-BD01; hệ thống phải chặn theo role.
- Báo cáo tồn theo plant/warehouse phải tổng hợp được và đối chiếu với tổng tồn theo company code.
- Tạo báo cáo tài chính theo AP01; không tạo báo cáo pháp nhân riêng cho từng branch nếu không có căn cứ và thiết kế được duyệt.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Đồng nhất branch với legal entity | Tạo sai ranh giới pháp lý và báo cáo. | Ghi loại branch, legal owner và quan hệ với pháp nhân. |
| Tạo company code cho từng kho | Phân mảnh kế toán, phức tạp giao dịch và hợp nhất. | Chỉ tách company code khi có căn cứ pháp lý/kế toán và quyết định Finance. |
| Dùng một warehouse cho nhiều cơ sở không phân biệt | Sai tồn, kiểm kê, vị trí và quyền. | Xác định cấp quản lý tồn và physical site riêng. |
| Coi plant là địa chỉ vật lý | Không phản ánh đúng đơn vị lập kế hoạch/vận hành. | Tách Plant ID và Site ID, lưu assignment. |
| Nhúng địa chỉ vào mã | Mã lỗi thời khi chuyển địa điểm. | Dùng ID ổn định, địa chỉ là thuộc tính có hiệu lực. |
| Tái sử dụng mã đã đóng | Lịch sử giao dịch bị gắn nhầm đơn vị mới. | Không tái sử dụng; giữ trạng thái retired. |
| Không xác định owner | Dữ liệu thay đổi không kiểm soát, duplicate và thiếu trách nhiệm. | Có data owner, steward, approver và workflow. |
| Thay đổi assignment không ngày hiệu lực | Giao dịch cũ bị diễn giải theo quan hệ hiện tại. | Quản lý valid from/to và lịch sử. |
| Nạp plant/warehouse trước company code | Dữ liệu tham chiếu lỗi hoặc gán sai. | Thiết kế load sequence theo dependency. |
| Quên mapping hệ thống ngoài | WMS/CRM/BI tham chiếu mã cũ, lỗi giao dịch. | Có Organization Mapping Register và test. |
| Không rà soát quyền khi tái tổ chức | User giữ quyền tại kho/pháp nhân cũ. | Gắn organizational change với access review. |
| Đóng đơn vị mà không xử lý open transactions | PO/GR/AP/stock/task bị treo. | Có checklist đóng và đối soát trước khi retire. |

## 20. Bài thực hành: thiết kế mã tổ chức cho doanh nghiệp ba cơ sở

### 20.1. Đề bài

Doanh nghiệp giả định **Đông Nam** có:

- Một tập đoàn quản lý.
- Hai pháp nhân độc lập: **DN Trading** và **DN Manufacturing**.
- DN Trading có hai chi nhánh vận hành tại HCM và Hà Nội, một trung tâm phân phối tại HCM và một cửa hàng tại Hà Nội.
- DN Manufacturing có một nhà máy tại Bình Dương, một kho nguyên liệu và một kho thành phẩm.
- Một WMS quản lý kho trung tâm và kho nhà máy; CRM quản lý khách hàng; ERP quản lý kế toán, mua hàng, bán hàng và sản xuất.
- Tập đoàn muốn báo cáo hợp nhất nhưng không muốn người dùng kho xem dữ liệu tài chính của pháp nhân còn lại.

Yêu cầu:

1. Đề xuất các lớp Group, Legal Entity, Company Code, Branch, Plant, Warehouse, Site và các đơn vị chức năng cần thiết.
2. Đưa ra quy tắc mã cho từng loại, xác định phạm vi duy nhất và quy tắc không tái sử dụng.
3. Mô tả quan hệ giữa hai pháp nhân, các plant, warehouse, branch và site; chỉ ra quan hệ nào là nhiều-nhiều hoặc cần assignment.
4. Xác định owner/approver cho company code, plant, warehouse và site.
5. Viết ba test case phân quyền và ba test case giao dịch/mapping.
6. Nêu dữ liệu phải đối soát khi migration và điều kiện trước cutover.

### 20.2. Gợi ý tự đối chiếu

**Không tạo company code cho từng branch, plant hoặc warehouse theo mặc định.** Bắt đầu bằng hai pháp nhân và để Finance xác nhận mô hình company code/ledger phù hợp cho từng pháp nhân. Chi nhánh vận hành có thể là đối tượng branch hoặc dimension phù hợp; nhà máy là plant của DN Manufacturing; kho trung tâm và kho cửa hàng/nhà máy được phân biệt theo chức năng và cấp quản lý tồn. Site lưu địa chỉ vật lý, có thể liên kết nhiều đơn vị.

Một quy ước ví dụ:

| Loại | DN Trading | DN Manufacturing |
|---|---|---|
| Legal Entity | LE-DNT | LE-DNM |
| Company Code | DNT1 | DNM1 |
| Branch | BR-DNT-HCM, BR-DNT-HN | Theo nhu cầu thực tế, không tự tạo nếu không có |
| Plant | PL-DNT-HCM nếu mô hình cần plant phân phối | PL-DNM-BD |
| Warehouse | WH-DNT-DC, WH-DNT-STORE | WH-DNM-RM, WH-DNM-FG |
| Site | SITE-DNT-HCM, SITE-DNT-HN | SITE-DNM-BD |

Đây là mã minh họa; phải kiểm tra giới hạn ký tự và uniqueness của ERP/WMS. Báo cáo hợp nhất được thiết kế ở cấp tập đoàn/ledger phù hợp; quyền kho được cấp theo warehouse/plant, quyền tài chính theo company code và vai trò.

Test gợi ý:

- User kho DN Manufacturing không xem được giao dịch AP của DN Trading.
- User kho chỉ được điều chỉnh warehouse được gán; thử kho còn lại phải bị chặn.
- Giao dịch WMS có mã kho không tồn tại trong mapping bị đưa vào exception, không tự map sang kho mặc định.
- PO/GR ở plant đúng pháp nhân tạo tồn tại warehouse hợp lệ.
- Điều chuyển giữa hai pháp nhân tạo đúng luồng liên công ty đã được duyệt, không chỉ chuyển kho nội bộ.
- Sau migration, tổng tồn theo item/warehouse/lot và số dư kế toán theo company code đối soát được với nguồn.

### 20.3. Rubric đánh giá

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt |
|---|---:|---|
| Phân biệt pháp lý, kế toán, vận hành và địa điểm | 25 | Không đồng nhất branch/plant/warehouse với pháp nhân. |
| Hệ mã và thuộc tính | 20 | Mã duy nhất, ổn định, không tái sử dụng; có owner và valid dates. |
| Quan hệ tổ chức | 20 | Company code, plant, warehouse, site và assignment hợp lý. |
| Phân quyền và kiểm soát | 15 | Quyền theo pháp nhân/plant/warehouse; có negative test. |
| Migration và tích hợp | 20 | Mapping, load sequence, reconciliation và cutover rõ. |
| **Tổng** | **100** | |

## 21. Checklist phê duyệt cấu trúc tổ chức ERP

- [ ] Đã lập danh sách group, legal entity, company code, branch, plant, warehouse, storage location, site và các đơn vị chức năng.
- [ ] Đã phân biệt chi nhánh pháp lý với chi nhánh vận hành.
- [ ] Finance xác nhận company code, ledger, currency, fiscal calendar và phạm vi báo cáo.
- [ ] Legal/Tax xác nhận thông tin pháp nhân/địa điểm có ý nghĩa pháp lý hoặc thuế.
- [ ] Operations xác nhận plant, warehouse và cấp quản lý tồn.
- [ ] Site/address, timezone, loại địa chỉ và ngày hiệu lực được quản lý riêng.
- [ ] Mỗi mã có quy ước, phạm vi duy nhất, owner, approver và quy tắc không tái sử dụng.
- [ ] Quan hệ parent/assignment được mô tả; không ép quan hệ nhiều-nhiều thành cây sai.
- [ ] Sales/Purchasing Org, Cost Center, Profit Center, Ledger và Dimension được tách khỏi đơn vị địa điểm.
- [ ] Phân quyền theo company code, plant, warehouse, branch và data domain đã được kiểm thử.
- [ ] Có quy trình tạo mới, đổi, sáp nhập, đóng và rà soát quyền liên quan.
- [ ] Ngày hiệu lực và lịch sử được giữ để bảo toàn giao dịch quá khứ.
- [ ] Organization Mapping Register liên kết ERP với CRM/WMS/MES/POS/BI và hệ thống ngoài.
- [ ] Migration có load sequence, mapping source-target, kiểm trùng và reconciliation.
- [ ] Đã kiểm thử giao dịch mua, nhận hàng, điều chuyển, bán hàng, sản xuất và báo cáo theo đúng đơn vị.
- [ ] Giao dịch liên công ty có quy tắc về chủ thể, giá trị, chứng từ và đối soát được Finance/Tax xác nhận.
- [ ] Cutover có thời điểm freeze, system of record, xử lý giao dịch mở và kế hoạch rollback.
- [ ] Owner vận hành, SLA xử lý master data và access review sau go-live đã được chỉ định.

**Kết luận:** cấu trúc tổ chức ERP cần phản ánh đúng **ranh giới pháp lý, kế toán, vận hành, logistics và địa điểm**, mỗi lớp có mã, owner, quan hệ và ngày hiệu lực riêng. Company code không phải chi nhánh; plant không phải địa chỉ; warehouse không nhất thiết là pháp nhân; site không thay thế đơn vị quản lý tồn. Khi mô hình được xác nhận bởi Finance, Legal/Tax, Operations, IT và Security, doanh nghiệp có nền tảng để cấu hình đúng, phân quyền đúng, migration có đối soát và vận hành nhất quán trên nhiều đơn vị.
