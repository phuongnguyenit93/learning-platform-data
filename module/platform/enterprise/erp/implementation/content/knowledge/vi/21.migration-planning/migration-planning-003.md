# Thứ tự nạp theo phụ thuộc dữ liệu chủ và giao dịch

## 1. Vì sao thứ tự nạp dữ liệu quyết định chất lượng chuyển đổi ERP?

Trong dự án **ERP_IMPLEMENTATION**, dữ liệu được chuyển từ hệ thống cũ sang ERP mới theo nhiều nhóm: cấu trúc tổ chức, danh mục dùng chung, khách hàng, nhà cung cấp, hàng hóa, tài khoản kế toán, kho, số dư đầu kỳ và các giao dịch còn mở. Những nhóm này có quan hệ phụ thuộc. Một đơn mua cần có nhà cung cấp, pháp nhân, tiền tệ, điều khoản thanh toán và mã hàng hợp lệ. Một phiếu nhận kho cần có đơn mua, kho, vị trí, đơn vị tính và trạng thái kiểm soát. Một hóa đơn phải trả cần có nhà cung cấp, tài khoản, kỳ kế toán và có thể cần tham chiếu PO/GR.

Nếu nạp giao dịch trước khi dữ liệu chủ và các bảng tham chiếu sẵn sàng, bản ghi có thể bị từ chối, mất liên kết hoặc được gán giá trị mặc định sai. Nếu nạp số dư và giao dịch mở không theo một thiết kế thống nhất, dự án có thể ghi nhận trùng công nợ, tồn kho hoặc giá trị sổ cái.

**Thứ tự nạp theo phụ thuộc** là cách sắp xếp các nhóm dữ liệu sao cho mọi đối tượng tham chiếu đã tồn tại và được xác nhận trước khi nạp đối tượng phụ thuộc. Trình tự phải dựa trên mô hình dữ liệu, quy tắc nghiệp vụ, cách ERP ghi nhận và phương pháp cutover của dự án.

Sau bài học, người học có thể:

1. Nhận diện quan hệ phụ thuộc giữa dữ liệu tổ chức, dữ liệu chủ, số dư và giao dịch.
2. Xây dựng đồ thị phụ thuộc và xác định thứ tự nạp hợp lệ.
3. Phân biệt dữ liệu chủ, dữ liệu tham chiếu, số dư đầu kỳ, giao dịch mở và lịch sử.
4. Thiết kế mapping, khóa định danh, batch, kiểm tra trước nạp và xử lý lỗi.
5. Tránh ghi nhận trùng giữa subledger và GL, giữa số dư tồn và giao dịch kho.
6. Lập kế hoạch nạp thử, delta, cutover, đối soát và sign-off theo từng nhóm dữ liệu.

## 2. Nguyên tắc xác định thứ tự nạp

Không nên bắt đầu bằng câu hỏi “phân hệ nào nạp trước?”. Cần bắt đầu từ **bản ghi nào tham chiếu tới bản ghi nào, điều kiện nào phải tồn tại trước và hệ thống sẽ tạo tác động gì khi ghi nhận**.

### 2.1. Sáu nguyên tắc

1. **Nạp nền tảng trước giao dịch:** pháp nhân, đơn vị, kỳ kế toán, tiền tệ, tài khoản, kho và các danh mục tham chiếu phải sẵn sàng trước khi nạp dữ liệu nghiệp vụ.
2. **Nạp cha trước con:** nhóm dữ liệu có quan hệ phân cấp cần nạp nút cha trước nút con, ví dụ nhóm hàng trước mặt hàng nếu mô hình ERP yêu cầu.
3. **Nạp đối tượng được tham chiếu trước đối tượng tham chiếu:** nhà cung cấp trước PO; khách hàng trước đơn bán; PO và GR trước hóa đơn có đối chiếu ba chứng từ.
4. **Nạp số dư và giao dịch mở theo một thiết kế kế toán thống nhất:** xác định rõ dữ liệu nào tạo subledger, dữ liệu nào tạo GL và cơ chế tự động hạch toán của ERP.
5. **Nạp giao dịch theo vòng đời:** chứng từ nguồn và trạng thái trước phải có trước chứng từ tiếp theo; không tạo hóa đơn phải trả trước khi biết số lượng nhận đã ghi nhận.
6. **Đối soát trước khi mở phụ thuộc tiếp theo:** một batch chỉ được coi là hoàn tất khi dữ liệu, liên kết và tổng kiểm soát đạt tiêu chí.

### 2.2. Phân biệt thứ tự kỹ thuật và thứ tự nghiệp vụ

Thứ tự kỹ thuật là thứ tự các bảng, API, object hoặc file được nạp để đáp ứng ràng buộc dữ liệu. Thứ tự nghiệp vụ là trình tự mà dữ liệu được tạo ra hoặc có hiệu lực trong quy trình.

Hai thứ tự có liên quan nhưng không luôn giống nhau. Ví dụ, hệ thống đích có thể cho phép nạp hóa đơn bằng API độc lập trước PO, nhưng nếu quy trình yêu cầu đối chiếu PO–GR–Invoice thì nạp như vậy có thể bỏ qua kiểm soát hoặc tạo trạng thái không đúng. Ngược lại, một số ERP cần nạp số dư tồn bằng journal chuyên dụng thay vì tạo phiếu nhận hàng thông thường.

Vì vậy, mỗi nhóm dữ liệu cần ghi rõ điều kiện phụ thuộc ở mức nghiệp vụ; ràng buộc tham chiếu ở mức kỹ thuật; API/template/import object dùng để nạp; tác động phụ khi nạp như tạo journal, cập nhật tồn, chạy workflow, phát sự kiện hay kích hoạt tích hợp; và cách kiểm soát automation trong migration.

## 3. Phân loại dữ liệu trước khi lập thứ tự

| Nhóm dữ liệu | Ví dụ ERP | Đặc điểm | Thời điểm nạp thường gặp |
|---|---|---|---|
| **Cấu trúc tổ chức** | Tenant, group, pháp nhân, chi nhánh, đơn vị kinh doanh. | Xác định phạm vi sở hữu và báo cáo. | Rất sớm. |
| **Dữ liệu tham chiếu nền tảng** | Tiền tệ, tỷ giá, quốc gia, ngôn ngữ, đơn vị tính, lịch, kỳ kế toán. | Được nhiều đối tượng khác sử dụng. | Trước dữ liệu chủ và giao dịch. |
| **Dữ liệu tài chính nền** | Chart of Accounts, dimension, cost center, tax code, payment term. | Quyết định cách phân loại và hạch toán. | Trước số dư, hóa đơn và giao dịch tài chính. |
| **Dữ liệu chủ (Master Data)** | Khách hàng, nhà cung cấp, hàng hóa, dịch vụ, nhân viên, tài sản, tài khoản ngân hàng. | Được giao dịch tham chiếu lâu dài. | Sau dữ liệu nền, trước giao dịch. |
| **Dữ liệu cấu hình vận hành** | Kho, vị trí, tuyến giao hàng, nhóm mua, workflow, danh mục giá. | Điều khiển cách xử lý giao dịch. | Trước giao dịch liên quan; có thể song song nếu độc lập. |
| **Số dư đầu kỳ** | GL opening balance, tồn kho đầu kỳ, công nợ mở, số dư ngân hàng. | Thiết lập trạng thái tại mốc cutover. | Sau master và trước khi mở giao dịch mới. |
| **Giao dịch còn mở** | PO chưa nhận đủ, SO chưa giao đủ, hóa đơn chưa thanh toán, lệnh sản xuất đang chạy. | Có trạng thái và liên kết vòng đời. | Sau dữ liệu chủ và các chứng từ tiền đề. |
| **Lịch sử giao dịch** | Hóa đơn đã thanh toán, PO đã đóng, phiếu kho cũ. | Phục vụ tra cứu, phân tích hoặc kiểm toán. | Theo quyết định archive/migrate riêng; không mặc định nạp như giao dịch đang mở. |

### 3.1. Dữ liệu tham chiếu khác dữ liệu chủ

Dữ liệu tham chiếu thường là tập giá trị chuẩn dùng chung như tiền tệ, đơn vị tính, loại thuế, điều khoản thanh toán, mã quốc gia, trạng thái hoặc phương thức giao hàng. Dữ liệu chủ mô tả đối tượng kinh doanh cụ thể như một khách hàng, nhà cung cấp, mặt hàng hoặc tài sản.

Ví dụ, trước khi nạp khách hàng, cần có quốc gia, tiền tệ, nhóm khách hàng, điều khoản thanh toán và mã thuế được phép. Trước khi nạp mặt hàng, cần có đơn vị tính, nhóm hàng, đơn vị tồn kho, phương pháp định giá và các thuộc tính phân loại.

### 3.2. Dữ liệu mở khác lịch sử đã đóng

Giao dịch mở còn có nghĩa vụ hoặc bước quy trình chưa hoàn tất. Chúng cần được chuyển với trạng thái và liên kết để ERP mới tiếp tục xử lý. Lịch sử đã đóng có thể được lưu ở kho tra cứu hoặc data warehouse nếu không cần tiếp tục chạy vòng đời trên ERP mới.

Không chuyển toàn bộ lịch sử thành chứng từ mở. Việc này có thể làm sai công nợ, tồn kho, thuế, báo cáo và trạng thái nghiệp vụ.

## 4. Xây dựng đồ thị phụ thuộc dữ liệu

### 4.1. Đồ thị phụ thuộc là gì?

Đồ thị phụ thuộc biểu diễn mỗi nhóm dữ liệu như một nút; mũi tên chỉ rằng nút nguồn phải sẵn sàng trước nút đích. Nếu A phải có trước B, ta biểu diễn bằng mũi tên A sang B.

Ví dụ:

~~~mermaid
flowchart TD
    A["Tenant / Pháp nhân"] --> B["Tiền tệ / Lịch / Kỳ kế toán"]
    A --> C["Chart of Accounts / Dimension"]
    A --> D["Kho / Vị trí"]
    B --> E["Điều khoản thanh toán / Thuế"]
    C --> F["Khách hàng / Nhà cung cấp"]
    B --> F
    D --> G["Hàng hóa / Tồn kho"]
    E --> F
    G --> H["PO / SO"]
    F --> H
    H --> I["GR / Giao hàng"]
    I --> J["Hóa đơn AP / AR"]
    C --> K["Số dư GL"]
    F --> L["Công nợ mở"]
    G --> M["Số dư tồn kho"]
    K --> N["Đối soát opening balance"]
    L --> N
    M --> N
~~~

Đây là sơ đồ khái niệm. Dự án cần bổ sung các phụ thuộc riêng như nhân viên, project, asset class, BOM, routing, bank account, tax registration, price list và dimension.

### 4.2. Quy tắc sắp xếp topo

Với đồ thị không có chu trình, có thể dùng thứ tự topo (topological order): mỗi nút chỉ được nạp khi mọi nút tiền đề của nó đã hoàn tất. Một thứ tự hợp lệ có thể có nhiều phương án; các nhóm độc lập có thể chạy song song nếu không xung đột nguồn lực hoặc dữ liệu.

Ví dụ:

~~~text
1. Tenant và pháp nhân
2. Tiền tệ, lịch, kỳ, đơn vị tính, quốc gia
3. Chart of Accounts, dimension, tax code, payment term
4. Kho, vị trí, nhóm hàng, nhóm đối tác
5. Nhà cung cấp, khách hàng, nhân viên, hàng hóa
6. Tài khoản ngân hàng, giá, tuyến giao hàng, workflow
7. Số dư đầu kỳ và các đối tượng mở
8. Giao dịch mở theo vòng đời và phụ thuộc
9. Đối soát, xác nhận và mở giao dịch mới
~~~

Thứ tự này là khung tham khảo, không phải lịch nạp cố định cho mọi sản phẩm. Có thể cần nạp trước một phần cấu hình hoặc master bổ sung sau khi tạo đối tượng nền. Điều kiện là các phụ thuộc của từng batch phải được khai báo và kiểm tra.

### 4.3. Phát hiện chu trình phụ thuộc

Nếu A cần B nhưng B lại cần A, đồ thị có chu trình. Ví dụ, một mặt hàng tham chiếu nhà cung cấp mặc định, trong khi nhà cung cấp lại tham chiếu mặt hàng ưu tiên. Không thể giải quyết bằng cách đổi thứ tự đơn giản.

Các cách xử lý thường dùng:

- Nạp bản ghi nền tối thiểu trước, sau đó cập nhật trường tham chiếu sau khi cả hai đối tượng tồn tại.
- Tách dữ liệu thành hai lượt: tạo khung master, rồi cập nhật quan hệ phụ thuộc.
- Dùng external key và staging để tạo liên kết sau.
- Dùng API hỗ trợ quan hệ tham chiếu trễ hoặc transaction theo lô nếu nền tảng cho phép.
- Điều chỉnh mô hình dữ liệu/mapping nếu quan hệ không thực sự cần thiết tại thời điểm tạo.

Không để trường bắt buộc nhận giá trị giả tùy tiện chỉ để vượt qua lỗi phụ thuộc. Nếu cần placeholder, phải có quy tắc, danh sách theo dõi và bước thay thế có kiểm soát.

## 5. Thứ tự nạp dữ liệu nền tảng và dữ liệu chủ

### 5.1. Lớp 0 – Môi trường và cấu trúc sở hữu

Trước khi nạp dữ liệu nghiệp vụ, xác nhận instance/tenant, group và mô hình pháp nhân; company code, chi nhánh và phạm vi hợp nhất; ngày bắt đầu hoạt động, múi giờ và lịch làm việc; quyền truy cập kỹ thuật, tài khoản migration và audit; môi trường, phiên bản ERP, template import và cấu hình migration.

Các giá trị này quyết định nơi dữ liệu được sở hữu và cách giao dịch được hạch toán.

### 5.2. Lớp 1 – Danh mục tham chiếu chung

Nạp và xác nhận:

- Tiền tệ, tỷ giá và quy tắc làm tròn.
- Quốc gia, tỉnh/thành, địa chỉ, timezone và ngôn ngữ.
- Đơn vị tính và quy tắc chuyển đổi đơn vị.
- Lịch, kỳ tài chính, kỳ thuế và trạng thái kỳ.
- Loại chứng từ, phương thức thanh toán/giao hàng.
- Tax code, withholding tax và mã phân loại cần dùng.
- Điều khoản thanh toán, điều kiện giao hàng và mã ngân hàng.

Một số danh mục có quan hệ cha–con hoặc ngày hiệu lực. Nạp danh mục và xác minh tính hợp lệ trước khi dùng trong master.

### 5.3. Lớp 2 – Cấu trúc kế toán và dimension

Thường bao gồm Chart of Accounts và phân nhóm tài khoản; ledger, sổ phụ, kỳ và trạng thái mở/đóng; cost center, profit center, business unit, project và dimension; quy tắc hạch toán mặc định, nhóm tài khoản khách hàng/nhà cung cấp; tài khoản kiểm soát AR/AP, tồn kho, giá vốn và thuế; cấu hình ngân hàng, tài khoản tiền và phương thức thanh toán.

Phải xác minh tài khoản kiểm soát và mapping từ hệ thống cũ sang hệ thống mới. Nếu ERP tự tạo bút toán từ subledger, không nạp thêm cùng giá trị vào GL mà không có thiết kế loại trừ.

### 5.4. Lớp 3 – Tổ chức vận hành và danh mục hàng hóa

Các đối tượng có thể gồm:

- Kho, vị trí, khu vực, bin, trạng thái chất lượng.
- Nhóm hàng, loại hàng, mặt hàng, dịch vụ và đơn vị tính theo mặt hàng.
- Nhóm nhà cung cấp, nhà cung cấp, địa chỉ, tài khoản thanh toán và điều khoản.
- Nhóm khách hàng, khách hàng, địa chỉ giao/nhận, hạn mức tín dụng.
- Nhân viên, người mua, người bán, người duyệt và nhóm phụ trách.
- Tài sản cố định, asset class, vị trí và người quản lý tài sản.
- BOM, routing, work center và resource nếu có sản xuất.
- Price list, bảng giá, chiết khấu và điều kiện mua/bán.

Không nhất thiết mọi master cùng một lớp có thể nạp song song. Ví dụ, customer cần customer group và payment term; item cần item group, base UOM và valuation class; asset cần asset class và tài khoản liên quan.

### 5.5. Lớp 4 – Cấu hình giao dịch và workflow

Trước giao dịch mở, xác nhận tuyến phê duyệt PO, hóa đơn, thanh toán, journal và điều chỉnh kho; hạn mức, dung sai, điều kiện tín dụng và kiểm soát SoD; quy tắc matching PO–GR–Invoice; quy tắc giữ chỗ, xuất kho, định giá và quản lý lô/serial; tích hợp, API, mapping, queue và endpoint theo môi trường; mẫu chứng từ, đánh số, kỳ hiệu lực và quyền sử dụng.

Nếu workflow yêu cầu user hoặc role chưa được nạp, giao dịch có thể bị treo hoặc được gán sai người duyệt. Cần xác minh user-role mapping và người chịu trách nhiệm trước khi mở giao dịch.

## 6. Thứ tự nạp số dư đầu kỳ

Số dư đầu kỳ phải được thiết kế cùng với cách ERP tạo sổ phụ và sổ cái. Không có một thứ tự duy nhất cho mọi sản phẩm, nhưng cần giải quyết rõ các nhóm:

| Nhóm số dư | Dữ liệu đầu vào | Phụ thuộc chính | Đối soát |
|---|---|---|---|
| **GL opening balance** | Số dư theo tài khoản, pháp nhân, dimension, tiền tệ và kỳ. | COA, ledger, kỳ, dimension, tỷ giá. | Tổng Nợ = Tổng Có; số dư theo trial balance nguồn. |
| **AR open items** | Hóa đơn khách hàng chưa thu, credit note, khoản ứng trước. | Customer, payment term, tax, currency, control account. | Tổng công nợ theo khách hàng khớp AR control account theo thiết kế. |
| **AP open items** | Hóa đơn nhà cung cấp chưa trả, debit/credit, ứng trước. | Supplier, payment term, currency, tax, control account. | Tổng công nợ theo nhà cung cấp khớp AP control account theo thiết kế. |
| **Inventory opening** | Mã hàng, kho/vị trí, lô/serial, số lượng và giá trị. | Item, UOM, warehouse, valuation method, kỳ. | Số lượng và giá trị tồn theo báo cáo nguồn/biên bản kiểm kê. |
| **Fixed asset opening** | Nguyên giá, khấu hao lũy kế, giá trị còn lại, ngày bắt đầu. | Asset master/class, account, depreciation book/calendar. | Sổ tài sản khớp GL và lịch khấu hao. |
| **Bank/cash opening** | Số dư tài khoản ngân hàng/quỹ và giao dịch chưa đối chiếu. | Bank account, currency, ledger, reconciliation setup. | Số dư sổ khớp sao kê/biên bản xác nhận. |
| **WIP/production opening** | Lệnh sản xuất đang chạy, nguyên liệu đã xuất, công đoạn và chi phí dở dang. | Item, BOM, routing, work center, cost method. | Số lượng và giá trị WIP khớp báo cáo sản xuất/kế toán. |

### 6.1. Tránh ghi nhận trùng AR/AP giữa subledger và GL

Có hai cách thiết kế thường gặp:

**Cách A – Nạp chi tiết subledger để ERP tự sinh bút toán kiểm soát:** nạp từng open item AR/AP bằng chức năng migration phù hợp; ERP tạo hoặc liên kết bút toán control account. Khi đó GL opening phải loại trừ phần control account đã được sinh từ subledger, hoặc dùng quy trình riêng được sản phẩm hỗ trợ.

**Cách B – Nạp số dư GL tổng hợp và lưu chi tiết công nợ ở kho tra cứu/đối soát:** chỉ dùng khi nghiệp vụ cho phép và dự án không cần tiếp tục thu/chi từng hóa đơn trong ERP mới. Nếu vẫn cần quản lý từng hóa đơn, không thể chỉ nạp số tổng rồi kỳ vọng ERP tự biết lịch thanh toán.

Không kết hợp cả hai cách mà không có điều chỉnh. Nếu nạp AP open items 500 triệu và đồng thời nạp GL AP control account 500 triệu theo cách ERP tự post, sổ có thể thành 1 tỷ.

### 6.2. Tránh ghi nhận trùng tồn kho và GL tồn

Nếu phiếu nhập số dư tồn tạo bút toán kế toán tự động, GL opening không được nạp lại giá trị tồn kho tương ứng. Nếu ERP dùng journal tổng hợp độc lập, cần quy định rõ cách liên kết số lượng và giá trị với inventory subledger.

Đối soát ít nhất theo pháp nhân, kho, mã hàng, vị trí và lô/serial nếu có; đơn vị tính chuẩn và quy đổi; số lượng, đơn giá/giá trị và currency; tài khoản tồn kho và tài khoản điều chỉnh; mốc thời gian snapshot và giao dịch phát sinh sau snapshot.

### 6.3. Ngày cutover và mốc số dư

Mọi số dư cần cùng một mốc thời gian hoặc có quy tắc delta rõ. Ví dụ, nếu tồn kho được chốt lúc 23:00 ngày 30/06 nhưng công nợ được trích lúc 00:30 ngày 01/07, giao dịch trong khoảng này phải được xác định thuộc snapshot hay delta.

Ghi rõ ngày/giờ chốt theo timezone của pháp nhân; giao dịch nào được tính vào số dư đầu kỳ; giao dịch nào bị khóa, hoãn hoặc nạp delta; cách xử lý chứng từ đang dở dang; người xác nhận mốc dữ liệu và biên bản cutover.

## 7. Thứ tự nạp giao dịch còn mở

Giao dịch còn mở phải giữ được trạng thái để tiếp tục vòng đời trong ERP mới. Thứ tự nạp phụ thuộc loại chứng từ và cách mô hình hóa của ERP.

### 7.1. Mua hàng – Procure to Pay

Một trình tự khái niệm:

1. Nhà cung cấp, mặt hàng/dịch vụ, đơn vị, tiền tệ, điều khoản và thuế.
2. PO còn mở với số lượng/giá trị ban đầu, đã nhận, đã lập hóa đơn và còn lại.
3. Phiếu nhận hàng đã phát sinh nhưng chưa hoàn tất xử lý, nếu cần chuyển tiếp.
4. Hóa đơn AP chưa ghi sổ hoặc đã ghi nhận một phần theo mô hình được chọn.
5. Khoản thanh toán/ứng trước chưa phân bổ và liên kết đối chiếu.

Không nạp lại toàn bộ PO đã đóng nếu không cần tiếp tục xử lý. Với PO đã nhận một phần, phải xác định số lượng còn mở, số đã nhận, số đã lập hóa đơn và các GR chưa hóa đơn để không tạo nghĩa vụ hai lần.

### 7.2. Bán hàng – Order to Cash

Một trình tự khái niệm:

1. Khách hàng, địa chỉ, hạn mức, tiền tệ, điều khoản và bảng giá.
2. SO còn mở với số lượng đặt, đã giao, đã lập hóa đơn và còn lại.
3. Giao hàng đã xác nhận nhưng chưa lập hóa đơn, hoặc đang chờ xác nhận theo thiết kế.
4. Hóa đơn AR chưa thu hoặc credit note chưa xử lý.
5. Khoản thu chưa phân bổ, tiền đặt cọc và đối chiếu ngân hàng.

Phải xác định liệu ERP mới cần tiếp tục xử lý shipment/delivery đã tạo ở hệ thống cũ hay chỉ cần chuyển phần còn mở. Không tạo lại đơn hàng đầy đủ nếu một phần đã giao và đã xuất hóa đơn.

### 7.3. Kho và chuyển kho

- Nạp kho, vị trí, item, UOM, lot/serial và trạng thái chất lượng trước.
- Nạp số dư tồn tại mốc cutover.
- Chuyển các giao dịch chuyển kho đang mở theo trạng thái nguồn/đích.
- Đối soát hàng đang vận chuyển (in-transit), hàng kiểm tra chất lượng và hàng bị giữ.
- Không nạp đồng thời số dư ở kho gửi và kho nhận cho cùng một lô hàng đang vận chuyển nếu thiết kế yêu cầu chỉ ghi nhận một vị trí in-transit.

### 7.4. Sản xuất và WIP

Nếu ERP mới tiếp tục xử lý lệnh sản xuất đang chạy, cần nạp:

1. Item, BOM, routing, work center, calendar và cost setup.
2. Lệnh sản xuất, phiên bản BOM/routing có hiệu lực.
3. Nguyên liệu đã xuất, số lượng đã hoàn thành, phế phẩm và công đoạn còn lại.
4. WIP và chi phí dở dang theo quy tắc định giá.
5. Lệnh phụ thuộc, nhu cầu vật tư và lịch sản xuất còn lại.

Nếu không thể chuyển trạng thái lệnh đang chạy một cách tin cậy, cần chốt/đóng lệnh ở hệ thống cũ và nạp số dư WIP/đầu kỳ theo phương án được kế toán và sản xuất phê duyệt. Không vừa nạp WIP tổng hợp vừa nạp toàn bộ lệnh mở có cùng giá trị.

### 7.5. Tài sản cố định và ngân hàng

Tài sản cố định cần master asset, class, ngày đưa vào sử dụng, nguyên giá, khấu hao lũy kế, giá trị còn lại, phương pháp và kỳ khấu hao. Nạp asset master trước opening value và lịch khấu hao.

Ngân hàng cần bank account, currency, GL mapping và cấu hình đối chiếu trước số dư. Giao dịch chưa đối chiếu cần giữ reference, ngày, số tiền, trạng thái và liên kết sao kê để tiếp tục reconcile.

## 8. Lập ma trận thứ tự nạp theo batch

### 8.1. Ma trận mẫu

| Batch | Nhóm dữ liệu | Tiền đề phải đạt | Kiểm tra đầu vào | Đầu ra/điều kiện hoàn tất |
|---|---|---|---|---|
| B00 | Tenant, pháp nhân, tổ chức | Môi trường và mô hình triển khai đã duyệt | Mã pháp nhân, timezone, currency | Tổ chức và phạm vi dữ liệu tồn tại đúng. |
| B01 | Danh mục tham chiếu | B00 | Currency, UOM, tax, calendar, payment term | Mã tham chiếu hợp lệ và không trùng. |
| B02 | Kế toán và dimension | B00, B01 | COA, ledger, cost center, account mapping | Trial balance mapping và control account được xác nhận. |
| B03 | Kho và cấu hình vận hành | B00, B01 | Warehouse, location, inventory status | Kho/vị trí và rule vận hành sẵn sàng. |
| B04 | Master đối tác | B00, B01, B02 | Customer, supplier, bank/payment data | Định danh duy nhất, nhóm và điều khoản hợp lệ. |
| B05 | Master sản phẩm/tài sản | B00, B01, B02, B03 | Item, service, asset, UOM, valuation | Quan hệ master và thuộc tính kế toán hợp lệ. |
| B06 | Workflow và tích hợp | B02–B05 theo phụ thuộc | Role, approval, API mapping, endpoint | Luồng và quyền đã test, outbound ở chế độ kiểm soát. |
| B07 | Số dư đầu kỳ | B01–B06 | GL, AR/AP, inventory, asset, bank, WIP | Tổng kiểm soát và đối soát đạt. |
| B08 | Giao dịch mở P2P/O2C | B04–B07 tùy loại chứng từ | PO, SO, GR, delivery, invoice, payment | Trạng thái và liên kết vòng đời đúng. |
| B09 | Giao dịch mở kho/sản xuất | B03, B05, B07 | Transfer, lot/serial, WIP, production order | Số lượng/giá trị và trạng thái khớp. |
| B10 | Delta và xác nhận cuối | Các batch trước đã đạt | Giao dịch phát sinh sau snapshot | Delta được nạp, đối soát, ký và mở giao dịch. |

Các batch có thể chia nhỏ hơn theo pháp nhân, phân hệ, địa điểm hoặc wave. Nếu B04 có hàng trăm nghìn đối tác, có thể tách theo nhóm nhưng phải duy trì cùng quy tắc khóa và mapping.

### 8.2. Xác định điều kiện vào/ra cho mỗi batch

Mỗi batch nên có batch ID, phạm vi pháp nhân, ngày dữ liệu và phiên bản mapping; danh sách nguồn, bộ lọc, số bản ghi dự kiến và tổng kiểm soát; danh sách dependency và batch tiền đề; quy tắc biến đổi, default, reject và quarantine; công cụ/API/template và thứ tự trong batch; người thực hiện, người xác nhận và cửa sổ nạp; số bản ghi thành công/thất bại/bỏ qua, lỗi theo mã; đối soát, bằng chứng và điều kiện được phép chạy batch tiếp theo.

Không đánh dấu batch hoàn tất chỉ vì job trả trạng thái success. Cần kiểm tra bản ghi đích, quan hệ tham chiếu, số lượng và tổng giá trị.

## 9. Khóa định danh và mapping giữa hệ thống cũ – mới

### 9.1. Duy trì khóa nguồn

Mỗi bản ghi nên giữ source system ID và source record ID; target ERP ID sau khi tạo; external key hoặc migration reference ổn định; mapping version, batch ID và thời điểm nạp; trạng thái xử lý, lỗi và số lần retry.

Không dựa vào tên hiển thị để liên kết. Hai nhà cung cấp có thể cùng tên; một khách hàng có thể đổi tên; mã hàng có thể được tái sử dụng ở hệ thống cũ.

### 9.2. Mapping khóa tham chiếu

| Đối tượng nguồn | Source key | Target key | Cách kiểm tra |
|---|---|---|---|
| Nhà cung cấp | SUP-00871 | V-00128 | Mã số thuế/định danh và pháp nhân sở hữu. |
| Mặt hàng | ITM-00104 | ITEM-00088 | Mã quy đổi, UOM, nhóm hàng và thuộc tính. |
| Kho | WH-A01 | K01 | Company, địa điểm và chức năng kho. |
| Tài khoản | 5111-OLD | 511100 | COA mapping và bản chất tài khoản. |
| PO | P-2025-00318 | PO-1042 | Source reference, nhà cung cấp và trạng thái. |

Mapping phải có người sở hữu nghiệp vụ xác nhận. Không tự động ghép theo tên gần giống nếu kết quả ảnh hưởng công nợ, tài sản, thuế hoặc sổ cái.

### 9.3. Nạp lại an toàn

Migration có thể phải chạy lại do lỗi kết nối hoặc sửa dữ liệu. Thiết kế cần batch ID và external key ổn định; upsert có kiểm soát cho master nếu được phép; chặn tạo bản ghi mới khi source key đã được nạp; tách retry kỹ thuật khỏi thay đổi dữ liệu nguồn; ghi lại payload hash/version để phát hiện cùng key nhưng nội dung khác; có quy trình xử lý bản ghi đích đã tạo một phần.

Không dùng thao tác xóa toàn bộ rồi nạp lại ở môi trường có giao dịch phát sinh nếu chưa có phê duyệt và backup; cách này có thể phá liên kết và audit trail.

## 10. Kiểm tra chất lượng trước khi nạp

Trước khi gửi dữ liệu vào ERP, chạy profiling và validation ở staging:

| Kiểm tra | Ví dụ | Hành động |
|---|---|---|
| Bắt buộc | Nhà cung cấp thiếu pháp nhân hoặc currency. | Reject/quarantine và yêu cầu bổ sung. |
| Định dạng | Ngày sai, số tiền không hợp lệ, mã vượt độ dài. | Chuẩn hóa theo quy tắc đã duyệt hoặc reject. |
| Tham chiếu | PO trỏ đến supplier không có trong mapping. | Chặn batch phụ thuộc; xử lý supplier trước. |
| Duy nhất | Hai khách hàng trùng mã số thuế trong cùng phạm vi. | Duplicate review, không tự gộp. |
| Miền giá trị | UOM hoặc tax code không tồn tại. | Mapping sang mã được duyệt hoặc reject. |
| Quan hệ | Dòng PO có item nhưng header không có company hợp lệ. | Chặn bản ghi và báo lỗi quan hệ. |
| Ngày hiệu lực | Payment term hoặc tax registration hết hiệu lực. | Xác minh ngày giao dịch và rule áp dụng. |
| Tổng kiểm soát | Tổng dòng, số lượng hoặc giá trị không khớp file nguồn. | Dừng nạp để điều tra. |

### 10.1. Không tự điền giá trị mặc định để làm sạch lỗi

Default chỉ được dùng khi có quy tắc được duyệt. Ví dụ, gán tất cả khách hàng thiếu payment term thành NET30 có thể làm sai hạn thanh toán và tuổi nợ. Nếu cần default, ghi trường nào được phép default; giá trị và căn cứ nghiệp vụ; phạm vi bản ghi áp dụng; người phê duyệt; cách nhận diện và sửa các bản ghi đã default.

### 10.2. Reject, quarantine và warning

- **Reject:** bản ghi không thể nạp an toàn, ví dụ thiếu khóa bắt buộc hoặc tham chiếu không hợp lệ.
- **Quarantine:** cần người xác minh, ví dụ nghi trùng đối tác hoặc mapping mơ hồ.
- **Warning:** có thể nạp nhưng cần theo dõi, ví dụ địa chỉ thiếu trường phụ không bắt buộc.

Không biến warning thành reject một cách tùy tiện, cũng không hạ lỗi tham chiếu hoặc số dư thành warning để đạt tỷ lệ nạp cao.

## 11. Nạp thử và kiểm soát theo từng vòng

Một kế hoạch migration thường có nhiều vòng:

1. **Mock load 1:** xác minh mapping, schema, dependency và lỗi chất lượng.
2. **Mock load 2:** đo hiệu năng, kiểm tra batch size, đối soát và xử lý retry.
3. **Dress rehearsal:** chạy gần giống cutover thật, gồm freeze, snapshot, full load, delta, đối soát và ký.
4. **Production cutover:** chạy theo runbook được duyệt, có điểm dừng và người quyết định.
5. **Post-cutover validation:** kiểm tra giao dịch đầu tiên, báo cáo, tích hợp và xác nhận vận hành.

Mỗi vòng phải dùng mapping version và dữ liệu snapshot được định danh. Khi mapping đổi, cần ghi rõ batch nào phải chạy lại và ảnh hưởng đến kết quả đã ký.

### 11.1. Kiểm soát số bản ghi

Theo từng batch, ghi tổng số bản ghi nguồn trong phạm vi; số hợp lệ trước nạp; số tạo mới, cập nhật, bỏ qua hợp lệ; số reject/quarantine; số bản ghi đích được xác minh; số tham chiếu không tìm thấy; tổng số lượng/giá trị kiểm soát nếu áp dụng.

Tỷ lệ thành công không nên chỉ là “số API trả 200”. Cần đối chiếu với dữ liệu đích và quy tắc nghiệp vụ.

## 12. Nạp delta và xử lý giao dịch phát sinh trong cutover

Giữa lần trích xuất cuối và thời điểm mở ERP mới, hệ thống cũ có thể tiếp tục phát sinh giao dịch. Dự án phải xác định:

- **Freeze time:** thời điểm dừng nhập liệu ở hệ thống cũ.
- **Extract time:** thời điểm snapshot từng nhóm dữ liệu.
- **Load time:** thời điểm nạp vào ERP mới.
- **Delta window:** khoảng thời gian giao dịch mới phát sinh cần nạp bổ sung.
- **Reconciliation cutoff:** mốc chốt số liệu dùng để ký.

### 12.1. Phương pháp delta

- **Timestamp-based:** lấy bản ghi có thời gian cập nhật sau mốc snapshot; cần xử lý timezone, cập nhật lùi ngày và đồng hồ hệ thống.
- **Change log/CDC:** lấy thay đổi theo log giao dịch hoặc cơ chế capture; cần xác nhận thứ tự, transaction boundary và khả năng replay.
- **Business document list:** đối chiếu danh sách chứng từ phát sinh trong khoảng cutover; phù hợp khi số lượng vừa phải và cần xác nhận nghiệp vụ.

Không chỉ lấy bản ghi tạo mới. Một PO cũ có thể được nhận thêm hàng hoặc thay đổi trạng thái sau snapshot; cần chuyển delta cập nhật, không tạo PO mới.

### 12.2. Xử lý giao dịch đang chạy

Với chứng từ ở trạng thái nháp, chờ duyệt, đang gửi tích hợp hoặc đang hạch toán:

1. Xác định trạng thái tại freeze time.
2. Quyết định hoàn tất ở hệ thống cũ, hủy, hay chuyển sang ERP mới.
3. Nếu chuyển, xác định dữ liệu và liên kết tối thiểu để tiếp tục.
4. Ngăn cùng giao dịch được xử lý ở cả hai hệ thống.
5. Đối soát giao dịch phát sinh trong delta window.

Một giao dịch đang ở giữa bước gửi API có thể đã được hệ thống ngoài xử lý dù hệ thống nguồn chưa nhận phản hồi. Cần tra cứu theo external reference trước khi gửi lại.

## 13. Đối soát sau nạp

Đối soát không chỉ là so số dòng. Cần ba lớp:

### 13.1. Đối soát cấu trúc

- Số lượng bản ghi theo loại, pháp nhân, trạng thái.
- Mã nguồn–mã đích và tỷ lệ mapping.
- Quan hệ cha–con, khóa ngoại và tham chiếu.
- Bản ghi reject/quarantine và lý do.

### 13.2. Đối soát nghiệp vụ

- PO/SO: tổng đặt, đã nhận/đã giao, đã lập hóa đơn và còn mở.
- Kho: số lượng theo item, warehouse, location, lot/serial và trạng thái.
- AR/AP: tổng theo đối tác, hóa đơn, hạn thanh toán và khoản ứng trước.
- Tài sản: nguyên giá, khấu hao lũy kế, giá trị còn lại.
- Sản xuất: lệnh mở, WIP, nguyên liệu đã xuất và sản lượng còn lại.
- Ngân hàng: số dư, giao dịch chưa đối chiếu và tham chiếu sao kê.

### 13.3. Đối soát tài chính

- Trial balance và tổng Nợ/Có.
- AR/AP subledger so với control account.
- Inventory valuation so với GL inventory account.
- Fixed asset register so với GL.
- Bank/cash ledger so với số dư xác nhận.
- WIP/production account so với báo cáo sản xuất.

Sai lệch phải có amount, currency, account, entity, nguyên nhân, owner và quyết định. Không dùng bút toán điều chỉnh tổng hợp để che một lỗi mapping chưa được xử lý.

### 13.4. Điều kiện sign-off

Mỗi miền dữ liệu có owner xác nhận:

- Phạm vi và mốc dữ liệu đúng.
- Batch hoàn tất, lỗi còn lại được phân loại.
- Số lượng, giá trị và quan hệ đạt ngưỡng đã duyệt.
- Giao dịch mở có thể tiếp tục vòng đời.
- Các control account/subledger không bị ghi nhận trùng.
- Bằng chứng và mapping version được lưu.

## 14. Xử lý lỗi và phụ thuộc chưa sẵn sàng

| Lỗi | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| Supplier not found | Batch supplier chưa nạp hoặc mapping sai. | Dừng batch PO/AP liên quan, xử lý supplier và chạy lại có kiểm soát. |
| Invalid UOM | UOM chưa tồn tại hoặc quy đổi không hợp lệ. | Nạp UOM/đổi mapping, xác minh số lượng quy đổi. |
| Account invalid | COA/dimension chưa có hoặc không hiệu lực. | Xác nhận mapping với finance, nạp nền kế toán rồi chạy lại. |
| Duplicate key | Nạp lặp hoặc khóa nguồn không ổn định. | Tra cứu target record, không tạo mới; xử lý theo idempotency. |
| Parent missing | Nạp con trước cha. | Sắp xếp lại dependency hoặc dùng hai lượt tạo–liên kết. |
| Open period missing | Kỳ chưa mở hoặc ngày giao dịch ngoài phạm vi. | Xác nhận lịch cutover và chính sách kỳ; không tự mở kỳ. |
| Control account mismatch | Nạp cả subledger và GL trùng hoặc mapping sai. | Dừng sign-off, truy nguồn số dư và điều chỉnh theo thiết kế được duyệt. |
| Quantity/value mismatch | Sai UOM, lot, valuation hoặc delta. | Đối chiếu nguồn, mapping, snapshot và sổ đích. |

### 14.1. Retry và idempotency cho migration

Mỗi bản ghi hoặc batch cần khóa ổn định. Khi job timeout:

1. Tra cứu batch ID và external key trong ERP.
2. Phân biệt bản ghi chưa tạo, đã tạo đầy đủ hay tạo một phần.
3. Nếu đã tạo, lấy target ID và cập nhật mapping.
4. Nếu chưa tạo, retry với cùng khóa.
5. Nếu cùng khóa nhưng payload khác, đưa vào điều tra; không tự ghi đè.
6. Ghi log retry và số lượng bản ghi được tạo/cập nhật.

Không chạy lại toàn bộ batch chỉ vì một số bản ghi lỗi nếu thao tác nạp không idempotent. Tách danh sách lỗi và xử lý phần chưa thành công.

## 15. Ví dụ thực hành: nạp dữ liệu cho pháp nhân A

Doanh nghiệp triển khai ERP cho pháp nhân A với một kho K01. Dữ liệu cutover được chốt tại 23:00 ngày 30/06. Nhóm cần nạp:

- Chart of Accounts, kỳ kế toán tháng 7, currency VND và UOM chiếc.
- Nhà cung cấp NCC-017 và khách hàng CUS-022.
- Mặt hàng HH-01, nhóm hàng FG, kho K01 và vị trí A-01.
- PO-1042 còn mở 10 chiếc; chưa nhận hàng.
- SO-2055 còn mở 6 chiếc; chưa giao hàng.
- Một hóa đơn AP INV-088 đã nhận nhưng chưa ghi sổ, tham chiếu NCC-017 và PO-1042.
- Tồn kho đầu kỳ HH-01 là 20 chiếc, giá trị theo báo cáo inventory valuation nguồn là 2.000.000 VND.
- GL opening balance có tài khoản tồn kho và AP control account; số liệu chi tiết AP open item cũng cần được chuyển để tiếp tục thanh toán.

**Yêu cầu:**

1. Sắp xếp thứ tự nạp từ dữ liệu nền đến giao dịch.
2. Xác định các phụ thuộc của PO-1042, SO-2055 và INV-088.
3. Nêu cách tránh ghi nhận trùng tồn kho giữa inventory opening và GL.
4. Nêu cách tránh ghi nhận trùng công nợ AP giữa open item và GL control account.
5. Liệt kê các đối soát bắt buộc trước khi mở ERP cho giao dịch mới.

### 15.1. Hướng tự đối chiếu

Thứ tự khái niệm:

1. Pháp nhân A, timezone và mốc cutover.
2. Currency VND, kỳ kế toán tháng 7, UOM chiếc, tax/payment reference cần thiết.
3. Chart of Accounts, ledger, dimension và mapping control account.
4. Kho K01, vị trí A-01, nhóm hàng FG và cấu hình tồn/định giá.
5. Supplier NCC-017, customer CUS-022 và item HH-01.
6. Role, workflow, điều khoản thanh toán và các cấu hình giao dịch liên quan.
7. Inventory opening 20 chiếc và giá trị 2.000.000 VND; nạp theo cơ chế tạo subledger/journal đã chọn.
8. GL opening balance với phần tồn kho và AP control account được xử lý theo thiết kế không trùng.
9. PO-1042, SO-2055 và hóa đơn AP INV-088 theo đúng trạng thái và tham chiếu.
10. Đối soát số dư, trạng thái mở, khóa tham chiếu và ký xác nhận.

PO-1042 cần NCC-017, HH-01, UOM chiếc, pháp nhân A, currency, payment term và kho nhận nếu có. SO-2055 cần CUS-022, HH-01, UOM, kho xuất, điều khoản bán và giá. INV-088 cần supplier, currency, kỳ/ngày hợp lệ, tài khoản và PO-1042; nếu quy trình đối chiếu nhận hàng bắt buộc, cần GR tương ứng hoặc phải giữ trạng thái chờ xử lý thay vì ghi sổ.

Inventory opening có thể tự sinh journal tồn kho. Khi đó GL opening phải loại trừ phần tài khoản tồn đã sinh, hoặc dùng cơ chế tổng hợp được thiết kế. Tương tự, nếu AP open item tạo bút toán AP control account, không nạp lại cùng số dư control account vào GL.

Đối soát cần có số lượng/giá trị tồn theo item–warehouse–location, trial balance, AP theo supplier và invoice, PO còn mở, SO còn mở, liên kết chứng từ, kỳ kế toán, tổng Nợ/Có và báo cáo control account.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Nạp giao dịch trước master | Lỗi tham chiếu, giá trị mặc định sai hoặc mất liên kết. | Xây dependency graph và điều kiện vào batch. |
| Chỉ dựa vào thứ tự phân hệ | Bỏ sót phụ thuộc chéo như COA, UOM, tax, warehouse. | Phân tích theo đối tượng và khóa tham chiếu. |
| Nạp mọi lịch sử như giao dịch mở | Công nợ/tồn và nghĩa vụ bị ghi nhận lại. | Phân loại open, closed, archive và migrate. |
| Nạp GL cùng subledger mà không loại trừ | Ghi nhận trùng AR/AP/tồn kho. | Chốt một phương pháp opening và đối soát control account. |
| Không giữ source key | Không truy được bản ghi nguồn và khó retry. | Lưu external key, target ID và mapping version. |
| Dùng tên để ghép master | Gộp nhầm khách hàng/nhà cung cấp. | Dùng khóa định danh và review ngoại lệ. |
| Nạp con trước cha rồi tự điền placeholder | Liên kết sai và dữ liệu giả tồn tại lâu dài. | Tách hai lượt tạo–liên kết, quản lý placeholder nếu thực sự cần. |
| Không xác định freeze time | Delta thiếu hoặc giao dịch bị nạp hai lần. | Chốt mốc, timezone và danh sách delta. |
| Chỉ kiểm tra job success | Bản ghi thiếu hoặc quan hệ sai vẫn lọt. | Đối soát target, số lượng, giá trị và tham chiếu. |
| Retry toàn batch mù quáng | Tạo trùng master/giao dịch. | Idempotency, batch ledger và retry phần lỗi. |

## 17. Checklist thứ tự nạp và xác nhận migration

### Trước khi nạp

- [ ] Đã phân loại master, reference, opening balance, open transaction và history.
- [ ] Đã lập đồ thị phụ thuộc, xác định cha–con và chu trình.
- [ ] Đã chốt source key, target key, external reference và mapping version.
- [ ] Đã xác định ngày/giờ cutover, timezone, freeze và delta window.
- [ ] Đã thống nhất cách nạp AR/AP, inventory, GL, asset, bank và WIP không trùng.
- [ ] Đã kiểm tra dữ liệu staging, khóa duy nhất, tham chiếu, ngày hiệu lực và tổng kiểm soát.
- [ ] Đã có batch plan, owner, người duyệt, điều kiện vào/ra và phương án retry.

### Trong khi nạp

- [ ] Chỉ chạy batch khi các dependency đã đạt.
- [ ] Theo dõi số tạo mới/cập nhật/reject/quarantine và lỗi tham chiếu.
- [ ] Lưu batch ID, mapping version, source key và target ID.
- [ ] Không retry mù quáng; kiểm tra trạng thái trước khi gửi lại.
- [ ] Đối soát từng batch trước khi mở batch phụ thuộc.

### Sau khi nạp

- [ ] Master và reference có đủ, đúng pháp nhân và đúng khóa.
- [ ] Số dư GL, AR/AP, tồn kho, tài sản, ngân hàng và WIP được đối soát.
- [ ] Giao dịch mở giữ đúng trạng thái, số lượng còn lại và quan hệ chứng từ.
- [ ] Delta window không bỏ sót hoặc nạp trùng giao dịch.
- [ ] Control account khớp subledger theo thiết kế.
- [ ] Báo cáo, quyền, workflow và tích hợp được kiểm tra.
- [ ] Data owner/finance/process owner ký xác nhận theo miền.
- [ ] Có bằng chứng, mapping, reject log, quyết định ngoại lệ và biên bản cutover.

**Đầu ra cần đạt:** một dependency graph, ma trận batch có điều kiện vào/ra, mapping khóa nguồn–đích, thứ tự nạp master và giao dịch, phương pháp opening balance không ghi nhận trùng, kế hoạch delta và bộ đối soát. Khi mọi batch được nạp theo đúng tiền đề và có bằng chứng xác nhận, ERP mới có thể tiếp tục xử lý giao dịch trên dữ liệu nhất quán.
