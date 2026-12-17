# Mapping hệ thống tài khoản và chiều phân tích

## 1. Vì sao phải mapping tài khoản và chiều phân tích khi triển khai ERP?

Khi chuyển sang ERP mới, doanh nghiệp thường phải chuyển dữ liệu từ nhiều hệ thống có cấu trúc tài khoản và cách phân loại quản trị khác nhau. Một hệ thống cũ có thể dùng tài khoản riêng cho từng phòng ban hoặc dòng sản phẩm; ERP mới có thể gom các tài khoản có cùng bản chất vào một tài khoản chuẩn và lưu phòng ban, sản phẩm, khu vực ở các chiều phân tích. Nếu chỉ đổi mã tài khoản mà bỏ qua các chiều này, báo cáo tổng hợp có thể đúng tổng số nhưng mất khả năng phân tích; nếu giữ nguyên mọi mã cũ, chart of accounts mới có thể trở nên rời rạc và khó kiểm soát.

**Mapping hệ thống tài khoản (chart of accounts mapping)** là việc xác định tài khoản nguồn tương ứng với tài khoản đích theo bản chất kinh tế, cách trình bày và yêu cầu báo cáo. **Mapping chiều phân tích (analytical dimension mapping)** là việc chuyển các thuộc tính quản trị đi kèm giao dịch, như cost center, profit center, segment, product, channel, region, project hoặc intercompany partner, sang cấu trúc và mã được ERP mới sử dụng.

Hai việc này phải được thiết kế cùng nhau. Tài khoản cho biết giao dịch được phân loại vào nhóm tài sản, nợ phải trả, vốn chủ, doanh thu, chi phí hoặc nhóm khác theo chart đã duyệt. Chiều phân tích giải thích giao dịch thuộc đơn vị, hoạt động, sản phẩm, khách hàng, địa điểm hoặc trách nhiệm quản trị nào. Một dòng hạch toán có thể dùng một tài khoản GL nhưng mang nhiều chiều phân tích; cũng có thể một tài khoản nguồn được ánh xạ sang tài khoản đích khác nhau tùy pháp nhân, loại giao dịch hoặc điều kiện nghiệp vụ đã xác định.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — mapping cần được thực hiện từ profiling dữ liệu nguồn, thiết kế chart và dimension, làm sạch, migration, tích hợp, SIT/UAT đến đối soát sau cutover.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt chart of accounts, tài khoản GL, account determination và chiều phân tích.
2. Phân tích tài khoản nguồn theo bản chất kinh tế và yêu cầu báo cáo đích.
3. Thiết kế crosswalk một-một, nhiều-một và một-nhiều có điều kiện.
4. Mapping cost center, profit center, segment, product, region, channel, project và intercompany.
5. Xây dựng quy tắc default, derive, reject và xử lý ngoại lệ.
6. Đối soát số dư, phát sinh, Nợ/Có và dữ liệu phân tích sau migration.
7. Lập hồ sơ mapping có owner, version, hiệu lực, phê duyệt và bằng chứng kiểm thử.

## 2. Các khái niệm phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Chart of accounts (CoA) | Danh mục và cấu trúc tài khoản được dùng để ghi nhận và báo cáo | COA-VN, COA-GROUP |
| G/L account | Tài khoản tổng hợp ghi nhận giá trị kế toán | Tiền gửi ngân hàng, phải thu, doanh thu bán hàng |
| Account group/class | Nhóm tài khoản theo bản chất hoặc cách quản lý | Tài sản, nợ phải trả, doanh thu, chi phí |
| Account determination | Quy tắc chọn tài khoản từ sự kiện nghiệp vụ và các thuộc tính liên quan | Nhập kho xác định tài khoản tồn kho và hàng nhận chưa hóa đơn |
| Source account | Tài khoản trong hệ thống cũ | 6210 — chi phí nguyên vật liệu theo ví dụ |
| Target account | Tài khoản trong ERP mới | 510200 — giá vốn/nguyên vật liệu theo ví dụ |
| Dimension | Thuộc tính phân tích gắn với dòng giao dịch hoặc số dư | Cost center, profit center, segment |
| Dimension member/value | Một giá trị trong dimension | CC-MFG-HN, PC-PROD-HN |
| Mapping/crosswalk | Bảng hoặc quy tắc chuyển mã nguồn sang mã đích | CC-HN-01 → CC-MFG-HN |
| Derivation rule | Quy tắc xác định giá trị đích từ các trường khác | Plant + product line → profit center |
| Default value | Giá trị mặc định được phép khi thiếu thông tin theo điều kiện | Segment = SHARED cho chi phí dùng chung đã duyệt |

**Mapping CoA không đồng nghĩa với account determination.** Mapping CoA thường chuyển số dư hoặc tài khoản đã có từ hệ thống nguồn sang chart đích. Account determination chọn tài khoản khi một giao dịch mới phát sinh trong ERP, dựa trên cấu hình và dữ liệu nghiệp vụ. Cả hai phải nhất quán, nhưng được thiết kế và kiểm thử ở các thời điểm khác nhau.

**Dimension không phải tài khoản phụ.** Cost center hoặc profit center có thể được dùng để phân tích một dòng chi phí/doanh thu mà không cần tạo một tài khoản GL mới cho từng phòng ban. Việc dùng tài khoản hay dimension phải theo thiết kế báo cáo, kiểm soát và khả năng của ERP.

## 3. Xác định mục tiêu và nguyên tắc mapping

Trước khi lập bảng crosswalk, cần thống nhất kết quả mong muốn:

- Báo cáo pháp nhân có cần giữ nguyên cách trình bày theo chart địa phương không?
- Tập đoàn cần chart hợp nhất (group chart) hoặc mapping lên hệ thống consolidation nào?
- Báo cáo quản trị cần phân tích theo phòng ban, sản phẩm, khu vực, kênh hay dự án?
- Dữ liệu lịch sử cần giữ chi tiết tới mức tài khoản và dimension nào?
- Những tài khoản nào là tài khoản kiểm soát, tài khoản đối chiếu hoặc tài khoản chỉ dùng cho migration?
- Chiều nào bắt buộc theo tài khoản, pháp nhân, loại chứng từ hoặc quy trình?
- Có cần lưu mã nguồn cũ trên chứng từ đích để tra cứu và kiểm toán?

### 3.1. Nguyên tắc thiết kế

1. **Theo bản chất kinh tế:** ánh xạ dựa trên nội dung giao dịch, không chỉ dựa vào tên hoặc số mã.
2. **Theo yêu cầu báo cáo:** bảo đảm báo cáo pháp nhân và báo cáo tập đoàn vẫn phân loại đúng.
3. **Giữ được khả năng truy vết:** lưu source account, source dimension, batch và mapping version khi cần.
4. **Không làm mất chi tiết vô tình:** chỉ gom nhiều tài khoản/giá trị khi chủ dữ liệu chấp nhận mức tổng hợp.
5. **Không tạo chi tiết giả:** không tự suy đoán cost center, segment hoặc project khi nguồn không đủ căn cứ.
6. **Có hiệu lực theo thời gian:** mapping phải xác định ngày bắt đầu/kết thúc hoặc version áp dụng.
7. **Có chủ sở hữu và phê duyệt:** kế toán chịu trách nhiệm nội dung CoA; chủ quy trình chịu trách nhiệm dimension nghiệp vụ.
8. **Kiểm thử cả nhánh hợp lệ và không hợp lệ:** giá trị thiếu, không có mapping, tài khoản inactive hoặc dimension hết hiệu lực phải được xử lý rõ.

### 3.2. Nguyên tắc bảo toàn số liệu

Mapping không được làm thay đổi tổng giá trị kế toán ngoài các biến đổi đã được phê duyệt như quy đổi tiền tệ, làm tròn hoặc phân bổ có căn cứ. Đối với mỗi pháp nhân, sổ và kỳ:

- Tổng Nợ phải bằng tổng Có trước và sau migration.
- Số dư theo nhóm tài khoản phải được đối chiếu.
- Số dư đầu kỳ và phát sinh cần được kiểm tra riêng.
- Tài khoản kiểm soát phải khớp với subledger tương ứng.
- Phân tích theo dimension phải đối chiếu được với tổng tài khoản.
- Chênh lệch làm tròn, tỷ giá hoặc chuyển đổi phải có quy tắc và tài khoản xử lý được duyệt.

Không dùng một bút toán cân bằng tổng để che lỗi mapping từng tài khoản. Trial balance có thể cân nhưng phân loại tài sản, nợ, doanh thu hoặc chi phí vẫn sai.

## 4. Khảo sát chart of accounts nguồn

Phân tích nguồn là bước đầu tiên để hiểu các tài khoản đang được sử dụng thực tế. Không nên chỉ dựa vào danh sách CoA được xuất từ cấu hình vì có thể có tài khoản không còn dùng, tài khoản dùng sai mục đích hoặc tài khoản chỉ tồn tại để phục vụ một báo cáo cũ.

### 4.1. Dữ liệu cần thu thập

| Thuộc tính | Mục đích |
|---|---|
| Source system / company | Xác định nguồn và phạm vi pháp nhân |
| Source CoA | Phân biệt chart giữa các hệ thống |
| Account code | Khóa tài khoản nguồn |
| Account name/description | Hiểu nội dung tài khoản |
| Account type/group | Phân loại tài sản, nợ, vốn, doanh thu, chi phí |
| Normal balance | Nợ/Có thông thường theo thiết kế nguồn |
| Reconciliation/control flag | Xác định tài khoản kiểm soát subledger |
| Open/closed status | Trạng thái sử dụng |
| Currency/revaluation settings | Cách quản lý tiền tệ nếu liên quan |
| Posting restrictions | Loại giao dịch được phép ghi |
| Balance and movement | Số dư và phát sinh theo kỳ |
| Dimension usage | Cost center, profit center, project hoặc mã phân tích đang đi kèm |
| Last activity | Thời điểm sử dụng gần nhất |
| Owner | Kế toán hoặc đơn vị chịu trách nhiệm |

### 4.2. Phân tích cách sử dụng thực tế

Với mỗi tài khoản, cần trả lời:

1. Tài khoản đang ghi nhận loại giao dịch nào?
2. Tài khoản có nhiều mục đích kinh tế khác nhau không?
3. Có giao dịch ghi sai tài khoản do thói quen nhập liệu hoặc cấu hình cũ không?
4. Tài khoản có số dư nhưng không còn giao dịch mới không?
5. Tài khoản có đang được dùng làm tài khoản kiểm soát cho AP, AR, tồn kho hoặc tài sản không?
6. Tài khoản có cần giữ riêng vì báo cáo pháp lý, thuế, quản trị hoặc hợp nhất không?
7. Dimension hiện tại có đủ để phân tích hay đang bị nhúng vào mã tài khoản?

### 4.3. Phát hiện tài khoản nhúng dimension

Một số hệ thống cũ có mã tài khoản dài để thể hiện phòng ban, sản phẩm hoặc khu vực. Ví dụ:

- 621-HN-PKG: chi phí nguyên vật liệu tại Hà Nội cho bao bì.
- 621-HCM-RAW: chi phí nguyên vật liệu tại TP.HCM cho nguyên liệu.
- 641-HN-SALES: chi phí bán hàng Hà Nội.

Nếu ERP mới hỗ trợ tài khoản chung và dimension, có thể chuyển phần bản chất tài khoản sang GL account, còn địa điểm, sản phẩm và bộ phận chuyển sang dimension. Tuy nhiên, phải kiểm tra liệu các tài khoản nguồn có cùng bản chất kế toán và yêu cầu trình bày hay không. Không gom hai tài khoản chỉ vì chúng cùng bắt đầu bằng 621.

## 5. Thiết kế chart of accounts đích

Chart đích cần cân bằng giữa khả năng báo cáo, tính đơn giản, kiểm soát và khả năng mở rộng. Không nên tạo một tài khoản GL cho mọi kết hợp phòng ban × sản phẩm × khu vực nếu ERP đã có dimension phù hợp; cũng không nên gom tài khoản có bản chất khác nhau chỉ để giảm số lượng mã.

### 5.1. Các nhóm tài khoản

| Nhóm | Nội dung | Ví dụ |
|---|---|---|
| Assets | Tài sản ngắn hạn/dài hạn | Tiền, phải thu, tồn kho, tài sản cố định |
| Liabilities | Nợ phải trả và nghĩa vụ | Phải trả nhà cung cấp, thuế phải nộp, vay |
| Equity | Vốn chủ sở hữu | Vốn góp, lợi nhuận chưa phân phối |
| Revenue | Doanh thu từ hoạt động | Doanh thu hàng hóa, dịch vụ |
| Cost of sales | Giá vốn | Giá vốn hàng bán, chi phí trực tiếp theo chính sách |
| Operating expenses | Chi phí hoạt động | Bán hàng, quản lý, vận hành |
| Other income/expense | Thu nhập/chi phí khác | Lãi tiền gửi, lỗ thanh lý |
| Statistical/memo | Tài khoản thống kê hoặc ngoài bảng nếu hệ thống/chính sách hỗ trợ | Chỉ dùng theo thiết kế được duyệt |

### 5.2. Thuộc tính tài khoản đích

| Thuộc tính | Câu hỏi thiết kế |
|---|---|
| Target account code/name | Mã và mô tả chuẩn là gì? |
| Account type | Tài sản, nợ, vốn, doanh thu hay chi phí? |
| Normal balance | Dư Nợ hay dư Có thông thường? |
| Posting allowed | Có cho post trực tiếp hay chỉ qua subledger? |
| Reconciliation account | Có phải tài khoản kiểm soát? |
| Open item management | Có cần theo dõi từng khoản mục? |
| Line item display | Có cần xem chi tiết từng dòng? |
| Currency control | Có quản lý theo đồng tiền giao dịch hay đồng tiền công ty? |
| Tax relevance | Có liên quan mã thuế hoặc báo cáo thuế? |
| Required dimensions | Dimension nào bắt buộc hoặc được phép? |
| Validity/status | Ngày hiệu lực và trạng thái active/inactive |
| Reporting hierarchy | Thuộc dòng báo cáo nào ở pháp nhân và tập đoàn? |

### 5.3. Dùng tài khoản chung và dimension

Ví dụ, hệ thống cũ có bốn tài khoản chi phí:

| Tài khoản nguồn | Nội dung |
|---|---|
| 621-HN-PKG | Chi phí nguyên vật liệu bao bì tại Hà Nội |
| 621-HN-RAW | Chi phí nguyên vật liệu khác tại Hà Nội |
| 621-HCM-PKG | Chi phí nguyên vật liệu bao bì tại TP.HCM |
| 621-HCM-RAW | Chi phí nguyên vật liệu khác tại TP.HCM |

ERP mới có thể dùng một tài khoản chi phí nguyên vật liệu và ba chiều:

- Cost center: đơn vị chịu chi phí.
- Product group: nhóm sản phẩm/đầu vào.
- Location/plant: địa điểm phát sinh.

Điều này giúp giảm số tài khoản, nhưng chỉ phù hợp nếu bốn tài khoản nguồn có cùng bản chất và có thể tổng hợp trong báo cáo tài chính. Nếu một tài khoản bao gồm chi phí được vốn hóa còn tài khoản khác là chi phí kỳ, không được gom chúng chỉ vì cùng nhóm mã.

## 6. Các kiểu mapping tài khoản

### 6.1. Một-một (1:1)

Một tài khoản nguồn tương ứng một tài khoản đích. Dùng khi bản chất và mức chi tiết được giữ nguyên.

| Source account | Target account | Ghi chú |
|---|---|---|
| 1110 — Tiền gửi ngân hàng | 110100 — Tiền gửi ngân hàng | Giữ nguyên bản chất |
| 3310 — Phải trả nhà cung cấp | 210100 — Phải trả nhà cung cấp | Kiểm tra subledger AP |

### 6.2. Nhiều-một (N:1)

Nhiều tài khoản nguồn được gom vào một tài khoản đích khi chúng có cùng bản chất kinh tế và yêu cầu báo cáo cho phép tổng hợp. Chi tiết bị gom cần được giữ ở dimension hoặc source reference nếu còn nhu cầu phân tích.

| Source account | Target account | Dimension giữ chi tiết |
|---|---|---|
| 621-HN-PKG | 510200 — Giá vốn/nguyên vật liệu | Cost center, product group, plant |
| 621-HN-RAW | 510200 — Giá vốn/nguyên vật liệu | Cost center, product group, plant |
| 621-HCM-PKG | 510200 — Giá vốn/nguyên vật liệu | Cost center, product group, plant |
| 621-HCM-RAW | 510200 — Giá vốn/nguyên vật liệu | Cost center, product group, plant |

N:1 có nguy cơ làm mất khả năng phân tích nếu các dimension nguồn không được chuyển đầy đủ hoặc không có mapping hợp lệ.

### 6.3. Một-nhiều (1:N) có điều kiện

Một tài khoản nguồn có thể được tách sang nhiều tài khoản đích nếu dữ liệu giao dịch có thuộc tính đủ tin cậy để xác định bản chất chi tiết. Ví dụ, tài khoản tổng hợp chi phí vận chuyển nguồn có thể được tách thành chi phí vận chuyển đầu vào hoặc đầu ra dựa trên loại giao dịch, chứng từ hoặc mã nghiệp vụ.

| Source account | Điều kiện đã duyệt | Target account |
|---|---|---|
| 6428 — Chi phí vận chuyển tổng hợp | Inbound freight gắn với mua hàng | 620210 — Vận chuyển đầu vào |
| 6428 — Chi phí vận chuyển tổng hợp | Outbound freight gắn với giao hàng bán | 620220 — Vận chuyển đầu ra |
| 6428 — Chi phí vận chuyển tổng hợp | Không xác định được loại | Exception để steward/controller xem xét |

Không tách số dư tổng hợp cuối kỳ thành nhiều tài khoản đích bằng một tỷ lệ tùy ý nếu không có dữ liệu hoặc căn cứ phân bổ được phê duyệt. Nếu nguồn chỉ có số dư tổng, có thể giữ một tài khoản đích tổng hợp hoặc thực hiện phân bổ theo chính sách có chứng cứ.

### 6.4. Không mapping hoặc loại khỏi phạm vi

Một số tài khoản nguồn có thể đã hết sử dụng, là tài khoản kỹ thuật hoặc không thuộc phạm vi chuyển đổi. Phải có quyết định:

- Không chuyển vì không có số dư, không có phát sinh trong khoảng lịch sử cần giữ và đã được owner xác nhận.
- Chuyển sang tài khoản đích thay thế.
- Giữ ở vùng lưu trữ chỉ đọc hoặc kho dữ liệu lịch sử.
- Chuyển vào tài khoản migration clearing tạm thời chỉ khi có quy trình đối soát và thời hạn xử lý.

Không để mapping trống mà không có trạng thái và lý do. Mọi dòng nguồn trong phạm vi phải có kết quả mapping hoặc quyết định loại trừ được phê duyệt.

## 7. Thiết kế dimension đích

Dimension là các trục phân tích độc lập với tài khoản GL. Cần chọn dimension theo nhu cầu quản trị thực tế và khả năng thu thập dữ liệu tại thời điểm phát sinh.

### 7.1. Các dimension thường dùng

| Dimension | Trả lời câu hỏi | Ví dụ giá trị |
|---|---|---|
| Legal entity/company | Pháp nhân nào ghi nhận? | VN01, VN02 |
| Cost center | Đơn vị nào chịu chi phí? | CC-MFG-HN, CC-SALES-HCM |
| Profit center | Đơn vị nào chịu trách nhiệm kết quả? | PC-PROD, PC-RETAIL |
| Segment | Hoạt động/nhóm báo cáo nào? | SEG-DOMESTIC, SEG-EXPORT |
| Product/product group | Sản phẩm hoặc nhóm nào? | PRD-PKG, PRD-RAW |
| Customer/channel | Khách hàng hoặc kênh nào? | CUST-GRP-A, CH-ONLINE |
| Region/location/plant | Khu vực hoặc địa điểm nào? | HN01, HCM01 |
| Project/WBS | Chi phí/doanh thu thuộc dự án nào? | PRJ-ERP-01 |
| Intercompany partner | Đối tác nội bộ nào? | VN02, SG01 |
| Department/function | Chức năng quản trị nào? | FIN, HR, IT, OPS |

Không phải ERP nào cũng có cùng tên, số lượng hoặc cách triển khai dimension. Một số dimension có thể là trường chuẩn; một số được cấu hình như segment, analysis code, accounting flexfield hoặc custom field. Cần xác nhận khả năng của sản phẩm/edition và báo cáo thực tế.

### 7.2. Phân biệt cost center và profit center

**Cost center** thường đại diện đơn vị chịu trách nhiệm về chi phí hoặc nguồn lực. **Profit center** thường đại diện đơn vị chịu trách nhiệm về doanh thu, chi phí và kết quả quản trị. Một giao dịch có thể có cost center và profit center khác nhau.

Ví dụ: bộ phận kỹ thuật nhà máy (cost center CC-MAINT-HN) thực hiện bảo trì dây chuyền thuộc profit center PC-PROD-HN. Chi phí bảo trì ghi vào tài khoản chi phí bảo trì, cost center là CC-MAINT-HN; profit center có thể được derive từ plant hoặc đối tượng chịu trách nhiệm theo quy tắc quản trị.

Không tự động dùng cost center làm profit center nếu cấu trúc trách nhiệm khác nhau. Mapping cần được controller và chủ đơn vị xác nhận.

### 7.3. Phân biệt segment và profit center

Segment có thể đại diện tuyến báo cáo theo sản phẩm, thị trường, khu vực hoặc lĩnh vực kinh doanh; profit center là đơn vị chịu trách nhiệm kết quả theo mô hình quản trị. Hai dimension có thể có quan hệ một-nhiều hoặc nhiều-một tùy thiết kế. Phải định nghĩa rõ cách tạo báo cáo và tránh gán cùng một ý nghĩa cho hai trường chỉ vì tên gọi gần nhau.

## 8. Mapping các chiều phân tích

### 8.1. Cost center mapping

Cost center nguồn có thể thay đổi mã, được gộp, tách hoặc chuyển sang đơn vị chịu trách nhiệm mới. Bảng mapping cần có ngày hiệu lực, pháp nhân, trạng thái và owner.

| Source cost center | Target cost center | Hiệu lực | Cách xử lý |
|---|---|---|---|
| CC-HN-PKG | CC-MFG-HN | 01/01/2027 | Giữ lịch sử theo source ID |
| CC-HN-RAW | CC-MFG-HN | 01/01/2027 | Gộp theo quyết định tổ chức |
| CC-HCM-SALES | CC-SALES-HCM | 01/01/2027 | Đổi mã, giữ cùng trách nhiệm |
| CC-OLD-ADMIN | Không mapping tự động | — | Steward xác minh hoạt động và owner |

Nếu hai cost center nguồn được gộp, báo cáo lịch sử cần giữ source reference để người dùng hiểu chi tiết cũ. Không dùng mapping mới để viết lại lịch sử nếu yêu cầu báo cáo cần phản ánh cơ cấu tại thời điểm phát sinh.

### 8.2. Profit center và segment mapping

Profit center thường phụ thuộc mô hình trách nhiệm; segment phụ thuộc cách trình bày và phân tích. Có thể derive segment từ profit center, product group hoặc sales organization, nhưng phải xác định thứ tự ưu tiên và ngoại lệ.

Ví dụ:

| Source attributes | Target profit center | Target segment |
|---|---|---|
| Plant HN01 + product group PKG | PC-PROD-HN | SEG-DOMESTIC |
| Plant HCM01 + product group RAW | PC-PROD-HCM | SEG-DOMESTIC |
| Sales channel EXPORT + product group PKG | PC-EXPORT | SEG-EXPORT |
| Không đủ plant/product/channel | Exception | Exception |

Nếu giao dịch xuất khẩu phát sinh từ một plant nhưng chịu trách nhiệm lợi nhuận ở đơn vị xuất khẩu, rule phải nêu rõ dimension nào lấy từ plant, dimension nào lấy từ sales channel hoặc sales organization. Không derive cả hai từ một trường nếu ý nghĩa quản trị khác nhau.

### 8.3. Product, customer, channel và region

Dimension sản phẩm/khách hàng/kênh/khu vực thường đến từ các hệ thống khác nhau. Cần chốt:

- Hệ thống nào có thẩm quyền tạo mã.
- Mã nguồn và mã đích có quan hệ 1:1 hay có phân cấp.
- Mapping theo cấp mã hay cấp nhóm.
- Ngày hiệu lực và xử lý khi sản phẩm/khách hàng chuyển nhóm.
- Giá trị có được phép dùng trên tài khoản cụ thể hay không.
- Cách xử lý khi đơn bán có nhiều sản phẩm hoặc nhiều địa điểm.

Không gán dimension khách hàng vào mọi dòng GL nếu giao dịch không có khách hàng hoặc tài khoản không cần phân tích theo khách hàng. Quy tắc bắt buộc phải theo mục đích và khả năng nguồn dữ liệu.

### 8.4. Project/WBS và intercompany

Project/WBS cần giữ quan hệ giữa mã dự án, giai đoạn, ngân sách và đối tượng chịu trách nhiệm. Intercompany partner phải phản ánh pháp nhân đối ứng của giao dịch nội bộ; không lấy pháp nhân của chính dòng giao dịch làm partner.

Với giao dịch liên công ty, cần xác định:

- Pháp nhân ghi nhận ở mỗi đầu.
- Mã partner và mapping giữa các hệ thống.
- Tài khoản phải thu/phải trả, doanh thu/chi phí nội bộ.
- Đồng tiền, tỷ giá, ngày giao dịch và kỳ.
- Khóa tham chiếu chung để đối chiếu và loại trừ khi hợp nhất.

## 9. Quy tắc xác định dimension và thứ tự ưu tiên

Một dòng giao dịch có thể nhận dimension từ nhiều nguồn: chứng từ, master data, cấu trúc tổ chức, rule theo sản phẩm hoặc default. Nếu không có thứ tự ưu tiên, hai hệ thống có thể tạo ra kết quả khác nhau cho cùng nghiệp vụ.

### 9.1. Nguồn dữ liệu theo từng dimension

| Dimension | Nguồn ưu tiên có thể dùng | Nguồn dự phòng |
|---|---|---|
| Cost center | Account assignment trên chứng từ đã được duyệt | Rule theo loại chi phí và đơn vị yêu cầu |
| Profit center | Đối tượng chịu trách nhiệm trên sales/manufacturing object | Rule theo plant/product line |
| Segment | Product/business line hoặc profit center theo policy | Mapping theo sales organization |
| Product group | Material master hoặc product hierarchy | Mapping từ mã nguồn |
| Customer/channel | Customer master và sales order | Mapping từ CRM/channel |
| Region | Ship-to/sales territory theo định nghĩa | Mapping từ sales office |
| Project | Project/WBS trên chứng từ | Rule phân bổ có phê duyệt |
| Intercompany partner | Trading partner trên đối tượng/giao dịch đối ứng | Mapping từ company code đối tác |

Đây là gợi ý thiết kế; nguồn chính thức phải được chủ dữ liệu và chủ quy trình xác nhận.

### 9.2. Thứ tự ưu tiên mẫu

Một rule engine có thể áp dụng thứ tự:

1. Giá trị được nhập/chọn trên chứng từ và đã qua validation.
2. Giá trị kế thừa từ đối tượng nghiệp vụ có thẩm quyền, như sales order, project hoặc production order.
3. Giá trị derive từ master data và cấu trúc tổ chức.
4. Giá trị derive từ bảng mapping có hiệu lực.
5. Default được phê duyệt cho trường hợp cụ thể.
6. Reject/exception nếu không xác định được giá trị bắt buộc.

Thứ tự thực tế tùy ERP. Quan trọng là không âm thầm ghi đè dimension do người dùng chọn bằng default tổng quát. Nếu một dimension bắt buộc nhưng không thể derive đáng tin cậy, nên chặn post hoặc đưa vào exception queue theo thiết kế.

### 9.3. Default có kiểm soát

Default chỉ dùng khi:

- Trường hợp sử dụng đã được định nghĩa rõ.
- Giá trị default hợp lệ trong pháp nhân và ngày hiệu lực.
- Không làm sai báo cáo quản trị hoặc trách nhiệm chi phí.
- Có owner phê duyệt và cách theo dõi giao dịch dùng default.
- Có thể truy ngược lý do default đã được áp dụng.

Không dùng một cost center “GENERAL” cho mọi giao dịch thiếu thông tin nếu nó làm mất trách nhiệm quản trị. Nếu cần tài khoản/chiều tạm trong migration, phải có owner, thời hạn, báo cáo theo dõi và kế hoạch phân bổ/điều chỉnh được duyệt.

## 10. Cấu trúc bảng mapping chuẩn

Mapping phải được quản lý như dữ liệu có vòng đời, không phải một file cá nhân không có version.

### 10.1. Các trường tối thiểu

| Trường | Ý nghĩa |
|---|---|
| Mapping ID | Mã duy nhất của quy tắc/dòng mapping |
| Mapping type | CoA, cost center, profit center, segment, product, partner… |
| Source system | Hệ thống nguồn |
| Source entity/scope | Pháp nhân, chart, plant, ledger hoặc tổ chức |
| Source key | Mã tài khoản hoặc dimension nguồn |
| Condition keys | Loại giao dịch, document type, product group, channel… |
| Target system | ERP hoặc hệ thống đích |
| Target entity/scope | Pháp nhân, chart, ledger hoặc tổ chức đích |
| Target key | Mã tài khoản/dimension đích |
| Transformation | Quy tắc chuyển đổi hoặc derive |
| Effective from/to | Ngày hiệu lực |
| Priority | Thứ tự ưu tiên nếu có nhiều rule |
| Status | Draft, approved, active, expired, rejected |
| Owner/approver | Người chịu trách nhiệm và phê duyệt |
| Change/version | Mã change request và version |
| Exception handling | Cách xử lý khi không khớp |
| Evidence | Blueprint, sign-off, test case, reconciliation |

### 10.2. Ví dụ crosswalk tài khoản

| Source CoA | Source account | Điều kiện | Target CoA | Target account | Kiểu |
|---|---|---|---|---|---|
| LEGACY-VN | 1110 | VN01 | GROUP-ERP | 110100 | 1:1 |
| LEGACY-VN | 1310 | VN01 | GROUP-ERP | 120100 | 1:1, AP/AR reconciliation |
| LEGACY-VN | 3310 | VN01 | GROUP-ERP | 210100 | 1:1, AP reconciliation |
| LEGACY-VN | 6210 | VN01 | GROUP-ERP | 510200 | N:1, giữ cost/product dimension |
| LEGACY-VN | 6410 | VN01 | GROUP-ERP | 620100 | N:1 nếu cùng bản chất |
| LEGACY-VN | 6428 | VN01 + inbound freight | GROUP-ERP | 620210 | 1:N có điều kiện |
| LEGACY-VN | 6428 | VN01 + outbound freight | GROUP-ERP | 620220 | 1:N có điều kiện |

### 10.3. Ví dụ crosswalk dimension

| Dimension | Source value | Condition | Target value | Ghi chú |
|---|---|---|---|---|
| Cost center | CC-HN-PKG | VN01, hiệu lực 2027 | CC-MFG-HN | Gộp theo tổ chức mới |
| Cost center | CC-HN-RAW | VN01, hiệu lực 2027 | CC-MFG-HN | Gộp theo tổ chức mới |
| Cost center | CC-HCM-SALES | VN01, hiệu lực 2027 | CC-SALES-HCM | Đổi mã |
| Profit center | PLANT-HN + PRODUCT-PKG | Sản xuất | PC-PROD-HN | Derive theo plant và product |
| Segment | CHANNEL-EXPORT | Sales order xuất khẩu | SEG-EXPORT | Lấy từ channel có thẩm quyền |
| Intercompany | COMPANY-VN02 | VN01 là bên ghi nhận | IC-VN02 | Partner là pháp nhân đối ứng |

### 10.4. Không dùng cùng một cột cho nhiều ý nghĩa

Nếu một trường source code được dùng lúc là cost center, lúc là profit center, cần tách mapping type hoặc thêm dimension type rõ ràng. Tránh bảng chỉ có hai cột “old code/new code” mà không cho biết mã thuộc miền nào, pháp nhân nào và hiệu lực khi nào.

## 11. Làm sạch trước khi mapping

Mapping trên dữ liệu nguồn chưa được chuẩn hóa sẽ làm lỗi lan sang ERP mới.

### 11.1. Các vấn đề cần phát hiện

- Tài khoản không có mô tả hoặc mô tả không phản ánh giao dịch thực tế.
- Nhiều tài khoản trùng bản chất nhưng chưa có quyết định hợp nhất.
- Một tài khoản được dùng cho nhiều bản chất khác nhau.
- Tài khoản inactive vẫn có số dư hoặc phát sinh.
- Cost center/profit center trùng mã, sai đơn vị hoặc hết hiệu lực.
- Dimension nhúng trong tên hoặc mã tài khoản nhưng không có mapping chính thức.
- Một dòng giao dịch có nhiều mã dimension không hợp lệ hoặc thiếu dimension bắt buộc.
- Mã đối tác intercompany không khớp giữa hai pháp nhân.
- Tài khoản kiểm soát có số dư không khớp subledger.

### 11.2. Quy trình cleansing

1. Profiling CoA và dimension theo pháp nhân, kỳ, trạng thái và số dư.
2. Nhóm tài khoản theo bản chất, cách sử dụng và yêu cầu báo cáo.
3. Xác định tài khoản trùng, tài khoản dùng sai và tài khoản cần giữ riêng.
4. Xác minh với controller, chủ quy trình và chủ dimension.
5. Chuẩn hóa mã, mô tả, trạng thái, ngày hiệu lực và quan hệ cha/con.
6. Lập danh sách ngoại lệ và tài khoản không đủ thông tin.
7. Phê duyệt chart/dimension đích và crosswalk.
8. Chạy profiling lại và khóa baseline mapping.

Không tự động gom tài khoản dựa trên tiền tố hoặc mô tả gần giống. Cần xem giao dịch thực tế, bản chất kinh tế và báo cáo sử dụng.

## 12. Quy trình xây dựng và phê duyệt mapping

### Bước 1 — Chốt yêu cầu báo cáo

Thu thập chart pháp nhân, chart tập đoàn, báo cáo tài chính, báo cáo quản trị, báo cáo thuế theo phạm vi áp dụng, báo cáo hợp nhất và các phân tích cần giữ.

### Bước 2 — Phân tích dữ liệu nguồn

Profiling số dư, phát sinh, account usage, dimension usage, trạng thái và lịch sử. Xác định trường hợp tài khoản nhúng dimension và dữ liệu không có owner.

### Bước 3 — Thiết kế target CoA và dimensions

Định nghĩa mã, nhóm, thuộc tính, required dimensions, hierarchy, ngày hiệu lực và cách dùng trong từng quy trình.

### Bước 4 — Lập crosswalk và rule derive

Lập bảng account mapping, dimension mapping, điều kiện, thứ tự ưu tiên, default, reject và exception. Ghi rõ một-một, nhiều-một hay một-nhiều.

### Bước 5 — Review liên chức năng

Kế toán tổng hợp, AP/AR, kho, sản xuất, mua/bán, FP&A, consolidation, data owner và IT cùng rà soát các nhánh liên quan.

### Bước 6 — Kiểm thử trên dữ liệu mẫu

Chạy mapping với số dư và giao dịch đại diện; xác nhận tài khoản, dimension, Nợ/Có, hierarchy và báo cáo đích.

### Bước 7 — Phê duyệt và quản lý version

Ghi approver, Change ID, effective date, version, file nguồn và trạng thái. Chỉ bản mapping approved mới được dùng cho load chính thức.

### Bước 8 — Thực hiện migration và đối soát

Áp dụng đúng version, lưu log dòng thành công/lỗi, đối chiếu tổng số dư, phát sinh và dimension.

### Bước 9 — Quản lý thay đổi sau cutover

Thay đổi chart hoặc dimension phải đi qua change control; không sửa crosswalk đã dùng cho batch cũ mà không giữ version và lịch sử.

## 13. Quy tắc xử lý tài khoản và dimension thiếu mapping

Không phải mọi lỗi đều có thể xử lý bằng default.

| Trường hợp | Cách xử lý đề xuất | Điều kiện đóng |
|---|---|---|
| Source account không có target account | Đưa vào exception, owner xác định bản chất và tài khoản đích | Mapping được phê duyệt và test |
| Source dimension không tồn tại ở target | Tạo mã đích, map vào mã cha hợp lệ hoặc loại trừ có phê duyệt | Owner dimension xác nhận |
| Dimension bắt buộc nhưng nguồn trống | Tìm nguồn có thẩm quyền để derive; nếu không có thì reject/hold | Giá trị có căn cứ hoặc exception được duyệt |
| Nhiều target rule cùng khớp | Kiểm tra priority và điều kiện; không chọn ngẫu nhiên | Chỉ còn một kết quả xác định |
| Mapping hết hiệu lực | Chọn version theo ngày giao dịch hoặc chuyển exception | Ngày hiệu lực được xác nhận |
| Tài khoản đích inactive | Chặn load/post và xác định tài khoản thay thế | Account owner phê duyệt |
| Dimension không phù hợp với tài khoản | Kiểm tra required/allowed combination | Tổ hợp được rule cho phép |
| Intercompany partner không xác định | Giữ exception và đối chiếu hai pháp nhân | Partner được hai bên xác nhận |

Mọi exception cần có ID, loại lỗi, source record, giá trị liên quan, owner, mức độ, ngày phát hiện, quyết định, approver và ngày đóng. Không để dòng lỗi bị bỏ qua trong file load chỉ vì batch vẫn hoàn tất.

## 14. Ví dụ end-to-end: mapping CoA và dimension cho VN01

### 14.1. Bối cảnh giả định

Công ty VN01 chuyển từ chart nguồn LEGACY-VN sang chart đích GROUP-ERP. ERP mới dùng tài khoản chung và dimension để phân tích chi phí theo bộ phận, sản phẩm và profit center. Số liệu bên dưới là số dư/phát sinh minh họa cho một kỳ migration; không đại diện cho một chart hay chính sách kế toán thực tế.

### 14.2. Số liệu nguồn

| Source account | Nội dung | Debit | Credit |
|---|---|---:|---:|
| 1110 | Tiền gửi ngân hàng | 500.000.000 | — |
| 1310 | Phải thu khách hàng | 300.000.000 | — |
| 3310 | Phải trả nhà cung cấp | — | 200.000.000 |
| 4110 | Lợi nhuận chưa phân phối đầu kỳ | — | 310.000.000 |
| 5110 | Doanh thu bán hàng | — | 900.000.000 |
| 6210 | Giá vốn/nguyên vật liệu | 450.000.000 | — |
| 6410 | Chi phí bán hàng và quản lý | 150.000.000 | — |
| 7110 | Thu nhập tài chính | — | 20.000.000 |
| 8110 | Chi phí tài chính | 30.000.000 | — |
| **Tổng** | | **1.430.000.000** | **1.430.000.000** |

### 14.3. Mapping tài khoản

| Source account | Target account | Lý do |
|---|---|---|
| 1110 | 110100 — Tiền gửi ngân hàng | Giữ bản chất tài sản |
| 1310 | 120100 — Phải thu khách hàng | Liên kết subledger AR |
| 3310 | 210100 — Phải trả nhà cung cấp | Liên kết subledger AP |
| 4110 | 310100 — Lợi nhuận chưa phân phối | Giữ nhóm vốn chủ |
| 5110 | 410100 — Doanh thu bán hàng | Giữ nhóm doanh thu |
| 6210 | 510200 — Giá vốn/nguyên vật liệu | Giữ chi tiết bằng dimensions |
| 6410 | 620100 — Chi phí bán hàng và quản lý | Giữ chi tiết bằng cost center |
| 7110 | 710100 — Thu nhập tài chính | Giữ nhóm thu nhập |
| 8110 | 720100 — Chi phí tài chính | Giữ nhóm chi phí |

### 14.4. Mapping dimension cho chi phí

Giả sử 450 triệu của tài khoản 6210 có chi tiết nguồn:

| Source cost center | Source product group | Amount | Target cost center | Target product group | Target profit center |
|---|---|---:|---|---|---|
| CC-HN-PKG | PKG | 300.000.000 | CC-MFG-HN | PG-PACK | PC-PROD-HN |
| CC-HN-RAW | RAW | 150.000.000 | CC-MFG-HN | PG-RAW | PC-PROD-HN |
| **Tổng** | | **450.000.000** | | | |

Hai cost center nguồn được gộp về CC-MFG-HN theo cơ cấu tổ chức mới, nhưng product group vẫn tách PG-PACK và PG-RAW. Nếu doanh nghiệp cần xem lại số liệu theo cơ cấu cũ, cần giữ source cost center hoặc mapping lineage trên dữ liệu lịch sử.

Giả sử 150 triệu của tài khoản 6410 được phân tích:

| Source cost center | Amount | Target cost center | Target profit center |
|---|---:|---|---|
| CC-HN-SALES | 90.000.000 | CC-SALES-HN | PC-RETAIL |
| CC-HCM-SALES | 40.000.000 | CC-SALES-HCM | PC-RETAIL |
| CC-HQ-ADMIN | 20.000.000 | CC-CORP | PC-CORP |
| **Tổng** | **150.000.000** | | |

Các số liệu chi tiết phải cộng đúng về số dư tài khoản nguồn. Không được tự phân bổ 150 triệu theo tỷ lệ nếu không có chi tiết hoặc chính sách phân bổ được duyệt.

### 14.5. Kết quả sau mapping

| Target account | Debit | Credit |
|---|---:|---:|
| 110100 — Tiền gửi ngân hàng | 500.000.000 | — |
| 120100 — Phải thu khách hàng | 300.000.000 | — |
| 210100 — Phải trả nhà cung cấp | — | 200.000.000 |
| 310100 — Lợi nhuận chưa phân phối | — | 310.000.000 |
| 410100 — Doanh thu bán hàng | — | 900.000.000 |
| 510200 — Giá vốn/nguyên vật liệu | 450.000.000 | — |
| 620100 — Chi phí bán hàng và quản lý | 150.000.000 | — |
| 710100 — Thu nhập tài chính | — | 20.000.000 |
| 720100 — Chi phí tài chính | 30.000.000 | — |
| **Tổng** | **1.430.000.000** | **1.430.000.000** |

Tổng Nợ/Có được bảo toàn trong ví dụ. Tuy nhiên, để nghiệm thu còn phải kiểm tra số dư theo pháp nhân, tài khoản kiểm soát, đồng tiền, dimension, số lượng bản ghi và báo cáo quản trị. Việc tổng Nợ/Có cân bằng không chứng minh mapping đúng bản chất.

## 15. Mapping nhiều chart và báo cáo hợp nhất

Doanh nghiệp nhiều pháp nhân có thể sử dụng chart địa phương khác nhau nhưng cần báo cáo tập đoàn theo một cấu trúc chung.

### 15.1. Local CoA và group CoA

- **Local CoA:** phục vụ ghi nhận và báo cáo của pháp nhân theo yêu cầu được áp dụng.
- **Group CoA:** phục vụ chuẩn hóa báo cáo quản trị/hợp nhất tập đoàn.
- **Mapping layer:** chuyển tài khoản local sang group account theo pháp nhân, ngày hiệu lực và điều kiện.

Một local account có thể map sang group account khác nhau nếu pháp nhân hoặc bản chất giao dịch khác nhau; ngược lại, nhiều local accounts có thể map về một group account. Mapping phải được tài chính tập đoàn và controller các pháp nhân duyệt.

### 15.2. Ví dụ mapping theo pháp nhân

| Entity | Local CoA/account | Group account | Ghi chú |
|---|---|---|---|
| VN01 | COA-VN / 5110 | G-410100 | Doanh thu hàng hóa |
| VN02 | COA-VN2 / 5115 | G-410100 | Doanh thu hàng hóa |
| SG01 | COA-SG / 4000 | G-410100 | Doanh thu hàng hóa theo mapping được duyệt |
| VN01 | COA-VN / 1310 | G-120100 | Phải thu thương mại |
| SG01 | COA-SG / 1105 | G-120100 | Chỉ nếu bản chất và yêu cầu group reporting tương đương |

Không map chỉ dựa vào tên tiếng Anh tương tự. Cần xem bản chất, phân loại ngắn/dài hạn, đối tượng, đồng tiền, yêu cầu loại trừ intercompany và cách trình bày báo cáo.

### 15.3. Dimension cho hợp nhất

Dimension intercompany partner và segment đặc biệt quan trọng để loại trừ giao dịch nội bộ và phân tích theo ngành/khu vực. Nếu hệ thống nguồn không có partner, phải xác định nguồn derive đáng tin cậy từ customer/vendor nội bộ, company code hoặc trading partner; trường hợp không xác định được cần exception.

## 16. Mapping trong migration số dư và giao dịch chi tiết

Có hai cách phổ biến để chuyển dữ liệu kế toán, tùy phạm vi và thiết kế:

- **Opening balance:** chuyển số dư theo tài khoản và dimension tại mốc cutover; dữ liệu chi tiết lịch sử có thể lưu ở hệ thống cũ hoặc kho tra cứu.
- **Transaction/open-item migration:** chuyển từng khoản mục mở hoặc giao dịch chi tiết cần tiếp tục xử lý, như AP/AR open items, tài sản, tồn kho, đơn hàng dở dang.

Không nên dùng một cách cho mọi miền. AP/AR thường cần open item để tiếp tục thu/chi và đối chiếu; tồn kho cần số lượng, giá trị, lot/serial và vị trí; GL có thể chuyển số dư theo tài khoản/dimension theo thiết kế đã duyệt.

### 16.1. Kiểm soát trước load

- Khóa version mapping và ngày hiệu lực.
- Xác định chart, entity, ledger và currency.
- Kiểm tra account/dimension đích tồn tại, active và được phép dùng.
- Kiểm tra required dimension theo account type và quy trình.
- Xác định cách xử lý số dư tài khoản không còn dùng.
- Kiểm tra mapping nhiều-một, một-nhiều và default.
- Lập danh sách exception và người phê duyệt.

### 16.2. Kiểm soát sau load

- Đối chiếu số dòng nguồn/đích và dòng bị reject.
- Đối chiếu tổng Nợ/Có, số dư theo account và entity.
- Đối chiếu theo currency và tỷ giá nếu có chuyển đổi.
- Đối chiếu theo dimension và hierarchy.
- Đối chiếu AP/AR/Inventory/FA với tài khoản kiểm soát GL.
- Đối chiếu số dư intercompany hai đầu.
- Lưu source ID, target document ID, batch ID và mapping version.

### 16.3. Xử lý tài khoản clearing

Tài khoản clearing có thể được dùng trong một số bước chuyển đổi để tập hợp chênh lệch tạm thời, nhưng không được trở thành nơi chứa lỗi mapping vô thời hạn. Mỗi khoản phải có nguồn, lý do, owner, hạn xử lý và đối soát về tài khoản đúng. Controller phải ký số dư còn lại và quyết định xử lý trước khi đóng migration.

## 17. Kiểm soát mapping và quản lý thay đổi

Mapping là logic ảnh hưởng trực tiếp đến báo cáo và hạch toán. Mỗi thay đổi cần được kiểm soát như một thay đổi cấu hình quan trọng.

### 17.1. Phân quyền và phê duyệt

- Kế toán trưởng/controller phê duyệt mapping tài khoản.
- Chủ dimension/phòng ban phê duyệt mapping cost center, profit center, segment hoặc product.
- Data steward duy trì danh mục và kiểm tra tính đầy đủ.
- IT/data migration team triển khai mapping đã duyệt.
- Người kiểm thử độc lập xác nhận kết quả.
- Người triển khai không tự phê duyệt thay đổi của chính mình nếu có thể phân tách.

### 17.2. Version và hiệu lực

Mỗi bản mapping cần có:

- Mapping version và ngày hiệu lực.
- Người lập, reviewer, approver.
- Change request và lý do.
- Snapshot trước/sau nếu sửa mapping đang dùng.
- Phạm vi pháp nhân, chart, dimension và loại giao dịch.
- Test result và reconciliation evidence.
- Kế hoạch xử lý dữ liệu đã load theo version cũ.

Không cập nhật trực tiếp một dòng mapping cũ làm mất lịch sử. Khi cơ cấu tổ chức đổi từ 01/01/2027, cần version mới có hiệu lực từ ngày đó; giao dịch trước ngày hiệu lực phải tiếp tục được diễn giải theo mapping phù hợp với yêu cầu báo cáo lịch sử.

### 17.3. Audit trail

Audit cần cho biết ai thay đổi mã nguồn/đích, điều kiện, ngày hiệu lực, default, priority và trạng thái; ai phê duyệt; batch nào đã sử dụng version; và những báo cáo nào bị ảnh hưởng. Giữ cả giá trị cũ và mới để có thể tái lập kết quả.

## 18. SIT/UAT cho mapping tài khoản và dimension

Kiểm thử phải bao gồm mapping đúng, mapping thiếu, mapping trùng điều kiện, dimension không hợp lệ và các nhánh báo cáo.

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MAP-COA-01 | Source account 1110 của VN01 | Map đúng target 110100 |
| MAP-COA-02 | Source account 6210 có nhiều cost center/product group | Map về 510200, giữ đúng dimensions |
| MAP-COA-03 | Source account 6428 inbound freight | Map 620210 theo điều kiện |
| MAP-COA-04 | Source account 6428 outbound freight | Map 620220 theo điều kiện |
| MAP-COA-05 | Source account không có mapping | Reject/exception; không tự vào tài khoản mặc định |
| MAP-COA-06 | Hai rule cùng khớp | Phát hiện ambiguity, không chọn ngẫu nhiên |
| MAP-DIM-01 | Cost center CC-HN-PKG có hiệu lực 2027 | Map CC-MFG-HN theo version đúng |
| MAP-DIM-02 | Cost center hết hiệu lực trước posting date | Bị chặn hoặc chuyển exception |
| MAP-DIM-03 | Segment derive từ channel EXPORT | SEG-EXPORT |
| MAP-DIM-04 | Dimension bắt buộc bị trống | Reject/hold hoặc derive theo rule đã duyệt |
| MAP-DIM-05 | Profit center không tương thích plant/product | Validation phát hiện tổ hợp sai |
| MAP-IC-01 | VN01 ghi nhận giao dịch với VN02 | Intercompany partner là VN02 |
| MAP-MIG-01 | Load số dư theo account/entity/currency | Tổng Nợ/Có và số dư đích khớp |
| MAP-MIG-02 | Load số dư theo account và dimensions | Tổng theo từng chiều khớp nguồn sau mapping |
| MAP-MIG-03 | Load open AP/AR items | Tổng chi tiết khớp control account |
| MAP-REG-01 | Chạy lại giao dịch sau thay đổi mapping | Không ảnh hưởng nhánh ngoài phạm vi |

### 18.1. Negative test

Phải thử các tình huống:

- Tài khoản đích không tồn tại hoặc inactive.
- Source account có nhiều mapping cùng hiệu lực.
- Dimension không có target value.
- Dimension target hết hiệu lực.
- Tổ hợp account–dimension không được phép.
- Source company không khớp target company.
- Intercompany partner thiếu hoặc là chính pháp nhân đang ghi nhận.
- Mapping date không bao phủ posting date.
- Dòng dữ liệu có currency/UoM khác dự kiến.

Kết quả âm tính đạt khi hệ thống chặn hoặc đưa exception có mã lỗi, không tạo bút toán sai hoặc gán dimension mặc định không có căn cứ.

### 18.2. Bằng chứng nghiệm thu

- CoA target và hierarchy được controller phê duyệt.
- Dimension catalog, hierarchy và owner được duyệt.
- Crosswalk có version, effective date, priority và trạng thái.
- Mapping coverage report: số dòng nguồn đã map, chưa map, loại trừ và exception.
- Test result có actual document ID, source ID và target ID.
- Trial balance và reconciliation theo account/entity/currency.
- Báo cáo đối chiếu theo cost center, profit center, segment và intercompany.
- Biên bản sign-off của tài chính, chủ dimension và migration lead.

## 19. Chỉ số theo dõi chất lượng mapping

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Account mapping coverage | Số tài khoản nguồn trong phạm vi có mapping được duyệt / tổng tài khoản nguồn trong phạm vi | Mức bao phủ CoA |
| Dimension mapping coverage | Số giá trị dimension có mapping hợp lệ / tổng giá trị cần chuyển | Mức bao phủ chiều |
| Unmapped balance | Tổng giá trị số dư thuộc dòng chưa mapping | Rủi ro migration |
| Ambiguous mapping count | Số tổ hợp khóa khớp nhiều hơn một rule | Rủi ro kết quả không xác định |
| Invalid target count | Số mapping trỏ tới account/dimension inactive hoặc không hợp lệ | Chất lượng mapping |
| Trial balance difference | Chênh lệch tổng Nợ/Có hoặc nguồn/đích theo phạm vi | Bảo toàn số liệu |
| Dimension reconciliation difference | Chênh lệch theo cost center/profit center/segment | Bảo toàn phân tích |
| Exception aging | Tuổi của exception chưa đóng | Khả năng xử lý |
| Post-go-live remapping incidents | Số lỗi cần sửa mapping sau cutover | Chất lượng thiết kế và test |

Không dùng coverage 100% làm tiêu chí duy nhất. Một mapping có thể phủ đủ mọi tài khoản nhưng sai bản chất; cần kiểm tra sample, rule, dimension, báo cáo và đối soát.

## 20. Những lỗi thường gặp khi mapping

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Map theo tên tài khoản thay vì bản chất | Phân loại sai tài sản/chi phí/doanh thu | Review nghiệp vụ và giao dịch thực tế |
| Gom nhiều tài khoản mà không giữ dimension | Mất khả năng phân tích | Xác định chiều thay thế và kiểm thử báo cáo |
| Tách một tài khoản không có căn cứ | Tạo số liệu đích suy đoán | Chỉ split khi có transaction attributes hoặc allocation rule được duyệt |
| Dùng default chung cho dimension bắt buộc | Che dữ liệu thiếu và sai trách nhiệm | Reject/exception hoặc default có kiểm soát |
| Không quản lý ngày hiệu lực | Giao dịch lịch sử dùng mapping hiện tại | Version theo effective date |
| Bỏ qua tài khoản kiểm soát | AP/AR/Inventory không khớp GL | Test reconciliation theo subledger |
| Map intercompany sai partner | Báo cáo hợp nhất không loại trừ đúng | Đối chiếu hai pháp nhân |
| Chỉ kiểm tra tổng Nợ/Có | Trial balance cân nhưng phân loại sai | Đối chiếu theo account, entity, dimension |
| Sửa mapping sau cutover không giữ version | Không tái lập được lịch sử | Change control và snapshot |
| Không xử lý mapping trống | Batch lỗi hoặc dùng giá trị sai | Exception register và owner |

## 21. Tình huống thực hành: mapping chart và chiều phân tích

**Bối cảnh giả định:** Tập đoàn An Phú triển khai ERP cho VN01 và VN02. Hệ thống cũ của VN01 có các tài khoản chi phí theo phòng ban và địa điểm; VN02 có chart riêng. ERP mới dùng group chart và các dimension cost center, profit center, segment, product group và intercompany partner.

Một phần dữ liệu VN01:

| Source account | Description | Amount | Source cost center | Product group |
|---|---|---:|---|---|
| 621-HN-PKG | Chi phí bao bì HN | 300.000.000 | CC-HN-PKG | PKG |
| 621-HN-RAW | Chi phí nguyên liệu HN | 150.000.000 | CC-HN-RAW | RAW |
| 641-HN-SALES | Chi phí bán hàng HN | 90.000.000 | CC-HN-SALES | — |
| 641-HCM-SALES | Chi phí bán hàng HCM | 40.000.000 | CC-HCM-SALES | — |
| 641-HQ-ADMIN | Chi phí quản lý chung | 20.000.000 | CC-HQ-ADMIN | — |

Thiết kế đích được đề xuất:

- Các tài khoản 621 nguồn map về 510200 — Giá vốn/nguyên vật liệu.
- Các tài khoản 641 nguồn map về 620100 — Chi phí bán hàng và quản lý.
- CC-HN-PKG và CC-HN-RAW map về CC-MFG-HN.
- CC-HN-SALES map về CC-SALES-HN; CC-HCM-SALES map về CC-SALES-HCM; CC-HQ-ADMIN map về CC-CORP.
- Product group PKG/RAW map về PG-PACK/PG-RAW.
- Profit center được derive theo plant và loại hoạt động; không suy ra từ cost center nếu không có rule đã duyệt.

Một giao dịch bán hàng xuất khẩu có thể phát sinh từ plant HN01 nhưng được quản lý kết quả ở PC-EXPORT và SEG-EXPORT. Quy tắc cần dùng sales channel/export attribute để derive segment/profit center theo thiết kế, không chỉ dùng plant.

### Câu hỏi

1. Vì sao có thể gom các tài khoản 621 nguồn về một tài khoản đích trong ví dụ? Điều kiện nào cần xác minh?
2. Những dimension nào cần giữ để không mất chi tiết phòng ban, địa điểm và sản phẩm?
3. Việc gộp hai cost center sản xuất có làm mất lịch sử không? Cần lưu gì?
4. Làm thế nào xử lý giao dịch xuất khẩu phát sinh tại HN01 nhưng thuộc profit center PC-EXPORT?
5. Nếu một source account 6418 không có mapping, có nên đưa vào 620100 theo mặc định không?
6. Nêu các đối soát cần thực hiện sau khi load.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Có thể gom nếu các tài khoản 621 có cùng bản chất giá vốn/nguyên vật liệu, cùng cách trình bày và không có khác biệt vốn hóa/chi phí kỳ hoặc yêu cầu báo cáo cần tách. Phải xem giao dịch thực tế, chính sách kế toán, tài khoản kiểm soát và yêu cầu báo cáo.
2. Cost center để giữ đơn vị chịu chi phí; product group để giữ loại sản phẩm/nguyên liệu; plant/location nếu báo cáo cần theo địa điểm; profit center/segment theo trách nhiệm và thị trường. Chỉ dùng dimension thực sự được quản trị và có dữ liệu nguồn đáng tin cậy.
3. Có thể mất chi tiết nếu chỉ ghi mã mới. Giữ source cost center, target cost center, mapping version, effective date và source transaction reference để tái lập báo cáo lịch sử theo cơ cấu cũ khi cần.
4. Dùng rule derive dựa trên sales channel/export attribute hoặc đối tượng chịu trách nhiệm đã được business owner phê duyệt. Plant có thể vẫn được giữ ở dimension location; profit center và segment được xác định theo rule riêng.
5. Không tự động. Đưa vào exception, xác minh bản chất và owner; chỉ map về 620100 khi controller phê duyệt rằng cùng bản chất và không cần phân loại khác. Nếu thiếu dữ liệu, giữ lại để xử lý.
6. Đối chiếu tổng Nợ/Có, số dư theo tài khoản và pháp nhân, từng dimension, số dòng source/target, tài khoản kiểm soát AP/AR/Inventory, currency, intercompany partner, exception và báo cáo quản trị.

</details>

## 22. Checklist nghiệm thu mapping tài khoản và chiều phân tích

1. **Yêu cầu báo cáo được chốt:** local CoA, group CoA, báo cáo quản trị và lịch sử cần giữ.
2. **Nguồn được profiling:** tài khoản, số dư, phát sinh, trạng thái và dimension usage.
3. **Chart đích được duyệt:** nhóm tài khoản, thuộc tính, account control và hierarchy.
4. **Dimension catalog được duyệt:** định nghĩa, member, hierarchy, owner và ngày hiệu lực.
5. **Crosswalk đầy đủ:** source/target scope, điều kiện, kiểu mapping, version và effective date.
6. **N:1 và 1:N có căn cứ:** bản chất kinh tế, dữ liệu chi tiết và yêu cầu báo cáo được xác nhận.
7. **Derivation/default có kiểm soát:** thứ tự ưu tiên, trường nguồn, ngoại lệ và owner rõ.
8. **Không còn mapping mơ hồ:** một tổ hợp điều kiện cho kết quả xác định.
9. **Tài khoản/dimension đích hợp lệ:** active, đúng pháp nhân, đúng hierarchy và được phép kết hợp.
10. **Migration được đối soát:** count, amount, Nợ/Có, currency, account, dimensions và open items.
11. **Subledger khớp GL:** AP, AR, Inventory, FA và các tài khoản kiểm soát liên quan.
12. **Intercompany khớp:** partner, hai đầu giao dịch, currency và kỳ được kiểm tra.
13. **SIT/UAT đủ nhánh:** positive, negative, effective date, default, exception và regression.
14. **Governance hoạt động:** owner, approver, audit trail, change/version và exception register.
15. **Nghiệm thu có chữ ký:** controller, dimension owner, migration lead, IT và chủ quy trình.

Mapping hệ thống tài khoản và chiều phân tích đạt chất lượng khi mỗi giá trị nguồn được chuyển tới đúng bản chất và đúng phạm vi đích, các chiều cần thiết được giữ lại, quy tắc có thể tái lập theo ngày hiệu lực và kết quả được đối soát từ sổ cái tới báo cáo quản trị. Một chart đích gọn hơn chỉ có giá trị khi doanh nghiệp vẫn giải thích được số liệu, trách nhiệm và lịch sử của từng giao dịch sau chuyển đổi.
