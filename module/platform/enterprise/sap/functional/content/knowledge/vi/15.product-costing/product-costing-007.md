# Theo dõi chi phí thực tế trên production order hoặc đối tượng tính giá thành phù hợp

Một production order có số dư bằng 0 chưa chắc đã không tốn chi phí: lệnh có thể đã nhận nhiều chi phí rồi được ghi có bởi nhập kho và settlement. Ngược lại, số dư lớn khi mới nhập một phần thành phẩm chưa đủ để kết luận sản xuất vượt định mức. Theo dõi actual cost cần hiểu đúng đối tượng nhận chi phí, loại giao dịch, kỳ ghi sổ, lượng đầu ra và trạng thái xử lý.

Bài hướng dẫn truy từnghiệp vụ MM/PP/CO/FI đến actual line items, phân biệt **chi phí đầu vào, giá trị ghi có nhập kho, số dư, WIP và variance**. Tình huống giả lập ACT-07 đi từ xuất vật tư đến nhập kho, overhead, revaluation và settlement để người học cân đối được từng bước.

Các số trong bài là kết quả kỳ vọng của case học tập, không phải xác nhận đã chạy một hệ thống SAP. Bài không cung cấp lệnh ghi dữ liệu, không tự thực hiện giao dịch sản xuất hoặc đóng kỳ trên tenant thật.

## 1. Chọn đúng đối tượng trước khi đọc chi phí

### 1.1. Production order có thể là đối tượng Logistics nhưng không phải nơi phân tích cuối

Cần xác định actual costs đang được thu trên:

 | Đối tượng/phương pháp | Phạm vi phù hợp | Điều phải kiểm |
 | --- | --- | --- |
 | Production order | Một lô trong sản xuất rời rạc | Lệnh có thực sự nhận chi phí hay chuyển thu vào PCC? |
 | Process order | Lô trong sản xuất quá trình | Order/item, recipe, output và phương pháp phân bổ |
 | Product cost collector — PCC | Theo sản phẩm/quy trình và kỳ | Liên kết manufacturing order/production version, period và quy tắc thu |
 | Sales order item/cost object khác | Kịch bản make-to-order hoặc thiết kế đặc thù | Valuated/non-valuated stock, receiver và phương pháp được triển khai |
 | Cost object hierarchy | Phân tích/thu chi phí theo cấu trúc được thiết kế | Node, assigned objects và phân phối actual costs |
 | Order item trong joint production | Nhiều output/co-product | Phân phối chi phí header và receiver theo thiết kế |

Không chọn một internal order ngẫu nhiên để thay production order chỉ vì nó hiện trong report. Đối tượng phải phù hợp nghiệp vụ, account assignment và closing design.

SAP phân biệt phân tích theo lot và theo period tại [Product Cost by Order versus Product Cost by Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/e9e314532403e50be10000000a441470.html?ai=true&locale=en-US). Sự tồn tại của production order không tự xác định phương pháp cost controlling.

### 1.2. Khi dùng PCC

PCC có thể nhận actual costs phát sinh từnghiệp vụ Logistics liên quan manufacturing order; trong repetitive manufacturing, PCC là đối tượng cost controlling điển hình. Vì vậy một production order có ít hoặc không có actual amount có thể do chi phí nằm ở PCC, chưa chắc giao dịch bị mất.

Tham khảo [Product Cost Collector](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/0bac39531d37e447e10000000a441470.html).

Khi bắt đầu điều tra, lập bảng nối:

~~~text
Production/process order:
Order item và material:
Plant/production version:
Cost controlling method:
Actual cost object/PCC:
Cost object identity và validity:
Settlement/posting receiver:
Period/ledger/currency:
~~~

Không cộng actual amount từ order và PCC mà chưa xác định chúng là hai khoản độc lập hay hai cách truy cùng luồng chi phí.

### 1.3. Hai trục cần phân biệt

Có hai câu hỏi riêng:

1. **Thu và phân tích theo đối tượng nào:** order theo lot, PCC theo period hoặc đối tượng khác.
2. **Tính/settle theo cơ chế nào:** quy trình period-end truyền thống, event-based hoặc phương án được hỗ trợ của triển khai.

Không đồng nhất “PCC” với “mọi thứ chỉ cập nhật cuối tháng”, hoặc “production order” với “tất cả WIP/variance luôn tự cập nhật theo event”. Product, edition, release và scope quyết định chức năng thực tế.

## 2. Xác định phạm vi số đang đọc

### 2.1. Phiếu phạm vi tối thiểu

 | Thành phần | Cần chốt |
 | --- | --- |
 | Hệ thống | Product, edition, release, tenant/client |
 | Đối tượng | Order/PCC/item/node và quy tắc liên kết |
 | Tổ chức | Company code/plant/controlling area theo môi trường |
 | Thời gian | Fiscal year, period, posting-date range và thời điểm trích |
 | View | Actual input cost, debit/credit, balance, target, WIP, variance hay settlement |
 | Ledger | Ledger hoặc valuation view được hỗ trợ |
 | Currency | Currency type, currency và đơn vị hiển thị |
 | Trạng thái | Lệnh đang chạy, partial delivery, DLV, TECO, closed theo thực tế |
 | Nguồn | App/report/line-item tool và filter |
 | Cutoff | Đã có overhead, revaluation, settlement và late posting nào? |
 | Quyền | Actor có đủ scope dữ liệu cần đối chiếu không? |

Một report kỳ 4 khác một report lifetime lệnh. Một ledger có giá khác ledger khác không được cộng chung. Tên run hoặc tên file “APR” không chứng minh filter đúng kỳ.

### 2.2. Các thước đo không thay thế nhau

 | Thước đo | Câu hỏi |
 | --- | --- |
 | Actual input cost | Đã tiêu hao/nhận phân bổ nguồn lực bao nhiêu trong phạm vi? |
 | Debit cost object | Các dòng tăng chi phí/ghi Nợ theo nhóm giao dịch nào? |
 | Credit do nhập kho | Lệnh được ghi Có bao nhiêu theo output valuation? |
 | Balance trước settlement | Debit ròng trừ credit nhập kho và các credit khác trong scope |
 | WIP | Giá trị dở dang được xác định theo phương pháp và điều kiện |
 | Variance | Chênh theo cơ sở target/control costs và cách tính được triển khai |
 | Settlement | Giá trị được chuyển tới receiver theo rule |
 | Balance sau settlement | Phần còn lại sau các bước chuyển, không phải actual consumption bằng 0 |

Report có thể hiển thị sign/label khác. Chốt quy ước trước so và giữ business transaction type để phân loại.

### 2.3. Quy ước dấu của bài

Trong sổ ACT-07:

~~~text
Debit đầu vào: dương.
Reversal/correction giảm debit: âm trong cùng nhóm.
Credit nhập kho: ghi cột credit dương.
Balance trước settlement = net input debit - credit nhập kho.
Settlement được theo dõi riêng khi đã đến bước đó.
~~~

Đây là quy ước phân tích, không phải khẳng định mọi report SAP hiển thị đúng cột/dấu này. Nếu export dùng signed amount, chuyển một lần và giữ raw sign để kiểm. Không đổi dấu hai lần khi cộng reversal.

## 3. Dòng chảy từnghiệp vụ đến actual line items

### 3.1. Các nhóm phát sinh chính

 | Nghiệp vụ | Tác động thường cần kiểm trên cost object | Bằng chứng |
 | --- | --- | --- |
 | Goods issue cho sản xuất | Debit tiêu hao vật tư | Material document và dòng accounting/cost liên quan |
 | Trả/đảo goods issue | Giảm debit hoặc đảo theo chứng từ | Reference original–reversal và quantity/value |
 | Confirmation có activity allocation | Debit activity, credit sender theo quy trình | Confirmation và allocation line items |
 | Manual activity allocation/reposting | Điều chỉnh activity cost | Sender/receiver, quantity, value và reason |
 | External procurement/service có account assignment phù hợp | Chi phí theo GR/IR/invoice và valuation | PO/account assignment, receipt/invoice và cost line |
 | Direct FI posting được phép | Debit/credit đúng đối tượng | Journal entry và account assignment |
 | Actual overhead | Debit overhead theo base/rate | Run, sheet, base, sender/credit và cost line |
 | Revaluation at actual rates | Chênh giá activity theo cơ chế | Rate source, run và delta line |
 | Goods receipt thành phẩm | Credit manufacturing cost object theo output valuation | Quantity/value và material/accounting document |
 | Settlement/WIP/variance processing | Dòng chuyển hoặc valuation theo phương pháp | Rule, run/event, receiver và journal/cost detail |

Không phải mọi confirmation tự có đủ tất cả nhóm trên. Auto GR/backflush/activity allocation phụ thuộc cấu hình và nội dung lần xác nhận.

SAP trình bày việc actual costs được thu từ các giao dịch tích hợp và credit khi nhập kho tại [Actual Costs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/e7f14152fe4eaa1ae10000000a445394.html). Bài dùng bản đồ nghiệp vụ để kiểm, không gán một tài khoản hoặc movement type cố định cho mọi triển khai.

### 3.2. Chứng từ Logistics không tự bằng mọi dòng chi phí

Một material document có thể có nhiều items; journal entry có nhiều lines; một confirmation có thể dẫn tới activity và goods movements khác nhau. Cần nối ở đúng mức:

~~~text
Business event/reference
  → source document + item
  → order/operation/cost object
  → accounting/cost document + line
  → ledger/currency/amount/quantity.
~~~

Không join theo document header rồi cộng amount lặp cho mọi component. Không cộng cả hai phía Nợ/Có của toàn journal vào actual debit của lệnh.

Chỉ lấy các dòng thuộc cost object và nhóm business transaction đang so. Các dòng offset/sender cần dùng làm đối chiếu, không cộng thêm vào cùng chi phí nhận.

### 3.3. GR thành phẩm là credit, không phải hoàn lại tiền

Với output được định giá trong phạm vi case, nhập kho làm tăng tồn kho thành phẩm và ghi Có lệnh theo giá trị nhận. Nó không hoàn lại cash và không xóa lịch sử tiêu hao.

Do đó:

~~~text
Input debit 19.062.000.
GR credit 18.000.000.
Balance 1.062.000.
~~~

Không gọi 1.062.000 là “toàn bộ chi phí sản xuất”. Đó là số dư theo phạm vi ở thời điểm trước settlement. Actual input vẫn là 19.062.000.

Giá trị GR có thể là valuation sơ bộ theo price control/valuation context. Không suy nó luôn bằng actual input cost hoặc bằng order plan.

## 4. Theo dõi vật tư thực tế

### 4.1. Quantity, value và reference phải cùng khớp

Với một dòng issue, thu:

- Material, batch/valuation type nếu có.
- Quantity, UoM và conversion.
- Posting date, document date và entry time.
- Movement/business transaction thực tế.
- Order/PCC/account assignment.
- Giá trị và currency/ledger context.
- Reference/cancellation status.
- Người thực hiện và lý do nếu cần theo quy trình.

Không lấy lượng reservation hoặc BOM planned quantity làm actual issue quantity. Reservation có thể còn mở dù đã issue một phần; actual phải từ chứng từ đã post trong scope.

### 4.2. Dùng giá trị tiêu hao đã ghi để đối chiếu actual

Có thể kiểm quantity  ×  effective posted unit value khi cơ sở giá rõ, nhưng giá thực tế trên lệnh cần nối với valuation document. Không thay bằng giá nhà cung cấp mới nhất nếu goods issue được ghi theo valuation khác.

Ví dụ stock material price control S có thể ghi tiêu hao theo standard price đang áp dụng; purchasing invoice chênh giá ở thời điểm khác không tự đi thẳng vào cùng order consumption line. Material Ledger/actual costing hoặc cách xử lý khác cần được xác định riêng.

Bài không giả định mọi price control V, split valuation, multiple ledger hoặc actual costing đều xử lý giống nhau. Với kịch bản đó, ghi price basis và chứng từ tương ứng thay vì dùng một quy tắc giản lược.

### 4.3. Backflush và hàng đợi lỗi

Confirmation được lưu không chứng minh mọi goods issue dự kiến đã post. Cần kiểm kết quả goods movements liên quan và ngoại lệ/hàng đợi của giải pháp.

Nếu vật tư thiếu tồn hoặc dữ liệu không hợp lệ, một phần nghiệp vụ có thể cần xử lý tiếp. Không post manual issue ngay chỉ vì chưa thấy line trong report, rồi sau đó job retry lại tạo thêm tiêu hao.

Trước bù, xác định:

1. Event gốc đã tạo goods movement hay chỉ proposal?
2. Có message pending/failed không?
3. Quantity nào đã post thành công?
4. Cách reprocessing được hỗ trợ là gì?
5. Làm sao tránh manual và retry tạo hai lần?
6. Readback cuối cho cùng event/order là bao nhiêu?

Không bịa tên queue/transaction phổ quát. Dùng công cụ đúng sản phẩm/release.

### 4.4. Reversal giữ audit trail

Nếu issue nhầm, đảo theo quy trình được hỗ trợ và nối original–reversal. Đừng xóa dòng khỏi file phân tích để làm net đúng.

Cần hai view:

- Gross history: có dòng gốc và dòng đảo, đủ audit.
- Net quantity/value: tổng signed amounts của cùng phạm vi.

Một reversal có posting period khác làm từng kỳ khác nhau dù lifetime net bằng 0. Nếu giá trị đảo không bằng giá trị gốc trong tình huống cụ thể, kiểm cơ sở valuation và chứng từ; không tự ép bằng cách sửa export.

## 5. Theo dõi activity thực tế

### 5.1. Confirmation, yield và activity là đại lượng khác nhau

Một confirmation có thể có yield, scrap, rework và activity quantities. Không tự nhân yield với planned hours rồi gọi đó là actual hours khi người dùng đã xác nhận giá trị khác.

Thu đúng operation/phase và activity type:

~~~text
Confirmation reference:
Operation/phase:
Yield/scrap/rework quantity và unit:
Activity quantity và unit:
Cost center/activity type:
Cost object:
Posting period:
Rate/source:
Cost amount:
Related goods movements:
Cancellation/reposting references:
~~~

Không cộng machine hours và labor hours thành một “tổng giờ hiệu quả” nếu mục tiêu là so từng resource; hai đại lượng có thể đồng thời diễn ra và có rates khác.

### 5.2. Actual posting có thể dùng rate kế hoạch trong kỳ

Actual activity quantity đã được xác nhận có thể được định giá theo rate mà cấu hình chọn tại thời điểm allocation, rồi được revalue theo actual rate ở bước sau nếu phương pháp có dùng.

Vì vậy “actual cost posted” không có nghĩa mọi thành phần đã là final actual price. Phải ghi mức xử lý tại cutoff.

SAP mô tả allocation và valuation theo costing variant/valuation variant liên quan tại [Actual Costs — Production Accounting Postings](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/e7f14152fe4eaa1ae10000000a445394-2178.html?q=KB15N&version=2023.latest).

Không đổi plan version hoặc rate master giữa kỳ chỉ để report actual giảm. Điều chỉnh phải theo nơi sở hữu rate và trình tự closing, có delta và readback.

### 5.3. Không cộng payroll lần nữa

Nếu activity allocation đã chuyển một phần chi phí nhân công/máy từ cost center sang lệnh, việc cộng payroll toàn bộ cost center thêm vào lệnh có thể đếm hai lần.

Đối chiếu hai phía sender–receiver để chứng minh allocation, nhưng chỉ tính phần nhận phù hợp khi lập input cost của lệnh. Sender credit không phải một khoản cost âm bổ sung để trừ lần nữa trên receiver.

Rate có thể chứa nhiều yếu tố như lương, năng lượng, khấu hao; primary cost split làmột cách phân tích nguồn gốc nếu triển khai có dữ liệu. Nó không phải chi phí thêm ngoài allocation total.

### 5.4. Revaluation và reposting

Phân biệt:

 | Hành động | Ý nghĩa |
 | --- | --- |
 | Sửa activity quantity qua quy trình confirmation | Thay lượng hoạt động đã xác nhận, có chứng từ liên quan |
 | Reposting/correction sender/receiver | Sửa account assignment hoặc phân bổ theo quy trình |
 | Revaluation at actual price | Điều chỉnh amount do rate khác, quantity có thể giữ nguyên |
 | Manual journal được phép | Giao dịch khác cần reason/account assignment, không thay mọi nghiệp vụ Logistics |

Khi rate thay 100.000 lên 110.000 cho 34 H, delta là 340.000 nếu toàn bộ quantity đủ điều kiện và chưa có delta đó trước. Không cộng lại toàn bộ 3.740.000 vào cost đã có 3.400.000.

Một run lặp có thể tạo không delta hoặc xử lý theo cơ chế của sản phẩm. Cần kiểm không làm actual tăng hai lần ngoài chủ đích; không khẳng định mọi công cụ tự idempotent khi người dùng tạo một posting mới.

## 6. Overhead thực tế và trình tự xử lý

### 6.1. Đọc actual base thay vì chỉ tỷ lệ

Actual overhead có thể dựa trên actual cost hoặc quantity eligible. Cần xác định:

- Sheet/key/group được dùng trên cost object.
- Kỳ và posting date.
- Base gồm cost elements/origin/transaction nào.
- Rate và điều kiện có hiệu lực.
- Fixed/variable hoặc ledger context nếu có.
- Chi phí revaluation/additive/external có được vào base không.
- Dòng đã tính trước đó và delta/reversal khi chạy lại.

SAP mô tả các điều kiện và công cụ period-end truyền thống tại [Actual Overhead in Cost Object Controlling](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/04c51453ef02e40be10000000a441470-667.html).

Không suy sheet trong variant hiện tại chắc là sheet lệnh đã nhận khi tạo. Đọc object master và effective parameters thật.

### 6.2. Revaluation có thể thay base overhead

Nếu overhead 20% trên internal activity và rate revaluation làm activity tăng 340.000, overhead có thể cần thêm 68.000 theo policy và phương pháp xử lý. Nếu run overhead đã trước revaluation, cutoff trước/sau khác nhau.

Không làm phép tính “delta activity 340.000” rồi quên base overhead liên quan. Cũng không tự cộng 68.000 nếu sheet thật không đưa revaluation vào base. Case ACT-07 quy định rõ có đưa vào.

Trong event-based, một số điều chỉnh có thể tự gây postings liên quan hoặc cần postprocess/job theo scope. Trong period-end, dùng trình tự closing được thiết kế. Không chạy cả hai quy trình cho cùng đối tượng như hai lần cộng chi phí.

### 6.3. Test run không phải posting thành công

Nếu công cụ có simulation/test run, lưu kết quả đó như đề xuất. Chỉ actual posting/run có trạng thái phù hợp cùng readback chứng minh cost object đã nhận amount.

Một log “completed” có thể chứa đối tượng lỗi hoặc bỏ qua; kiểm object-level messages. Một report chậm cập nhật có thể cần kiểm nguồn line items và processing state, không lập tức chạy lại posting.

## 7. Nhập kho, số dư và các chỉ tiêu kế hoạch/target

### 7.1. Credit nhập kho phải đi cùng quantity và valuation

Khi thành phẩm nhập kho, theo dõi:

- Material/order/item đúng.
- Số lượng GR ròng sau reversal và UoM.
- Giá trị ghi Có cost object, ledger/currency.
- Price/valuation basis tại thời điểm post.
- Partial/final delivery indicator và status thực tế.
- Material/accounting/cost document liên quan.
- Posting period và reference gốc–đảo.

Không dùng số lượng confirmed yield thay cho GR quantity nếu hai đại lượng chưa bằng nhau. Một lệnh có thể xác nhận sản xuất nhưng chưa nhập kho; cũng có thể có automatic GR được tạo cùng confirmation nhưng cần đọc chứng từ để xác nhận.

Không tính credit GR bằng actual input cost chia output rồi tự gán vào report. Credit thực tế phải từ posted valuation; nó có thể khác plan hoặc actual cost.

### 7.2. Planned costs không phải target costs mặc định

 | Chỉ tiêu | Cơ sở cần biết |
 | --- | --- |
 | Order plan | Lượng và dữ liệu kế hoạch của lệnh tại phiên bản/thời điểm xác định |
 | Standard estimate | Cost estimate giải thích giá chuẩn theo scope |
 | Target costs | Nguồn kế hoạch được chọn, actual output/yield, fixed/lot-dependent logic và target version |
 | Actual input | Resource consumption và allocations đã post |
 | GR valuation | Giá trị output credit theo valuation |
 | Order balance | Kết quả debit–credit trong scope |

Target có thể được điều chỉnh theo actual output từ một nguồn planned cost phù hợp. Không lấy full-order plan trừ actual khi mới hoàn thành 60% rồi gọi toàn bộ chênh là variance hiệu suất.

Một số mô hình phân biệt lot-size-dependent và lot-size-independent costs. Không scale setup cố định theo cùng tỷ lệ với raw material nếu phương pháp target giữ setup theo lot.

### 7.3. Target version và nguồn estimate cần có bằng chứng

Ghi:

~~~text
Target cost version/method:
Nguồn standard/order estimate:
Ngày/phiên bản nguồn:
Actual output/yield dùng làm cơ sở:
Lot-size-dependent amounts:
Lot-size-independent amounts:
Scrap/rework treatment:
Ledger/view/currency:
Kết quả target của report:
~~~

Trong các giải pháp hỗ trợ on-the-fly target calculation, nguồn plan và cách xử lý fixed/setup có quy tắc cụ thể; không coi target làmột trường nhập tay chung. SAP mô tả một phạm vi UPA tại [On-the-Fly Target Cost Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/cd100ef6721d4f9f96df2960a0601f64/2cd28fce07474837823d81192571e1ac.html?locale=en-US&q=KKSS&state=PRODUCTION&version=2022.3_UPA).

Phần target tính tay của ACT-07 là analytical benchmark với giả định rõ, không bảo đảm trùng mọi target version delivered. Muốn nghiệm thu target SAP, phải xác nhận cấu hình/source thực tế.

## 8. WIP, variance và settlement trong theo dõi actual

### 8.1. Phương pháp period-end truyền thống

Trong mô hình Product Cost by Order truyền thống phù hợp, lệnh đang sản xuất có thể xác định WIP theo actual costs; khi trạng thái và điều kiện hoàn tất như DLV/TECO được đáp ứng, chênh được xử lý như variance theo phương pháp đó.

Với Product Cost by Period/PCC, WIP theo target và variance theo kỳ có thể đồng thời tồn tại trên một collector. Không dùng quy tắc một lệnh lot-based để kết luận tất cả PCC không được có cả hai.

Các khái niệm và điều kiện tổng quát được trình bày trong [Product Cost by Order versus Product Cost by Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/e9e314532403e50be10000000a441470.html?ai=true&locale=en-US). Trong thực hành phải đọc results analysis/variance/settlement settings và status thực tế.

Số dư debit–credit là điểm bắt đầu để điều tra, không tự là giá trị WIP được phép ghi nhận trong mọi case. Capitalization/relevance, phương pháp, kỳ và các bước trước đó có thể làm WIP khác.

### 8.2. Event-based production cost posting

Event-based có thể tính/settle WIP, overhead vàorder balance theo business events, hoặc theo manual settlement approach được hỗ trợ trong scope cụ thể. Không mặc định mọi goods movement đều dẫn tới cùng loại journal trong mọi cấu hình.

SAP mô tả hai cách kích hoạt và tác động khi phát sinh sau DLV/TECO trong [3F0: Event-Based Production Cost Posting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/1171ebffae444d9fa9072364aae1b070.html?locale=en-US&state=PRODUCTION&version=2602.500).

Khi đọc event-based line items, tách:

1. Origin consumption/allocation.
2. Output credit.
3. WIP/variance/settlement entries được sinh.
4. Reversal hoặc post processing entries.
5. Ledger/currency và receiver.

Nếu cộng tất cả dòng event-based vào actual input, có thể đếm lặp hoặc làm net về 0 rồi hiểu sai là không có cost. Dùng đúng business transaction/line-item classification của app.

### 8.3. Settlement không xóa chi phí đã phát sinh

Settlement chuyển phần chênh hoặc kết quả theo rule đến receiver. Nó có thể làm số dư lệnh về 0 nhưng lịch sử input vẫn còn.

~~~text
Input cost 19.692.000.
Credit GR 18.000.000.
Chênh trước settlement 1.692.000.
Settlement credit trên lệnh 1.692.000 theo scenario.
Balance sau settlement 0.
Input consumption vẫn 19.692.000.
~~~

Rule/receiver, period và allocation/account determination quyết định nơi đến. Không tự nói mọi settlement đều đi thẳng vào COGS hoặc inventory cùng một cách. Kịch bản có material receiver, sales order/project hoặc non-material object cần đọc đúng rule.

SAP mô tả mục đích debit/credit difference và receiver trong [Settlement in Product Cost by Order or Period](https://help.sap.com/docs/SAP_ERP/6fe2dad9dab7486fb4469d13552824f2/5c35d85275c8d142e10000000a4450e5.html).

### 8.4. Reopen/late posting cần được theo dõi như thay đổi có phiên bản

Sau settlement hoặc DLV/TECO, một chứng từ tiêu hao đến muộn có thể làm phát sinh delta, reprocessing hoặc các entry bổ sung theo phương pháp. Revoke TECO/reverse delivery có thể ảnh hưởng WIP/variance entries.

Không tự mở lại lệnh hoặc xóa settlement để làm report “đẹp”. Xác nhận lý do, quyền, kỳ đang mở, tác động ledger và cách xử lý được hỗ trợ. Bài chỉ thiết kế cách theo dõi, không yêu cầu thực hiện các thay đổi đó trên dữ liệu thật.

Một báo cáo chốt tại ngày 30 khác báo cáo sau late posting ngày 2 tháng sau, dù cùng xem kỳ cũ nếu posting date được phép vào kỳ đó. Ghi extraction time và phiên bản cutoff.

## 9. Dữ liệu case giả lập ACT-07

### 9.1. Bối cảnh và giới hạn

ACT-07 là case tự chứa do bài thiết kế, không dùng dữ liệu thực tế. Công ty mô tả CA07, plant P700, VND, tháng 04/2027, fiscal period trùng tháng lịch trong giả định. Mã trong bài chưa phải company code/order đã có trong SAP.

 | Nội dung | Giả định |
 | --- | --- |
 | Cost object baseline | Production order O-ACT-07, actual costs thu trực tiếp trên lệnh |
 | Product | FG-ACT-07 |
 | Planned output | 100 EA |
 | Actual output hoàn tất | 100 EA, không scrap trong baseline |
 | Phương pháp số minh họa | Product Cost by Order theo lot; sổ theo dõi trước/ sau các bước closing |
 | View/ledger | Một context được map, không mô phỏng nhiều ledger |
 | Giá GR trong case | 180.000 VND/EA theo valuation được chấp nhận |
 | Opening actual input/credit/balance | 0 |
 | External service/direct FI | Không có trong baseline |
 | Transfer từ lệnh khác | Không có |
 | Actual rate revaluation | Có một delta rõ sau allocation ban đầu |
 | Overhead | 5% vật tư ròng, 20% activity ròng gồm rate delta |
 | Update standard price | Không thực hiện trong lab |

Baseline loại trừ co-product/by-product, WIP capitalizable exceptions, split stock/FX và khoản ngoài đề để tập trung reconciliation. Một tenant thật cần mapping/settings trước dùng số expected.

Không tự chạy cả period-end và event-based cho cùng lệnh. Nếu môi trường là event-based, giữ expected input/output bridge và kiểm entries WIP/settlement theo scope đó riêng.

### 9.2. Kế hoạch ban đầu của 100 EA

 | Nhóm | Quantity  × rate/price | VND |
 | --- | --- | ---: |
 | RM-A | 200 KG × 40.000 | 8.000.000 |
 | PART-B | 100 EA × 20.000 | 2.000.000 |
 | MACHINE | 30 H × 100.000 | 3.000.000 |
 | SETUP | 2 H × 100.000 | 200.000 |
 | LABOR | 40 H × 80.000 | 3.200.000 |
 | Material OH | 5% × 10.000.000 | 500.000 |
 | Production OH | 20% × 6.400.000 | 1.280.000 |
 | **Plan input total** | | **18.180.000** |

Plan estimate 181.800/EA khác giá GR 180.000/EA có chủ đích trong case. Không sửa một trong hai để ép bằng. Chênh plan cho 100 EA với credit standard là 180.000.

SETUP 2 H là phần không scale theo output trong analytical target của case; các dòng còn lại vàoverhead liên quan scale theo base. Đây là giả định phân tích, cần map target method nếu so với SAP.

### 9.3. Các sự kiện thực tế giả định

 | Ngày | Nhãn nghiệp vụ | Nội dung | Giá trị trên cost object |
 | --- | --- | --- | ---: |
 | 02/04 | GI-A1 | Xuất 220 KG RM-A, 40.000/KG | Debit 8.800.000 |
 | 03/04 | REV-A1 | Đảo/trả 10 KG của lượng RM-A đã xuất, 40.000/KG | Giảm debit 400.000 |
 | 03/04 | GI-B1 | Xuất 100 EA PART-B, 20.000/EA | Debit 2.000.000 |
 | 05/04 | CONF-M1 | MACHINE 32 H, 100.000/H | Debit 3.200.000 |
 | 05/04 | CONF-S1 | SETUP 2 H, 100.000/H | Debit 200.000 |
 | 05/04 | CONF-L1 | LABOR 42 H, 80.000/H | Debit 3.360.000 |
 | 06/04 | GR-1 | Nhập kho 60 EA FG, 180.000/EA | Credit 10.800.000 |
 | 07/04 | OH-1 | Overhead ban đầu theo policy | Debit 1.872.000 |
 | 10/04 | GR-2 | Nhập kho 40 EA FG, 180.000/EA | Credit 7.200.000 |
 | 28/04 | RV-M1 | Revalue 34 H MACHINE+SETUP lên 110.000/H | Debit delta 340.000 |
 | 28/04 | RV-L1 | Revalue 42 H LABOR lên 85.000/H | Debit delta 210.000 |
 | 29/04 | OH-2 | Bổ sung 20% activity delta 550.000 | Debit delta 110.000 |

Các nhãn GI/CONF/RV/OH là reference của bài, không phải document number hoặc movement type delivered. Người thực hành map chúng vào chứng từ thực tế và từng item/line.

REV-A1 là giảm quantity/value trong cùng scope giả định; cần loại giao dịch hỗ trợ và reference gốc ở tenant. Không tự áp giá 40.000 cho mọi reversal trong hệ thống khác.

### 9.4. Cách tổ chức các nhánh phụ

- Baseline hoàn tất 100 EA, không chứng từngoài bảng.
- Nhánh xác nhận nhầm: thêm rồi đảo một activity test để kiểm net, không cộng vào baseline.
- Nhánh đảo GR: thử trên bản sao để thấy credit/net delivered đổi.
- Nhánh late GI: chỉ dùng case mở rộng riêng sau khi đã chốt baseline.
- Nhánh PCC: đổi cách thu/phạm vi phân tích với fixture mapping được phê duyệt, không trộn costs với baseline order.

Không tổng hợp số các bản sao như actual cost của một lệnh. Mỗi run/phạm vi cần có ID.

## 10. Lập sổ actual theo từng bước

### 10.1. Vật tư ròng

~~~text
RM-A:
  gross 220 KG = 8.800.000.
  reversal/return 10 KG = -400.000.
  net 210 KG = 8.400.000.

PART-B:
  net 100 EA = 2.000.000.

Material input net = 10.400.000.
~~~

Gross issue của RM-A là 220 KG; net consumption là 210 KG. Hai chỉ tiêu không mâu thuẫn. Lưu reference REV-A1 tới phần gốc để kiểm audit.

Không bỏ dòng reversal khỏi export rồi vừa báo 220 KG vừa dùng 8.400.000 làm unit price không giải thích. Quantity và value phải cùng net scope.

### 10.2. Activity ban đầu

~~~text
MACHINE 32 H × 100.000 = 3.200.000.
SETUP 2 H × 100.000 = 200.000.
LABOR 42 H × 80.000 = 3.360.000.
Activity initial = 6.760.000.

Input trước overhead = 10.400.000 + 6.760.000 = 17.160.000.
~~~

MACHINE và SETUP dùng cùng rate nhưng giữ dòng riêng. Revaluation máy dùng 34 H tổng cộng vì 32 + 2, không phải 30 H kế hoạch hoặc 32 H bỏ quên setup.

### 10.3. Overhead ban đầu

~~~text
Material OH = 5% × 10.400.000 = 520.000.
Production OH initial = 20% × 6.760.000 = 1.352.000.
OH-1 = 1.872.000.

Input sau OH-1 = 17.160.000 + 1.872.000 = 19.032.000.
~~~

Base là vật tư ròng sauREV-A 1 và activity thực tế đã post. Không dùng plan material 10.000.000 để tính actual OH nếu policy case yêu cầu actual net.

Không cộng 5% và 20% thành 25% của 17.160.000. Hai rate có base khác nhau.

### 10.4. Revaluation vàoverhead bổ sung

~~~text
Máy+setup: 34 H × (110.000-100.000) = 340.000.
Labor: 42 H × (85.000-80.000) = 210.000.
Activity delta = 550.000.

Activity sau revaluation:
  34 H × 110.000 +42 H × 85.000
  = 3.740.000 + 3.570.000
  = 7.310.000.

Production OH cuối = 20% × 7.310.000 = 1.462.000.
Đã có 1.352.000 →OH delta 110.000.

Input cuối
  = material 10.400.000
   +activity 7.310.000
   +material OH 520.000
   +production OH 1.462.000
  = 19.692.000.
~~~

Nếu tool actual post tự tạo overhead liên quan cùng event revaluation, không post 110.000 thêm lần nữa. Kiểm actual entries hiện có; bảng mô tả delta kinh tế cần được phản ánh, không bắt buộc mọi hệ thống có một chứng từ OH-2 riêng.

### 10.5. Credit nhập kho và số dư

~~~text
GR-1: 60 EA × 180.000 = 10.800.000.
GR-2: 40 EA × 180.000 = 7.200.000.
GR net: 100 EA, 18.000.000.

Balance trước settlement
  = 19.692.000-18.000.000
  = 1.692.000.
~~~

1.692.000 không bằng actual-plan 1.512.000. Hai chênh khác nhau vì plan 18.180.000 và GR credit 18.000.000 khác nhau 180.000.

Nếu report gọi một chỉ tiêu là variance, đọc định nghĩa/version trước khi so với hai số trên. Không đổi label của order balance thành performance variance mặc định.

### 10.6. Bảng checkpoint

 | Cutoff | Net input debit | GR credit | Balance trước settlement |
 | --- | ---: | ---: | ---: |
 | Sau gi/material và confirmation 05/04 | 17.160.000 | 0 | 17.160.000 |
 | Sau GR-1 ngày 06/04 | 17.160.000 | 10.800.000 | 6.360.000 |
 | Sau OH-1 ngày 07/04 | 19.032.000 | 10.800.000 | 8.232.000 |
 | Sau GR-2 ngày 10/04 | 19.032.000 | 18.000.000 | 1.032.000 |
 | SauRV 28/04, chưa OH-2 | 19.582.000 | 18.000.000 | 1.582.000 |
 | Sau OH-2 ngày 29/04 | 19.692.000 | 18.000.000 | 1.692.000 |

Bảng dùng sổ origin input/output và chưa cộng settlement/WIP entries. Nếu event-based app đã settle mỗi bước, balance trên report tổng có thể khác; tách các nhóm giao dịch để tái lập bridge, không chạy thêm settlement chỉ để khớp bảng.

## 11. Đối chiếu actual, plan, target và balance của ACT-07

### 11.1. Cùng 100 EA hoàn tất

Giả định analytical target cho 100 EA dùng cùng plan source ban đầu và không scrap:

 | Nhóm | Plan/benchmark target | Actual cuối | Chênh |
 | --- | ---: | ---: | ---: |
 | Vật tư | 10.000.000 | 10.400.000 | 400.000 |
 | Activity | 6.400.000 | 7.310.000 | 910.000 |
 | Material OH | 500.000 | 520.000 | 20.000 |
 | Production OH | 1.280.000 | 1.462.000 | 182.000 |
 | **Total** | **18.180.000** | **19.692.000** | **1.512.000** |

Actual unit input là 196.920/EA. Giá GR 180.000/EA không phải actual unit input. Plan unit 181.800/EA cũng không được thay vào GR credit.

Phép cân đối:

~~~text
Actual-input -plan = 1.512.000.
Plan -GR valuation = 180.000.
Tổng = actual-input -GR credit = 1.692.000.
~~~

Đây là analytical bridge, không tự là variance category split của SAP. Cần đúng target version và control costs trước khi nêu các nhãn variance kỹ thuật.

### 11.2. Phân tích quantity và rate activity

MACHINE+SETUP plan 32 H × 100.000 = 3.200.000; actual 34 H × 110.000 = 3.740.000:

~~~text
Quantity effect = (34-32) × 100.000 = 200.000.
Rate effect = 34 × (110.000-100.000) = 340.000.
Chênh 540.000.
~~~

LABOR plan 40 H × 80.000 = 3.200.000; actual 42 H × 85.000 = 3.570.000:

~~~text
Quantity effect = (42-40) × 80.000 = 160.000.
Rate effect = 42 × (85.000-80.000) = 210.000.
Chênh 370.000.
~~~

Activity chênh 540.000 + 370.000 = 910.000, phù hợp bảng. Production OH chênh 20% × 910.000 = 182.000.

Không gộp tất cả machine/labor hours rồi dùng một rate trung bình tùy ý. Giữ driver riêng để biết chênh do tiêu hao hay rate.

### 11.3. Khi chỉ 60 EA đã nhập kho

Để minh họa target với phần lot-independent, case chọn benchmark:

~~~text
Material target 60 EA = 6.000.000.
Machine target 18 H × 100.000 = 1.800.000.
Labor target 24 H × 80.000 = 1.920.000.
Setup giữ 2 H × 100.000 = 200.000.
Activity target = 3.920.000.
Material OH 300.000.
Production OH 784.000.
Target benchmark = 11.004.000.
~~~

Lấy 60% toàn plan 18.180.000 chỉ ra 10.908.000, thấp 96.000 so benchmark vì đã scale cả setup và OH setup.

Tại cutoff sau OH-1, input 19.032.000 bao gồm chi phí đang gắn với cả quá trình, GR mới 60 EA. Không gọi 19.032.000-11.004.000 = 8.028.000 là final performance variance mà không xét WIP/progress/source.

Balance 8.232.000 lại khác 8.028.000 vì GR credit 10.800.000 khác target benchmark 11.004.000. Số dư, target gap và WIP không phải ba tên của cùng một số.

### 11.4. Minh họa WIP và hoàn tất theo phương pháp đã chốt

Nếu một nhánh period-end được cấu hình hợp lệ để toàn balance 8.232.000 ở cutoff này là WIP actual capitalizable, không có ngoại lệ khác, thì 8.232.000 là expected minh họa của nhánh đó. Phải có run/method/config và chứng từ xác nhận; không suy chỉ từ phép trừ.

Sau hoàn tất 100 EA và các adjustments, nhánh Product Cost by Order giả định không còn WIP; balance 1.692.000 được xử lý theo variance/settlement rules. Nếu trước đó đã post WIP, cần kiểm việc giảm/đảo WIP liên quan khi hoàn tất.

Trong event-based hoặc PCC, expected WIP/variance có thể khác về thời điểm/cách xác định. Không áp số 8.232.000 như một quy tắc chung.

### 11.5. Settlement cuối và giữ lịch sử

Nhánh minh họa chọn settlement receiver hợp lệ theo thiết kế, amount 1.692.000:

~~~text
Input debit 19.692.000.
GR credit 18.000.000.
Settlement credit 1.692.000.
Order balance 0.
~~~

Cost history vẫn thể hiện input 19.692.000 và các driver. Nếu một report chỉ hiện net 0, drill tới nhóm actual input để phân tích, không báo “lệnh sản xuất miễn phí”.

Không bịa tài khoản đích hoặc journal number. Đọc receiver, ledger/period, rule và document thực tế. Settlement test/simulation chỉ là đề xuất, chưa phải số đã post.

## 12. Các nhánh sửa sai và phát sinh muộn

### 12.1. Xác nhận nhầm rồi hủy đúng tham chiếu

Trên bản sao trước revaluation, giả định nhập thừa một confirmation LABOR 3 H với rate 80.000/H, tạo debit 240.000. Sau đó hủy đúng confirmation đó bằng chức năng hỗ trợ.

Expected của nhánh kiểm:

~~~text
LABOR hợp lệ: 42 H, 3.360.000.
Confirmation nhầm:+3 H, +240.000.
Hủy confirmation nhầm:-3 H, -240.000.
Net LABOR: 42 H, 3.360.000.
~~~

Gross history phải còn cả gốc và hủy. Không bỏ cả hai dòng mà mất audit trail; có thể trình bày thêm net view để so.

Khi confirmation có backflush/auto GR hoặc nhiều activity lines, kiểm các giao dịch liên quan, không chỉ phần hours. Hủy một confirmation không có nghĩa mọi goods movement độc lập của lệnh đều bị hủy. Cần xác định đúng number/counter hoặc reference của confirmation.

SAP mô tả cách chọn confirmation khi có nhiều lần xác nhận tại [Canceling Confirmations](https://help.sap.com/docs/PRODUCT_ID/bfece09273bd474d82fdd97bae070c25/4004b753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.28). Thực hiện theo công cụ/release của môi trường; không dùng một negative quantity tự nhập như phép thay thế chắc chắn cho cancellation gốc trong mọi sản phẩm.

Nếu overhead đã tính trên 3 H thừa, cần kiểm correction/delta overhead. Nếu revaluation đã xử lý quantity đó, cần trace phần rate delta liên quan. Không chỉ net hours 42 rồi bỏ qua amount còn sót.

### 12.2. Đảo 10 EA từ GR-1

Nhánh này lấy checkpoint sau OH-1, trước GR-2 và trước revaluation:

~~~text
Input debit: 19.032.000.
GR-1 gốc: 60 EA, credit 10.800.000.
Đảo 10 EA, credit giảm 1.800.000.
Net GR: 50 EA, credit 9.000.000.
Balance: 19.032.000-9.000.000 = 10.032.000.
~~~

Expected không phải baseline đã hoàn tất 100 EA. Không cộng kết quả này với GR-2 của nhánh khác.

Kiểm quantity tồn kho, reference gốc–đảo, cost object credit và status. Status cuối không được suy chỉ từ net quantity; đọc indicator/config và trạng thái thực tế. Event-based entries WIP/variance có thể được điều chỉnh theo event/method, cần theo dõi riêng.

### 12.3. Reprocessing một giao dịch pending

Một backflush lỗi có thể được xử lý lại sau khi sửa tiền điều kiện. Trước thao tác, đối chiếu những phần đã post và chưa post để tránh bù toàn bộ lần nữa.

Bộ bằng chứng tối thiểu:

1. Confirmation/event gốc.
2. Proposed quantity và quantity thực tế đã post.
3. Error/pending record và cause đã xác minh.
4. Hành động sửa/reprocess có quyền.
5. Material/accounting/cost lines sau xử lý.
6. Tổng net cho event/order, không chỉ status “success”.
7. Không có manual posting trùng với retry.

SAP mô tả backflush, auto GR và reprocessing khi goods movement lỗi tại [Goods Movements for Confirmation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/34de0103497c4b80a7c7fbf6952ff971/1604b753128eb44ce10000000a174cb4.html).

Nếu actual determination hoặc goods movements được decouple/background, cần biết bước nào đã hoàn tất; không dùng UI confirmation thành công làm bằng chứng mọi cost đã cập nhật. Xem [Decoupling Processes Carried out During Confirmation](https://help.sap.com/docs/SAP_ERP/bfece09273bd474d82fdd97bae070c25/2504b753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

### 12.4. Late goods issue sau baseline đã settle

Nhánh riêng thêm 2 KG RM-A, 40.000/KG, có phê duyệt và điều kiện lệnh/kỳ phù hợp:

~~~text
Material debit thêm 80.000.
Material OH 5% thêm 4.000 theo policy.
Net input tăng 84.000.

Input mới = 19.776.000.
GR credit vẫn 18.000.000.
Cumulative difference trước xét settlement = 1.776.000.
~~~

Nếu đã settle 1.692.000 trước đó, số còn phải xử lý là 84.000 theo giả định không entry khác. Không settle thêm toàn 1.776.000 như một khoản độc lập mà bỏ qua lần settlement trước.

Posting có thể bị chặn bởi status/period/authorization. Không tự mở kỳ hoặc revoke TECO để tạo nhánh. Chỉ thực hiện trên fixture được phép và đọc cách delta được xử lý theo phương pháp. Event-based có thể sinh thêm settlement, hoặc quy trình cần job/postprocess; xác minh thực tế.

### 12.5. Late entry và posting date không trùng nhau

Giả sử một chứng từ được nhập ngày 02/05 nhưng posting date là 30/04 theo quy trình được phép. Khi đó bản trích kỳ 04 trước và sau entry time có thể khác. Nếu posting date 02/05, amount thuộc kỳ 05 trong case calendar period; lifetime lệnh vẫn đổi.

Không đổi document date để che việc nhập muộn. Ghi đủ posting date, document date, entry timestamp và cutoff.

Bản báo cáo đã chốt cần phiên bản/reconciliation update để người nhận biết vì sao số đổi. Không âm thầm ghiđè file old rồi báo “vẫn khớp”.

## 13. Nhánh đối tượng PCC và phạm vi theo kỳ

### 13.1. Kiểm actual receiver qua mapping

Trong một môi trường Product Cost by Period, manufacturing order có thể là đối tượng thực hiện còn PCC nhận costs. Khi không thấy actual ở order, kiểm:

- Order có PCC hoặc production process liên quan nào?
- GI/confirmation đã account assign tới đâu?
- Cost collector đúng material/plant/production version và validity không?
- Report đang lọc category order hay PCC?
- Có cost object hierarchy/phân phối nào?
- Kỳ/lifetime, ledger/currency có cùng scope không?

Không khẳng định chi phí mất chỉ từ một order list trống. Không cộng lại costs ở order vào PCC nếu chúng là drilldown của cùng nguồn.

### 13.2. Ví dụ cộng tập ở cùng PCC

Nhánh PCC giả định hai tập sự kiện trong tháng 04 đều thu đúng trên một collector:

 | Tập nghiệp vụ | Net input debit | GR credit | Balance trước settlement |
 | --- | ---: | ---: | ---: |
 | Tập tương ứng ACT-07 | 19.692.000 | 18.000.000 | 1.692.000 |
 | Tập sản xuất thứ hai được cho riêng | 3.000.000 | 2.800.000 | 200.000 |
 | **Tổng PCC kỳ 04** | **22.692.000** | **20.800.000** | **1.892.000** |

Tập thứ hai chỉ là dữ liệu aggregate của nhánh PCC, không thuộc baseline O-ACT-07 và không có định mức/quantity để suy thêm unit cost. Không tạo một đơn vị thành phẩm giả đểlấp chỗtrống.

Nếu report PCC có 22.692.000 và drilldown về hai tập bằng tổng đó, không cộng thêm 22.692.000 lên tổng order lần nữa. Phân biệt measure tổng và chi tiết.

### 13.3. PCC theo kỳ không bằng cả đời collector

Collector có thể tồn tại qua nhiều kỳ. Kỳ 04 chỉ lấy dòng đủ điều kiện của 04, không trộn opening balance/previous period như chi phí phát sinh mới.

Nếu cần lifetime:

~~~text
Closing cumulative
  = opening cumulative
   +net changes trong kỳ,
với cùng sign, ledger, currency và loại giao dịch.
~~~

WIP/variance PCC theo phương pháp có thể đồng thời tồn tại. Không lấy quy tắc WIP actual của một lot order để gán cho PCC. Cần target/source/progress data của PCC và processing method riêng.

## 14. Đọc báo cáo và truy chi tiết có kiểm soát

### 14.1. Đi từ tổng đến line items

Một quy trình đọc:

1. Chọn đúng object và phương pháp.
2. Xác nhận filter year/period/date, ledger, currency.
3. Tách input debit, GR credit, settlement và WIP/variance.
4. Phân nhóm input theo account/cost element/material/activity.
5. Drill từ amount lệ tới line item.
6. Nối source document/item/confirmation.
7. Kiểm quantity, value, posting date, reversal.
8. Ghi nguyên nhân/ngoại lệ và run readback sau sửa.

Trong mô hình event-based được hỗ trợ, [Order Cost Details - Event-Based](https://help.sap.com/docs/SAP_S4HANA_CLOUD/4032610758dc437089f0c28320eec93f/6062cb12a4144e309bbe1b2571122cc8.html?version=2608.500) cung cấp breakdown postings. Dùng app phù hợp release/scope, không coi nó thay cho mọi classic report.

[Display Line Items - Production Accounting](https://help.sap.com/docs/s4hana-cloud-best-practices/event-based-production-cost-posting-3f0-ru/display-line-items-production-accounting?locale=en-US&state=PRODUCTION&version=2608) minh họa khả năng filter/group/drill. Các organizational values trong tài liệu là ví dụ localization, không dùng làm dữ liệu ACT-07.

### 14.2. Không cộng nhiều ledger/currency thành một amount

Một dòng kinh tế có thể có nhiều biểu diễn currency hoặc ledger. Khi xuất dữ liệu, chọn basis hoặc giữ dimensions:

~~~text
Cost object
Posting period
Ledger
Currency type/Currency
Business transaction/line item type
Account/cost element
Document key+line
Signed amount
Quantity+unit khi có
~~~

Không sum VND với USD hoặc legal với group rồi gọi đó là total production cost. Report đặt unit “nghìn VND” cần quy đổi trước so.

Nếu người phân tích không được quyền đọc ledger/plant cần thiết, ghi thiếu quyền/phạm vi; không diễn giải trống thành 0 cost. Account đối chiếu phải được cấp đúng scope, không mượn credential người khác.

### 14.3. Grain dữ liệu và join một–nhiều

Một accounting line có thể nối nhiều references; một operation có thể nhiều confirmations. Nếu join costs theo order–operation rồi cộng một cost line cho từng confirmation, amount bị nhân.

Trước aggregation:

- Chọn grain chính: một posted cost line trong một ledger/currency context.
- Xác định khóa đầy đủ theo sản phẩm, không chỉ document number.
- Kiểm duplicate do join.
- Aggregate confirmation quantity ở grain cần thiết trước khi nối.
- Không DISTINCT amount để xóa trùng: hai chứng từ hợp lệ có thể cùng amount.
- Tách quantity measure và value measure, không cộng lot/yield lặp trên mỗi account row.

Không áp một danh sách table/field cũ cho mọi S/4HANA/PCC/event-based model. Dùng app/API/CDS view được hỗ trợ và metadata của release.

### 14.4. Commitments, plan và actual phải tách

Purchase order hoặc reservation chưa được post actual consumption có thể xuất hiện như commitment/proposal trong report khác. Không cộng nó thêm vào actual input đã có GR/IR/issue tương ứng.

Một cost line primary từ external service cần account assignment/receipt/invoice phù hợp; không tự nói toàn PO value đã là actual. Kiểm valuated receipt và invoice difference theo quy trình cụ thể.

Report planned cost và standard price có thể để tham chiếu, nhưng không là line actual gốc. Khi xuất bảng, thêm value type/measure type để tránh trộn.

### 14.5. Timing của report và nguồn

Nếu summary chưa cập nhật nhưng source cost lines đã có, tìm hiểu datasource/refresh/summarization/cutoff. Không post lặp vì summary chậm.

Ngược lại, chỉ thấy confirmation không chứng minh actual determination đã xong. Chụp cả process status và line items. Ghi thời điểm trích đủ để giải thích chênh tạm thời.

Không mặc định app nào cũng realtime tuyệt đối hoặc mọi external extract lấy cùng snapshot. Thiếu bằng chứng thì để trạng thái đang chờ, không chọn số trông hợp lý.

## 15. Bộ bằng chứng của một lần đối chiếu

### 15.1. Chỉ mục chứng cứ

 | Nhóm | Cần có |
 | --- | --- |
 | Object/master | Order/PCC, material, plant, method, rule, status và scope |
 | Plan/target source | Estimate/version/date/lot, actual output basis và target method |
 | Material | GI/return/reversal, quantity/value và account assignment |
 | Activity | Confirmation/operation, type, quantity/rate, allocation và delta |
 | Overhead | Sheet/base/rate, run/event, delta/reversal và readback |
 | Output | GR net quantity/value, price basis và references |
 | Closing | WIP/variance/settlement method, receiver, period và documents |
 | Report | Filter, ledger, currency, measure definition và extraction time |
 | Reconciliation | Các subtotal, formula, exception vàowner |

Không cần mọi người nhận đều có quyền đọc toàn bộ dữ liệu. Lưu ở kho phù hợp, chia sẻ theo vai trò. Không đưa credential/token hoặc dữ liệu nhạy cảm thật vào bài tập.

### 15.2. Mẫu nhật ký

~~~text
RECON_ID:
CASE_BRANCH:
PRODUCT_EDITION_RELEASE_ENVIRONMENT:
COST_OBJECT_AND_LOGISTICS_REFERENCE:
METHOD_PERIOD_END_OR_EVENT_BASED:
PERIOD_POSTING_RANGE_CUTOFF:
LEDGER_CURRENCY_TYPE_CURRENCY:
STATUS_AT_CUTOFF:
PLAN_TARGET_SOURCE_AND_VERSION:
NET_MATERIAL_QUANTITY_VALUE:
ACTIVITY_QUANTITY_INITIAL_VALUE:
RATE_REVALUATION_DELTA:
OVERHEAD_BASE_INITIAL_DELTA:
OUTPUT_QUANTITY_CREDIT:
NET_INPUT_DEBIT:
PRE_SETTLEMENT_BALANCE:
WIP_VARIANCE_SCOPE_AND_RESULT:
SETTLEMENT_RECEIVER_AMOUNT:
POST_SETTLEMENT_BALANCE:
REVERSAL_AND_LATE_POSTING_REFERENCES:
SOURCE_DOCUMENT_LINE_EVIDENCE:
REPORT_FILTER_AND_READBACK:
ACTUAL_RESULT: CHUA_THUC_HIEN
OPEN_ITEMS_OWNER:
REVIEW_SIGNOFF:
~~~

Không điền PASS chỉ vì có total. Kết quả cần đủ để người nhận tái lập net material, activity, OH, GR và closing.

### 15.3. Các phép cân đối độc lập

Với ACT-07 cuối kỳ:

~~~text
Material 10.400.000
 +activity 7.310.000
 +OH 1.982.000
 = input 19.692.000.

GR 60 EA+40 EA = 100 EA.
GR 10.800.000 + 7.200.000 = 18.000.000.

Input 19.692.000-GR 18.000.000 = 1.692.000.
Plan 18.180.000 + analytical gap 1.512.000 = 19.692.000.

Initial input 19.032.000
 +activity delta 550.000
 +OH delta 110.000
 = final input 19.692.000.
~~~

OH 1.982.000 gồm 520.000 material OH và 1.462.000 production OH. Không dùng OH-1 amount 1.872.000 như total cuối mà quên delta 110.000.

Các phép cân đối không phải nhiều amount để cộng cùng nhau; chúng là kiểm chéo của cùng sổ.

## 16. Chẩn đoán sai lệch và bàn giao

 | Quan sát | Kiểm trước | Không kết luận vội |
 | --- | --- | --- |
 | Order không có cost | PCC/account assignment, period, authorization, process status | Chi phí bị mất |
 | Material quantity đúng, value khác | Valuation basis, ledger, currency, price unit, posting date | Giá nhà cung cấp là giá issue |
 | GI gross 220 nhưng net 210 | REV-A1 và filter reversal | Report quantity sai |
 | Confirmation có nhưng cost chưa | Allocation/decoupled process/error pending | Phải post manual thêm ngay |
 | Activity value cao hơn quantity × rate ban đầu | Revaluation/reposting/manual delta | Người dùng xác nhận thừa giờ |
 | GR credit nhỏ hơn input | Partial delivery, valuation, progress/adjustments | Đã có final variance vượt định mức |
 | Balance 0 | Settlement/other credits | Không tốn chi phí |
 | Actual-plan khác balance | Plan source khác GR valuation | Một trong hai phép tính chắc chắn sai |
 | Overhead tăng sau revaluation | Base gồm activity delta hay không | Tool cộng trùng |
 | Input tăng hai lần sau retry | Original/pending/manual/reprocessed lines | Mọi retry đều idempotent |
 | Total cost tăng sau join confirmations | Grain, document keys, one-to-many join | SAP posted nhiều lần |
 | April report khác sau 02/05 | Posting date và entry cutoff | Dữ liệu không nhất quán |
 | PCC kỳ vàorder lifetime khác | Object/population/time grain | Báo cáo một bên sai |
 | WIP khác balance | Method, capitalizable base, status, target | Chỉ cần ép WIP bằng debit-credit |
 | Variance category sum khác raw balance | Version/control costs/settlement/valuation scope | Đổi category bằng tay |
 | Event-based summary net 0 | Origin/output/WIP/settlement line classification | Actual input 0 |

Một quan sát có thể nhiều nguyên nhân. Ghi cái đã xác minh và cái đang mở. Không sửa nhiều lớp cùng lúc rồi không biết nguyên nhân.

### 16.1. Mẫu defect

~~~text
DEFECT_ID:
RECON_CASE_BRANCH:
OBJECT_METHOD_PERIOD_LEDGER_CURRENCY:
BUSINESS_EVENT_DOCUMENT_LINE:
EXPECTED:
ACTUAL:
SOURCE_AND_REPORT_EVIDENCE:
QUANTITY_VALUE_SIGN_CLASSIFICATION:
ROOT_CAUSE_VERIFIED_OR_UNDETERMINED:
ACCOUNT_ASSIGNMENT_PROCESSING_STATE:
APPROVED_CORRECTION:
RETEST_ORIGIN_LINE:
RETEST_NET_GROUP:
RETEST_GR_BALANCE:
RETEST_WIP_VARIANCE_SETTLEMENT:
CROSS_PERIOD_OR_RECEIVER_IMPACT:
OWNER_OPEN_ACTION:
~~~

Không dùng direct FI journal để bù cho một backflush pending mà chưa kiểm retry. Không sửa posting date hoặc receiver chỉ để lệnh về 0. Cách sửa phải đúng nghiệp vụ gốc và quy trình được phê duyệt.

### 16.2. Hồi quy sau sửa

- Sửa GI/reversal: kiểm quantity net, material value, OH base và balance.
- Sửa confirmation: kiểm activity và goods movements liên quan, overhead/revaluation delta.
- Sửa rate: kiểm quantity giữ nguyên, initial+delta = final, OH theo policy.
- Sửa overhead base: kiểm đúng eligible lines và không làm ảnh hưởng rate/quantity.
- Sửa account assignment: kiểm receiver đúng và sender/đối tượng cũ không còn amount sai scope.
- Sửa report join: source lines giữ nguyên, total aggregation đúng, không xóa hai dòng hợp lệ cùng amount.
- Sửa closing: kiểm WIP/variance/settlement entries, receiver và cumulative balance qua các kỳ.

Không đóng ticket chỉ bằng ảnh balance 0. Cần cả amount gốc, phần điều chỉnh và kết quả net.

## 17. Ma trận kiểm thử ACT-07

 | Mã | Ca kiểm | Kỳ vọng |
 | --- | --- | --- |
 | AC-01 | Chọn object | Order/PCC/method/rule được map, không suy từ tên lệnh |
 | AC-02 | Scope report | Đúng kỳ, ledger, currency, cutoff và measure |
 | AC-03 | GI và reversal | RM-A gross 220/net 210 KG, 8.400.000 |
 | AC-04 | PART-B | 100 EA, 2.000.000 |
 | AC-05 | Material input | 10.400.000 net |
 | AC-06 | Confirmation | Machine 32 H, setup 2 H, labor 42 H |
 | AC-07 | Initial activity | 6.760.000, rate/source đúng |
 | AC-08 | OH-1 | 520.000 + 1.352.000 = 1.872.000 |
 | AC-09 | Partial GR | 60 EA, credit 10.800.000 |
 | AC-10 | Checkpoint sau OH-1 | Input 19.032.000, balance 8.232.000 |
 | AC-11 | Final GR | Thêm 40 EA, GR net 100 EA/18.000.000 |
 | AC-12 | Rate delta | 340.000 + 210.000 = 550.000, không cộng lại full value |
 | AC-13 | OH delta | 110.000 theo policy, không post hai lần nếu đã tự sinh |
 | AC-14 | Final input | 19.692.000 |
 | AC-15 | Balance | 1.692.000 trước settlement |
 | AC-16 | Actual-plan | 1.512.000; bridge với GR difference 180.000 |
 | AC-17 | Target 60 analytical | 11.004.000 theo setup fixed, không gọi final variance |
 | AC-18 | WIP/classification | Đúng method/status, không tự coi balance là WIP mọi case |
 | AC-19 | Settlement | Đúng receiver/rule; baseline credit 1.692.000, net scope 0 |
 | AC-20 | History sau settle | Input 19.692.000 vẫn truy được |
 | AC-21 | Confirmation nhầm/hủy | +3 H/-3 H, net labor 42 H, related entries đúng |
 | AC-22 | GR reversal branch | Net 50 EA, credit 9.000.000, balance 10.032.000 tại cutoff riêng |
 | AC-23 | Pending/reprocess | Đủ net quantity/value, không manual+retry trùng |
 | AC-24 | Late GI branch | Thêm 80.000 + OH 4.000, total input 19.776.000 |
 | AC-25 | Late settlement delta | Nếu đã settle baseline, chỉ delta 84.000 còn xử lý theo giả định |
 | AC-26 | PCC branch | 22.692.000 debit, 20.800.000 credit, balance 1.892.000 |
 | AC-27 | Report grain | Không nhân cost line do join confirmations hoặc ledger/currency |
 | AC-28 | Plan/commitment/actual | Tách value type, không cộng PO/reservation trùng actual |
 | AC-29 | Event-based | Origin/output/WIP/settlement được phân loại đúng scope |
 | AC-30 | Evidence | Chứng từ item/line, log, filter, readback và actual có căn cứ |

Các ca là thiết kế expected. WIP/variance/settlement cụ thể của tenant cần fixture/config và quyền thíchhợp; không đánh PASS bằng dữ liệu kỳ vọng. Case chưa chạy phải giữ CHƯA_THỰC_HIỆN.

## 18. Bài thực hành độc lập

### 18.1. Đề bài

Dùng ACT-07 tại các mục 9–11. Lập hồ sơ theo dõi cho 100 FG với:

- Material net: RM-A 220KG issue, 10 KG reversal ở 40.000/KG; PART-B 100EA ở 20.000.
- Activity initial: machine 32 H/setup 2 H ở 100.000; labor 42 H ở 80.000.
- Material OH 5% trên vật tư ròng; production OH 20% activity ròng, bao gồm rate delta.
- GR 60 EA rồi 40 EA ở 180.000/EA.
- Revaluation machine/setup 110.000/H, labor 85.000/H.
- Plan 100 EA là 18.180.000; giá GR 100 EA là 18.000.000.
- Chỉ các giao dịch đã cho; không external/FX/scrap/additional cost ngoài nhánh riêng.

Nhiệm vụ:

1. Chọn cost object và cách xác minh nếu production order thực sự thu trên PCC.
2. Lập gross/net material ledger, reference gốc–đảo và cost net.
3. Tính activity initial, rate delta và final activity, không cộng full value hai lần.
4. Tính OH initial/delta/final và giải thích trình tự.
5. Lập checkpoint input, GR credit, balance theo từng mốc.
6. So actual-plan với order balance; giải thích 180.000 chênh cơ sở.
7. Tính analytical target 60 EA giữ setup 2 H; vì sao không scale toàn plan 60%.
8. Phân biệt WIP candidate, variance và settlement theo method/status.
9. Thiết kế nhánh hủy confirmation nhầm 3 H, kiểm related goods movements và amount net.
10. Tính nhánh đảo 10 EA từ GR-1 ở cutoff đã cho.
11. Tính late GI 2 KG và delta sau khi đã settle baseline.
12. Lập mapping hai tập nghiệp vụ thu trên PCC, không cộng order+collector hai lần.
13. Đề xuất report grain/keys để không nhân amount bởi operation–confirmation join.
14. Viết một defect actual cost trống do error pending, một defect report double count; chỉ rõ bằng chứng khác nhau.
15. Nêu bộ chứng cứ tối thiểu để kết luận balance 0 sau settlement không phải cost 0.

Không thực hiện late posting/revoke TECO/mở kỳ thật trong bài lab. Nếu không có tenant, để actual chưa thực hiện và nộp expected/thiết kế.

### 18.2. Phần tự đối chiếu

**1. Object.** Xác định order/PCC/account assignment, method, rule, material/plant và period. Production order không có cost có thể vì PCC nhận, không chắc bị mất. Không cộng hai tầng của cùng amount.

**2. Material.** RM-A 8.800.000-400.000 = 8.400.000, net 210 KG; PART-B 2.000.000; material net 10.400.000. Giữ gross 220 và reference 10 reversal để audit. Số lượng planned/reserved không thay actual issued.

**3. Activity.** Initial 6.760.000. Machine+setup 34 H tăng 10.000 tạo 340.000; labor 42 H tăng 5.000 tạo 210.000. Total delta 550.000, final 7.310.000. Không cộng 7.310.000 thêm vào 6.760.000.

**4. OH.** Initial material 520.000, production 1.352.000. Activity delta 550.000 tạo production OH delta 110.000 theo policy. Final OH 1.982.000. Kiểm entries tự sinh và delta, không post OH đôi lần.

**5. Cuối.** Input 19.692.000, GR credit 18.000.000, balance 1.692.000. Checkpoint sau OH-1 trước GR-2 là input 19.032.000/credit 10.800.000/balance 8.232.000. Không trộn hai cutoff.

**6. Hai chênh.** Actual-plan 1.512.000. Plan-GR valuation 180.000. Tổng 1.692.000 là balance input-output. Đây là analytical bridge, chưa tự là SAP variance category split.

**7. Target 60.** Material 6.000.000, activity 3.920.000 có setup 200.000 giữ nguyên, OH 300.000 + 784.000, total 11.004.000. Scale 60% toàn plan ra 10.908.000 thấp 96.000 vì scale setup và OH setup. Target method thật cần xác nhận source/version.

**8. WIP/variance.** Lệnh đang sản xuất có balance chưa đủ kết luận WIP; cần method/capitalizable base/status/run. Nhánh classic full settlement và PCC periodic khác nhau. Khi hoàn tất baseline và xử lý phù hợp, balance 1.692.000 được settle theo rule; input cost vẫn còn trong history.

**9. Hủy.** Nhánh thừa 3 H/+240.000 rồi hủy đúng reference-3 H/-240.000, net labor 42 H/3.360.000 trước revaluation. Kiểm OH delta hoặc revaluation đã bị ảnh hưởng và goods movements liên quan. Không xóa dòng gốc khỏi bằng chứng.

**10. GR reversal.** Từ 60 xuống 50 EA, credit 10.800.000-1.800.000 = 9.000.000. Với input 19.032.000 tại nhánh cutoff riêng, balance 10.032.000. Không thêm GR-2 hoặc RV của baseline vào số này.

**11. Late GI.** 2 KG × 40.000 = 80.000, OH 5% = 4.000. Input mới 19.776.000, cumulative difference 1.776.000. Đã settle 1.692.000 thì delta 84.000 theo giả định. Không settle thêm toàn bộ 1.776.000 mà bỏ qua lần trước.

**12. PCC.** 22.692.000 debit và 20.800.000 credit cho hai tập, balance 1.892.000. Đây là nhánh period aggregate, không phải chi phí baseline order. Không cộng PCC total với order drilldown lặp lại.

**13. Grain.** Giữ một posted line theo ledger/currency context, khóa chứng từ đủ năm/company/item theo model. Join confirmations sau aggregate phù hợp, kiểm duplicate keys. Không DISTINCT amount vì hai dòng hợp lệ có thể cùng giá trị.

**14. Defect.** Pending cần log/event status, phần đã post và error cause; report double count cần source cost line keys, join cardinality và raw/aggregated totals. Sửa report không đụng source posting; reprocess pending không post manual toàn bộ khi một phần đã xong.

**15. Balance 0.** Có input 19.692.000, GR 18.000.000, settlement 1.692.000 và receiver/document line đúng. Drill được origin consumption. Net 0 chỉ chứng minh cân đối sau closing trong scope, không chứng minh không tốn chi phí.

## 19. Tiêu chí nghiệm thu và bàn giao

### 19.1. Điều kiện đạt

- Cost object và method đúng, order/PCC mapping có căn cứ.
- Report cùng period/ledger/currency/cutoff, không trộn plan/commitment/actual.
- Material quantity/value đúng net và giữ reference đảo.
- Activity quantity, initial rate, delta và final amount truy được.
- OH base/rate/processing đúng, không cộng hai lần.
- Output quantity/credit đúng posted valuation.
- Input, balance, plan/target gap và closing được phân biệt.
- WIP/variance/settlement có method/status/rule và documents, không suy từ net amount.
- Late posting/reversals và nhánh riêng không bị trộn.
- Join/report aggregation không nhân line amount hoặc quantity.
- Số dư 0 vẫn truy được chi phí gốc.
- Các ca chưa chạy/BLOCKED được nêu rõ.

Không dùng ảnh summary xanh thay line item evidence. Không kết luận hoàn tất nếu còn pending backflush, rate adjustment, OH hoặc settlement có tác động chưa được xác định.

### 19.2. Mẫu bàn giao

~~~text
COST_TRACKING_CASE: ACT-07
SYSTEM_EDITION_RELEASE_ENVIRONMENT:
LOGISTICS_ORDER_AND_ACTUAL_COST_OBJECT:
METHOD_AND_PROCESSING_APPROACH:
ORGANIZATION_PERIOD_CUTOFF:
LEDGER_CURRENCY_TYPE_CURRENCY:
ORDER_STATUS_AND_RECEIVER_RULE:
PLAN_TARGET_SOURCE:
ORIGIN_MATERIAL_ACTIVITY_EXTERNAL_POSTINGS:
REVERSAL_AND_CORRECTION_LINKS:
RATE_REVALUATION:
OVERHEAD_INITIAL_DELTA:
OUTPUT_QUANTITY_CREDIT:
INPUT_DEBIT_RECONCILIATION:
BALANCE_BEFORE_SETTLEMENT:
WIP_VARIANCE_SCOPE_RESULT:
SETTLEMENT_AND_BALANCE_AFTER:
CROSS_PERIOD_LATE_POSTINGS:
REPORT_GRAIN_FILTER_SOURCE:
EVIDENCE_INDEX:
ACTUAL_RESULT: CHUA_THUC_HIEN
OPEN_ITEMS_AND_OWNERS:
REVIEW_SIGNOFF:
~~~

Bộ bàn giao cần giúp người nhận truy từ một amount về nghiệp vụ gốc, đối tượng nhận, kỳ và bước xử lý. Theo dõi actual cost đạt khi các dòng tiêu hao, ghi có, điều chỉnh và settlement được giải thích cùng nhau trên một phạm vi nhất quán.
