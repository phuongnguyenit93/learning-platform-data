# Chạy tính giá hoặc phân bổ chi phí đầu tiên theo phạm vi

## 1. Mục tiêu và bối cảnh

Sau khi ERP được đưa vào vận hành, một trong những chu kỳ nghiệp vụ đầu tiên của Finance/Controlling là chạy tính giá hoặc phân bổ chi phí theo phạm vi đã được phê duyệt. Kết quả có thể ảnh hưởng tới giá thành sản phẩm, giá trị tồn kho, chi phí theo cost center, profitability, báo cáo quản trị và bút toán sổ cái. Một lần chạy sai phạm vi hoặc sai driver có thể làm chi phí bị ghi nhận hai lần, chuyển sang sai đơn vị, làm sai giá trị tồn kho hoặc khiến báo cáo kỳ đầu không thể đối chiếu.

Bài học này hướng dẫn chuẩn bị, chạy, kiểm tra và nghiệm thu chu kỳ đầu tiên. Có hai nhánh nghiệp vụ cần phân biệt:

- **Tính giá (cost calculation/costing):** xác định chi phí hoặc giá trị cho một đối tượng như sản phẩm, lệnh sản xuất, dịch vụ, hoạt động hoặc tồn kho, dựa trên cấu trúc và dữ liệu chi phí đã được phê duyệt.
- **Phân bổ chi phí (cost allocation):** chuyển hoặc phân phối chi phí đã tập hợp tại đối tượng gửi (sender) sang đối tượng nhận (receiver) theo quy tắc và tiêu thức phân bổ (allocation driver) đã được phê duyệt.

Hai nhánh có thể liên quan trong một chu kỳ, nhưng không đồng nghĩa. Một đợt costing có thể dùng kết quả phân bổ hoạt động/overhead làm đầu vào. Một đợt allocation có thể chuyển chi phí từ cost center dịch vụ sang cost center sản xuất. Phải xác định thứ tự và dependency theo thiết kế kế toán quản trị của doanh nghiệp.

Sau bài học, người học có thể:

- Xác định phạm vi, kỳ, ledger, pháp nhân, plant, cost center và đối tượng tính giá/phân bổ.
- Kiểm tra dữ liệu nền, master data, driver, rule và kỳ kế toán trước khi chạy.
- Phân biệt actual costing, standard/planned costing và các loại allocation.
- Thực hiện simulation/test run trước khi chạy chính thức.
- Đối chiếu tổng nguồn, tổng đích, số lượng, đơn giá và bút toán.
- Nhận diện sai driver, sai receiver, thiếu dữ liệu và phân bổ trùng.
- Quản lý phê duyệt, posting, reversal và chạy lại có kiểm soát.
- Lưu bằng chứng và bàn giao kết quả cho Finance, Operations và Process Owner.

## 2. Phân biệt tính giá và phân bổ chi phí

| Tiêu chí | Tính giá (costing) | Phân bổ chi phí (allocation) |
| --- | --- | --- |
| Mục đích | Xác định chi phí/giá trị của đối tượng | Phân phối chi phí giữa các đối tượng |
| Đầu vào chính | BOM, routing, giá nguyên liệu, thời gian, activity rate, overhead, sản lượng | Chi phí sender, receiver, driver, cycle/rule, tỷ lệ |
| Đối tượng | Sản phẩm, lệnh, dịch vụ, hoạt động, tồn kho | Cost center, profit center, order, project, segment |
| Kết quả | Cost estimate, unit cost, total cost, valuation result | Sender credit/receiver debit hoặc kết quả chuyển chi phí tương ứng |
| Kiểm tra trọng yếu | Cấu trúc sản phẩm, giá, quantity, yield, version và kỳ hiệu lực | Sender/receiver, driver, tỷ lệ, tổng phân bổ và rule |
| Rủi ro phổ biến | Sai định mức, sai giá, sai phiên bản, sai sản lượng | Sai tiêu thức, sai receiver, thiếu/nhân đôi chi phí |

### 2.1. Khi nào chọn nhánh tính giá

Chọn costing khi câu hỏi nghiệp vụ là: “Sản phẩm/dịch vụ/lệnh này có chi phí bao nhiêu?” hoặc “Giá trị tồn kho theo phương pháp được phê duyệt là bao nhiêu?”. Ví dụ, doanh nghiệp cần tính chi phí cho sản phẩm M1 từ nguyên liệu, công đoạn, giờ máy và overhead.

### 2.2. Khi nào chọn nhánh phân bổ

Chọn allocation khi câu hỏi là: “Chi phí dịch vụ chung của phòng IT/HR/Facilities được phân phối cho đơn vị sử dụng theo tiêu thức nào?”. Ví dụ, chi phí hỗ trợ IT được phân bổ theo số lượng user hoạt động hoặc số ticket hợp lệ.

### 2.3. Không trộn hai kết quả

Không cộng kết quả phân bổ vào chi phí sản phẩm lần thứ hai nếu chi phí đó đã được hấp thụ trong activity rate hoặc overhead. Không vừa nạp chi phí trực tiếp vào receiver vừa phân bổ lại cùng khoản từ sender. Phải xác định nguồn chi phí, đường đi và tài khoản/đối tượng nhận trước khi chạy.

## 3. Xác định phạm vi trước khi chạy

Mỗi run cần có một run definition được Finance/Controlling phê duyệt. Không chạy theo phạm vi mặc định của màn hình nếu chưa xác nhận.

| Thuộc tính | Nội dung phải chốt |
| --- | --- |
| Company/legal entity | Pháp nhân hoặc công ty được xử lý |
| Controlling area | Phạm vi quản trị chi phí, nếu nền tảng sử dụng |
| Ledger/accounting principle | Ledger và nguyên tắc kế toán liên quan |
| Fiscal period | Kỳ, năm tài chính và trạng thái mở/đóng |
| Currency | Đồng tiền giao dịch, nội tệ và currency type |
| Plant/site | Nhà máy, kho hoặc địa điểm |
| Sender scope | Cost center, order, activity hoặc pool nguồn |
| Receiver scope | Sản phẩm, cost center, order, project hoặc đối tượng nhận |
| Cost element/account | Nhóm chi phí và tài khoản được phép |
| Run type | Simulation, test, actual, update, settlement hoặc posting |
| Effective date/version | Ngày hiệu lực và phiên bản rule/master data |
| Exclusion | Đối tượng bị loại và lý do |
| Owner/approver | Người chuẩn bị, kiểm tra và phê duyệt |

### 3.1. Xác định đúng kỳ

- Xác nhận kỳ hạch toán và kỳ quản trị.
- Xác định cutoff của giao dịch nguồn.
- Kiểm tra posting period đang mở cho loại bút toán cần tạo.
- Xác định xử lý giao dịch đến muộn hoặc điều chỉnh hồi tố.
- Không thay đổi ngày hiệu lực để ép giao dịch vào kỳ nếu chưa được Finance phê duyệt.

### 3.2. Xác định đúng phạm vi đối tượng

Một run có thể giới hạn ở một plant, một nhóm sản phẩm, một cost center hoặc một allocation cycle. Ghi rõ danh sách bao gồm và loại trừ. Nếu có nhiều pháp nhân/plant, không suy ra rằng chúng dùng cùng một rule, currency hoặc driver.

## 4. Governance và phân tách trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Cost Accountant/Controller | Chuẩn bị rule, xác nhận cost object, kiểm tra kết quả |
| Process Owner | Xác nhận logic nghiệp vụ và phạm vi |
| Data Owner | Xác nhận master data, driver và dữ liệu nguồn |
| Finance Manager | Phê duyệt phương pháp, ngưỡng và kết quả |
| ERP/Application Lead | Xác nhận cấu hình, job, log và trạng thái hệ thống |
| Operations/Production | Xác nhận sản lượng, thời gian, yield và dữ liệu vận hành |
| Internal Control/Audit | Kiểm tra phân quyền, dấu vết và kiểm soát |
| Run Operator | Thực hiện run theo lệnh đã duyệt và lưu bằng chứng |

Người chuẩn bị rule không tự phê duyệt kết quả nếu chính sách yêu cầu kiểm tra độc lập. Người có quyền chạy simulation không mặc nhiên có quyền post journal hoặc release kết quả chính thức.

## 5. Điều kiện tiên quyết chung

Trước cả costing và allocation, kiểm tra các nhóm dữ liệu sau:

### 5.1. Tổ chức và kế toán

- Company code/legal entity, controlling area, plant và cost center.
- Chart of accounts, ledger, currency và fiscal calendar.
- Posting period mở và loại chứng từ phù hợp.
- Cost element/account mapping.
- Profit center/segment và các dimension báo cáo.
- Quy tắc phân bổ chênh lệch, rounding và currency conversion.

### 5.2. Master data và dữ liệu nguồn

- Cost center còn hiệu lực đúng ngày chạy.
- Cost object, product, material, service và order tồn tại.
- UoM, currency, valuation class và account assignment đúng.
- Sender/receiver thuộc đúng tổ chức và có trạng thái hoạt động.
- Driver có dữ liệu cho kỳ và không bị thiếu/âm bất thường.
- Chi phí nguồn đã được ghi nhận đủ và không có batch/interface đang chờ chưa được xử lý.
- Dữ liệu có owner chịu trách nhiệm xác nhận.

### 5.3. Rule và cấu hình

- Costing variant/costing version hoặc phương pháp tính giá được phê duyệt.
- BOM, routing, recipe, work center và activity type có hiệu lực nếu áp dụng.
- Giá nguyên liệu, activity rate, overhead rate và quy tắc yield/scrap.
- Allocation cycle, segment, sender rule, receiver rule và tracing factor.
- Tài khoản ghi Nợ/Có và mapping sang GL.
- Rule rounding, residual và xử lý receiver không hợp lệ.
- Phiên bản rule và ngày hiệu lực.

Không tiếp tục nếu thiếu dữ liệu trọng yếu hoặc chưa rõ owner xác nhận.

## 6. Kiểm tra dữ liệu đầu vào trước khi chạy

Dùng checklist kiểm tra có thể tái lập, không chỉ kiểm tra bằng mắt.

| Kiểm tra | Cách thực hiện | Điều kiện đạt |
| --- | --- | --- |
| Completeness | So số lượng đối tượng nguồn với danh sách dự kiến | Không thiếu đối tượng trọng yếu |
| Validity | Kiểm tra trạng thái và ngày hiệu lực | Master data hợp lệ tại kỳ |
| Uniqueness | Kiểm tra khóa và bản ghi trùng | Không có duplicate ngoài thiết kế |
| Referential integrity | Kiểm tra liên kết sender/receiver/product/account | Không có tham chiếu mồ côi |
| Range | Kiểm tra số lượng, giá, giờ và driver | Không có giá trị bất thường chưa giải thích |
| Period | So ngày chứng từ và posting period | Đúng cutoff/kỳ |
| Currency/UoM | Kiểm tra currency và đơn vị đo | Quy đổi và đơn vị nhất quán |
| Reconciliation | So tổng chi phí nguồn với sổ phụ/GL | Có số baseline đã xác nhận |

### 6.1. Các dấu hiệu cần dừng

- Cost center hoặc receiver đã hết hiệu lực.
- Driver bằng 0 nhưng sender có số dư cần phân bổ.
- Tổng tỷ lệ phân bổ khác 100% mà không có residual rule.
- BOM/routing thiếu thành phần hoặc version không đúng ngày.
- Activity rate bằng 0 hoặc quá khác baseline.
- Chi phí nguồn chưa được post hoặc còn interface lỗi.
- Có journal hoặc run trước chưa được xử lý.
- Kỳ kế toán đã đóng.
- Người chạy không có quyền đúng phạm vi.

## 7. Nhánh A – Chuẩn bị chạy tính giá

Tính giá phải dựa trên phương pháp doanh nghiệp đã chọn. Không mặc định mọi ERP dùng cùng thuật toán hoặc cùng thời điểm ghi nhận.

### 7.1. Chốt đối tượng tính giá

Ví dụ đối tượng có thể là:

- Sản phẩm/vật tư.
- Lệnh sản xuất.
- Dịch vụ hoặc project.
- Hoạt động nội bộ.
- Giá trị tồn kho theo plant/valuation area.

Ghi rõ unit of measure, lot size, currency, kỳ và version. Đảm bảo giá tính ra có thể so sánh với đơn vị dữ liệu nguồn.

### 7.2. Kiểm tra cấu trúc chi phí

Tùy mô hình, cấu trúc có thể gồm:

- Nguyên vật liệu trực tiếp.
- Nhân công trực tiếp.
- Máy móc/hoạt động sản xuất.
- Chi phí sản xuất chung.
- Chi phí gia công ngoài.
- Chi phí phụ trợ được phép vốn hóa.
- Chi phí loại trừ theo chính sách.

BOM xác định thành phần và định mức; routing/recipe xác định công đoạn và mức tiêu hao hoạt động. Phải kiểm tra version, ngày hiệu lực, lot size, scrap/yield và alternate item.

### 7.3. Kiểm tra giá và tỷ lệ

- Giá nguyên liệu theo nguồn định giá được phê duyệt.
- Activity rate theo cost center/activity type và kỳ.
- Overhead rate và base tính.
- Currency conversion và ngày tỷ giá.
- Giá mua ngoài và điều kiện chi phí.
- Giá trị phụ phẩm/by-product nếu có.
- Quy tắc làm tròn.

Nếu giá đầu vào chưa được xác nhận, không dùng giá tạm để phát hành kết quả chính thức.

### 7.4. Phân biệt planned/standard và actual

- **Planned/standard cost:** dựa trên định mức, giá và version được duyệt; thường dùng cho kế hoạch/định giá theo chính sách.
- **Actual cost:** dựa trên chi phí thực tế phát sinh và quy tắc phân bổ/hấp thụ trong kỳ.
- **Preliminary estimate:** ước tính sơ bộ phục vụ phân tích, chưa chắc được phép post.

Không dùng cost estimate sơ bộ thay cho actual close hoặc standard release nếu policy yêu cầu quy trình khác.

## 8. Nhánh B – Chuẩn bị chạy phân bổ chi phí

Allocation cần định nghĩa rõ nguồn chi phí, đối tượng nhận, driver và cách xử lý phần không phân bổ.

### 8.1. Sender và receiver

- **Sender:** nơi chi phí đang được tập hợp, ví dụ cost center IT-SVC.
- **Receiver:** nơi sử dụng dịch vụ hoặc hưởng lợi, ví dụ cost center SALES, WHSE và FIN.
- **Allocation pool:** tập hợp các khoản chi phí được phép phân bổ.
- **Cycle/segment:** nhóm rule và bước phân bổ được thực hiện theo thứ tự.
- **Driver:** tiêu thức phản ánh mức độ sử dụng hoặc hưởng lợi.

Không đưa vào cùng pool các khoản chi phí có bản chất khác nhau nếu policy yêu cầu xử lý riêng, ví dụ chi phí bị loại trừ, chi phí vốn hóa hoặc khoản phải phân bổ theo hợp đồng riêng.

### 8.2. Chọn driver phù hợp

| Pool chi phí | Driver có thể phù hợp | Điều cần xác minh |
| --- | --- | --- |
| IT service | User hoạt động, ticket, thiết bị | Định nghĩa user/ticket và thời điểm chốt |
| Facilities | Diện tích sử dụng, headcount | Diện tích hoặc headcount theo kỳ |
| HR shared service | Headcount, số hồ sơ xử lý | Phạm vi nhân sự và loại dịch vụ |
| Warehouse support | Số dòng xuất/nhập, pallet, lượt xử lý | Độ tin cậy của transaction count |
| Maintenance | Machine hours, work order hours | Đồng hồ máy và trạng thái bảo trì |
| Quality | Số lô kiểm tra, giờ kiểm nghiệm | Phân biệt kiểm tra định kỳ và phát sinh |

Driver phải có mối liên hệ hợp lý với lợi ích hoặc mức sử dụng. Chọn driver chỉ vì dễ lấy dữ liệu có thể tạo phân bổ không công bằng.

### 8.3. Quy tắc tính tỷ lệ

Với một sender pool được phân bổ theo driver:

`Tỷ lệ receiver i = Driver_i / Tổng driver hợp lệ`

`Chi phí phân bổ receiver i = Pool đủ điều kiện × Tỷ lệ receiver i`

Tổng tỷ lệ của các receiver phải bằng 100% hoặc có residual rule được phê duyệt. Nếu có receiver bị loại, phải xác định cách tính lại mẫu số và cách xử lý phần dư.

### 8.4. Chọn phương pháp phân bổ

- **Direct allocation:** phân bổ trực tiếp từ sender tới receiver.
- **Step-down/sequential:** sender dịch vụ được phân bổ theo thứ tự; kết quả bước trước có thể ảnh hưởng bước sau.
- **Reciprocal/iterative:** xem xét dịch vụ hỗ trợ qua lại giữa các sender; chỉ dùng khi hệ thống và policy hỗ trợ.
- **Assessment/distribution:** cách ghi nhận chi phí theo cơ chế tài khoản/đối tượng được cấu hình.

Tên gọi và cách hạch toán khác nhau theo ERP. Phải dùng phương pháp đã được Finance phê duyệt, kiểm tra tác động tài khoản và tránh chạy hai cycle cùng phân bổ một pool.

## 9. Ví dụ tính giá sản phẩm

Ví dụ minh họa cho một sản phẩm M1, đơn vị VND:

| Thành phần | Chi phí/đơn vị |
| --- | ---: |
| Nguyên liệu trực tiếp | 120.000 |
| Nhân công trực tiếp | 30.000 |
| Overhead sản xuất | 20.000 |
| **Tổng giá thành** | **170.000** |

Nếu sản lượng tính giá là 100 chiếc:

`Tổng chi phí = 170.000 × 100 = 17.000.000 VND`

Trước khi chấp nhận, kiểm tra:

- 100 chiếc là sản lượng hợp lệ theo kỳ.
- Định mức nguyên liệu và routing đúng version.
- Chi phí 20.000 overhead chưa bị tính thêm lần nữa ở bước khác.
- Đơn vị tính và currency đúng.
- Giá/chi phí không bao gồm khoản bị loại trừ theo policy.
- Tổng cost component khớp với total cost.

Ví dụ này chỉ minh họa phép cộng. Công thức thực tế phải theo phương pháp costing và chính sách vốn hóa của doanh nghiệp.

## 10. Ví dụ phân bổ chi phí

Cost center IT-SVC có pool chi phí đủ điều kiện là 12.000.000 VND trong kỳ. Finance duyệt phân bổ theo số giờ hỗ trợ được ghi nhận:

| Receiver | Driver (giờ) | Tỷ lệ | Chi phí phân bổ |
| --- | ---: | ---: | ---: |
| SALES | 200 | 200/600 = 33,333% | 4.000.000 |
| WHSE | 300 | 300/600 = 50% | 6.000.000 |
| FIN | 100 | 100/600 = 16,667% | 2.000.000 |
| **Tổng** | **600** | **100%** | **12.000.000** |

Bút toán quản trị minh họa:

- Debit SALES: 4.000.000.
- Debit WHSE: 6.000.000.
- Debit FIN: 2.000.000.
- Credit IT-SVC: 12.000.000.

Tổng receiver debit bằng sender credit. Nếu allocation chỉ là chuyển chi phí nội bộ trong cùng controlling scope, tổng chi phí toàn phạm vi không đổi; chi phí chỉ chuyển vị trí. Cách ghi GL/CO cụ thể phụ thuộc cấu hình.

## 11. Trình tự chạy chu kỳ đầu tiên

Dùng quy trình có checkpoint để có thể dừng trước khi tạo tác động chính thức.

1. **Chốt run scope:** xác nhận kỳ, tổ chức, đối tượng, loại run và owner.
2. **Chốt dữ liệu nguồn:** xác nhận posting/interface/batch đã hoàn tất hoặc ghi rõ phần loại trừ.
3. **Kiểm tra master data:** cost center, product, sender, receiver, driver và version.
4. **Kiểm tra rule:** costing variant hoặc allocation cycle, account mapping, currency và ngày hiệu lực.
5. **Chụp baseline:** lưu số dư nguồn, tổng pool, số lượng driver và báo cáo liên quan.
6. **Chạy validation:** kiểm tra completeness, validity, duplicate và dependency.
7. **Chạy simulation/test run:** không tạo bút toán hoặc thay đổi giá trị chính thức ngoài thiết kế.
8. **Phân tích log:** xem warning, error, excluded object, zero balance và receiver không hợp lệ.
9. **Đối chiếu kết quả:** kiểm tra theo object, sender, receiver, cost component và tổng.
10. **Xin phê duyệt:** Finance/Process Owner xác nhận kết quả và ngoại lệ.
11. **Chạy actual/post:** thực hiện bằng tài khoản có quyền, theo đúng run ID và kỳ.
12. **Đối chiếu sau post:** kiểm tra journal, subledger, cost object và báo cáo.
13. **Đóng run:** lưu bằng chứng, trạng thái và bàn giao cho vận hành.

### 11.1. Checkpoint trước actual run

Chỉ chuyển từ simulation sang actual khi:

- Không có lỗi critical.
- Tổng nguồn và tổng đích đối chiếu được.
- Driver và rule đã được xác nhận.
- Receiver hợp lệ.
- Không có run trước chưa xử lý.
- Finance/Controller ký.
- Kỳ kế toán và quyền post phù hợp.
- Có phương án reversal/rollback nếu kết quả sai.

## 12. Kiểm tra kết quả simulation

Không chỉ nhìn trạng thái “completed”. Cần đọc kết quả theo từng lớp.

### 12.1. Với costing

- Đối tượng nào được tính giá, đối tượng nào bị loại.
- Cost component có đúng nguồn và giá.
- Số lượng, yield, scrap và lot size.
- Giá thành đơn vị và tổng giá trị.
- Chênh lệch so với standard/previous period.
- Tài khoản hoặc đối tượng nhận kết quả.
- Warning về thiếu BOM/routing/activity rate.
- Các khoản bị loại trừ hoặc chưa phân bổ.

### 12.2. Với allocation

- Tổng pool sender trước phân bổ.
- Tổng driver và driver theo receiver.
- Tỷ lệ từng receiver.
- Số tiền debit/credit.
- Sender còn số dư hay không và lý do.
- Receiver bị loại hoặc không hợp lệ.
- Phần residual/rounding.
- Cycle/segment có chạy đúng thứ tự.
- Có khoản đã được phân bổ ở cycle khác hay không.

### 12.3. Kiểm tra chênh lệch

So với kỳ trước hoặc baseline chỉ để phát hiện bất thường, không tự động coi khác biệt là lỗi. Một chênh lệch lớn cần được giải thích bằng sản lượng, giá, mix, driver, thay đổi cấu trúc hoặc chính sách.

## 13. Đối chiếu sau khi chạy

### 13.1. Đối chiếu tổng nguồn và đích

Với allocation:

`Tổng chi phí đủ điều kiện tại sender = Tổng chi phí nhận tại receivers + residual được duyệt`

Nếu không có residual rule, phần dư phải bằng 0 theo quy tắc làm tròn đã thống nhất.

Với costing:

`Total cost = Tổng các cost component hợp lệ`

Đối chiếu tổng quantity/value với sản lượng, tồn kho, order hoặc đối tượng được tính giá.

### 13.2. Đối chiếu tài khoản và đối tượng

- Sender credit/receiver debit đúng cost element/account.
- Cost center/profit center đúng.
- Ledger và currency đúng.
- Không có journal duplicate.
- Không phát sinh bút toán ngoài phạm vi.
- Tổng chi phí toàn controlling scope không bị tăng/giảm ngoài rule.
- Báo cáo quản trị và GL phản ánh cùng run/period.

### 13.3. Không cộng trùng giữa các chu kỳ

Nếu một khoản chi phí đã được phân bổ từ IT-SVC sang SALES, không chạy một cycle khác phân bổ lại cùng khoản từ IT-SVC. Nếu cost estimate đã hấp thụ activity rate, không cộng lại cùng chi phí trực tiếp lần thứ hai. Kiểm tra run ID, source pool và journal reference trước khi chạy lại.

## 14. Xử lý ngoại lệ thường gặp

| Ngoại lệ | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Sender có chi phí nhưng không có receiver | Thiếu driver hoặc rule | Dừng, xác minh driver và receiver |
| Receiver nhận 0 | Driver bằng 0 hoặc bị loại | Xác nhận loại trừ có chủ đích |
| Tổng phân bổ nhỏ hơn pool | Residual, rounding hoặc receiver thiếu | Đối chiếu chi tiết, không tự đẩy vào receiver bất kỳ |
| Tổng phân bổ lớn hơn pool | Trùng cycle, tỷ lệ >100% hoặc duplicate | Dừng và điều tra |
| Costing không tìm thấy BOM/routing | Master data thiếu hoặc sai hiệu lực | Data Owner sửa và xác nhận |
| Giá thành tăng bất thường | Giá nguyên liệu, activity rate hoặc yield đổi | Phân tích variance theo component |
| Kỳ đã đóng | Sai thời điểm hoặc period control | Không đổi ngày để bypass; chuyển Finance |
| Receiver sai pháp nhân | Rule/scope sai | Dừng run và sửa mapping được duyệt |
| Posting lỗi một phần | Một số journal commit, một số lỗi | Xác định trạng thái từng chứng từ trước retry |
| Run bị timeout, chưa rõ kết quả | Mất phản hồi sau commit | Tra cứu run ID/journal trước khi chạy lại |

### 14.1. Không retry mù

Nếu hệ thống timeout sau khi submit, trước hết tra cứu run ID, job status, journal reference và kết quả ở đích. Retry không kiểm soát có thể tạo phân bổ hoặc posting trùng.

## 15. Phê duyệt, posting và reversal

### 15.1. Phê duyệt trước khi post

Bộ hồ sơ phê duyệt nên có:

- Run ID, kỳ và phạm vi.
- Loại run và phương pháp.
- Tổng sender/pool và tổng receiver.
- Driver và nguồn dữ liệu.
- Cost component hoặc tỷ lệ phân bổ.
- Warning, error và exception.
- So sánh với baseline.
- Kết quả simulation và reconciliation.
- Người chuẩn bị, người kiểm tra và người phê duyệt.

### 15.2. Posting có kiểm soát

- Chạy đúng run ID và kỳ.
- Xác nhận posting period còn mở.
- Dùng tài khoản đúng quyền.
- Không thay đổi rule sau phê duyệt mà không tạo version mới.
- Theo dõi journal được tạo và trạng thái job.
- Xác nhận không có posting duplicate.
- Lưu timestamp và người thực hiện.

### 15.3. Khi cần đảo hoặc chạy lại

Nếu actual run sai:

1. Dừng các run phụ thuộc.
2. Xác định phạm vi journal và đối tượng bị ảnh hưởng.
3. Bảo toàn log, run ID, input và output.
4. Thông báo Finance/Process Owner.
5. Dùng reversal/correction theo quy trình được hỗ trợ.
6. Đối chiếu số dư sau reversal.
7. Sửa rule hoặc dữ liệu nguồn, có phê duyệt.
8. Tạo run ID mới và simulation lại.
9. Chỉ post sau khi có sign-off mới.

Không xóa journal hoặc sửa trực tiếp bảng dữ liệu để làm sạch kết quả.

## 16. Kiểm soát kỳ đầu vận hành

Kỳ đầu có rủi ro cao vì dữ liệu, master data và thói quen vận hành mới được sử dụng lần đầu.

- Tăng cường kiểm tra dữ liệu nguồn trước cutoff.
- Chọn phạm vi pilot có thể kiểm soát nếu thiết kế cho phép.
- Có người kiểm tra độc lập cho run đầu tiên.
- Đối chiếu kết quả với nguồn và baseline.
- Giám sát job và interface phụ thuộc.
- Ghi nhận vấn đề và quyết định ngoại lệ.
- Chỉ mở rộng phạm vi sau khi kết quả đầu tiên được xác nhận.

Không chạy trên toàn bộ pháp nhân/plant chỉ để tiết kiệm thời gian nếu chưa chứng minh được rule và dữ liệu trên phạm vi thử đại diện.

## 17. Bằng chứng và hồ sơ bàn giao

Lưu tối thiểu:

1. Run request và phê duyệt phạm vi.
2. Kỳ, company, plant, cost center và object selection.
3. Phiên bản costing/allocation rule.
4. Snapshot hoặc báo cáo dữ liệu nguồn.
5. Driver và nguồn dữ liệu driver.
6. Simulation log và error/warning.
7. Kết quả costing hoặc allocation theo đối tượng.
8. Báo cáo reconciliation sender/receiver/GL.
9. Journal/posting reference.
10. Reversal/retry nếu có.
11. Người chạy, người kiểm tra và người phê duyệt.
12. Exception register và hành động tiếp theo.

Không lưu credential hoặc dữ liệu nhạy cảm không cần thiết trong run log. Bằng chứng cần liên kết được tới run ID và phiên bản rule.

## 18. Bộ test SIT/UAT tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| CCA-01 | Chạy costing với BOM/routing và giá hợp lệ | Tính đủ cost component và tổng giá |
| CCA-02 | Thiếu BOM hoặc routing | Báo lỗi rõ; không tạo kết quả chính thức |
| CCA-03 | Activity rate bằng 0 | Dừng hoặc cảnh báo theo policy; không âm thầm bỏ chi phí |
| CCA-04 | Thay đổi version có hiệu lực kỳ sau | Run hiện tại dùng đúng version của kỳ |
| CCA-05 | Allocation sender có driver hợp lệ | Tổng receiver bằng pool theo rule |
| CCA-06 | Driver bằng 0 nhưng sender có chi phí | Dừng hoặc xử lý residual theo policy |
| CCA-07 | Receiver hết hiệu lực | Không phân bổ sang receiver không hợp lệ |
| CCA-08 | Tỷ lệ phân bổ khác 100% | Phát hiện phần dư/vượt; yêu cầu xử lý |
| CCA-09 | Hai cycle cùng chọn một pool | Phát hiện nguy cơ phân bổ trùng |
| CCA-10 | Simulation thành công, actual post được phê duyệt | Journal tạo đúng một lần |
| CCA-11 | Timeout sau khi submit actual run | Tra cứu run/journal trước retry |
| CCA-12 | Posting lỗi một phần | Xác định từng đối tượng và xử lý có kiểm soát |
| CCA-13 | Reversal và chạy lại bằng run ID mới | Kết quả cũ được đảo, kết quả mới đối chiếu được |
| CCA-14 | User thiếu quyền post | Bị từ chối; không tạo journal |
| CCA-15 | Đối chiếu sau run | Sender, receiver, cost object và GL khớp |

## 19. Bài tập thực hành

### Đề bài A – Tính giá sản phẩm

Sản phẩm M1 có chi phí đơn vị dự kiến:

- Nguyên liệu trực tiếp: 120.000 VND.
- Nhân công trực tiếp: 30.000 VND.
- Overhead sản xuất: 20.000 VND.
- Sản lượng hợp lệ: 100 chiếc.

**Yêu cầu:**

1. Tính tổng giá thành đơn vị.
2. Tính tổng chi phí cho 100 chiếc.
3. Liệt kê master data và version cần xác minh.
4. Nêu các điều kiện phải kiểm tra trước khi release/post.
5. Xác định cách xử lý nếu overhead đã được hấp thụ trong activity rate để tránh tính trùng.

### Đề bài B – Phân bổ chi phí

Cost center IT-SVC có 12.000.000 VND chi phí đủ điều kiện. Driver giờ hỗ trợ trong kỳ:

| Receiver | Giờ hỗ trợ |
| --- | ---: |
| SALES | 200 |
| WHSE | 300 |
| FIN | 100 |

**Yêu cầu:**

1. Tính tổng driver và tỷ lệ từng receiver.
2. Tính số tiền phân bổ cho mỗi receiver.
3. Kiểm tra tổng receiver debit với sender credit.
4. Nêu cách xử lý nếu receiver WHSE hết hiệu lực hoặc driver của FIN bằng 0.
5. Nêu bằng chứng cần lưu trước và sau actual run.

### Gợi ý tự đối chiếu

- M1: 120.000 + 30.000 + 20.000 = 170.000 VND/chiếc; 100 chiếc = 17.000.000 VND.
- Tổng driver: 200 + 300 + 100 = 600 giờ.
- SALES: 33,333% = 4.000.000 VND.
- WHSE: 50% = 6.000.000 VND.
- FIN: 16,667% = 2.000.000 VND.
- Tổng phân bổ: 12.000.000 VND; phải khớp pool nếu không có residual được duyệt.
- Không tự phân bổ sang receiver hết hiệu lực hoặc tự đặt driver thay thế.

## 20. Checklist nghiệm thu chu kỳ đầu tiên

- [ ] Run scope, kỳ, pháp nhân, plant và object được phê duyệt.
- [ ] Source data đã chốt và đối chiếu.
- [ ] Master data và version có hiệu lực đúng kỳ.
- [ ] Costing method hoặc allocation cycle đúng policy.
- [ ] Driver và nguồn dữ liệu driver được xác nhận.
- [ ] Sender/receiver và account mapping hợp lệ.
- [ ] Simulation hoàn tất và warning/error được xử lý.
- [ ] Kết quả theo đối tượng được đối chiếu, không chỉ tổng.
- [ ] Không có chi phí phân bổ trùng hoặc cost component tính trùng.
- [ ] Finance/Controller ký kết quả trước actual/post.
- [ ] Posting period và quyền post được xác nhận.
- [ ] Journal/run ID được lưu và không có duplicate.
- [ ] Reversal/retry có quy trình và bằng chứng.
- [ ] Exception có owner và thời hạn.
- [ ] Hồ sơ được bàn giao cho Finance, Operations và Support.

**Điểm cần ghi nhớ:** chu kỳ tính giá hoặc phân bổ đầu tiên phải bắt đầu từ phạm vi và phương pháp đã được phê duyệt, không phải từ nút Run. Hãy xác nhận dữ liệu, version, driver và kỳ; chạy simulation; đối chiếu theo từng đối tượng; xin phê duyệt; rồi mới actual/post. Kết quả chỉ được nghiệm thu khi tổng nguồn–đích, chi tiết đối tượng, tài khoản và dấu vết đều nhất quán, không có khoản trùng hoặc ngoại lệ chưa được chấp thuận.

