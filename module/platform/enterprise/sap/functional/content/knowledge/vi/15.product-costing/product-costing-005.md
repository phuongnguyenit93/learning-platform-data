# Kiểm tra cost estimate, phân tích lỗi và kết quả theo thành phần chi phí

## 1. Kiểm tra một kết quả tính giá thành là kiểm tra điều gì?

Một material cost estimate có thể tính xong, lưu được và có tổng tiền hợp lý nhưng vẫn dùng sai routing, sai nguồn giá hoặc phân loại chi phí vào sai component. Người làm SAP Functional cần nối trạng thái xử lý với nội dung nghiệp vụ và bằng chứng của từng dòng chi phí.

Bài thuộc chương Giá thành sản phẩm, tập trung vào cách kiểm tra cost estimate và khoanh vùng lỗi giữa dữ liệu MM, PP và CO. Mục tiêu là xây dựng hồ sơ đủ rõ để người phụ trách sửa đúng nguồn sai lệch và kiểm chứng lại kết quả.

SAP phân biệt trạng thái tính thành công với trạng thái có lỗi. Ví dụ KA là costed without errors, KF là costed with errors; các lỗi loại E ảnh hưởng trạng thái xử lý. Trạng thái này không thay thế việc kiểm tra giá, lượng và cấu trúc. Nguồn: [SAP Help – Costing Status](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9195d7531a4d414de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

### 1.1. Ba lớp kết luận cần tách riêng

| Lớp kiểm tra | Câu hỏi | Bằng chứng |
|---|---|---|
| Xử lý kỹ thuật | Costing có thực hiện được, có thông báo E/W/I nào? | Status, log đúng lần xử lý, đối tượng và bước phát sinh |
| Nội dung nghiệp vụ | Cấu trúc, lượng, nguồn giá, overhead và component có đúng yêu cầu? | Header, itemization, cấu trúc nhiều cấp, dữ liệu nguồn và bảng expected |
| Tác động sau tính | Kết quả mới được lưu, đã marked hay released? | Lịch sử và trạng thái price update, giá vật tư tương ứng nếu có |

Ví dụ: “KA, tổng 150.000 VND/EA” chỉ trả lời một phần lớp đầu. Nó chưa chứng minh đúng phương án sản xuất và chưa chứng minh standard price đã được cập nhật.

SAP Learning cũng lưu ý hệ thống không tự phát hiện mọi sai nội dung, như giá hoặc quantity không đúng. Vì vậy cần kiểm tra cấu trúc và nội dung ngoài việc xem error status. Nguồn: [SAP Learning – Understanding Mark and Release](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/understanding-mark-and-release).

### 1.2. Phạm vi và cách dùng ví dụ

Bài tập trung vào material cost estimate, chủ yếu có quantity structure. Không đồng nhất nó với preliminary cost estimate của production order hoặc actual cost của lệnh. Một kết quả kế hoạch không phải bằng chứng đã xuất kho, xác nhận giờ máy hay phân bổ actual overhead.

Tất cả mã đối tượng, account/cost element, số lượng và số tiền trong các ca ở bài đều **giả định tự chứa**. Những bảng mang tên “snapshot mô phỏng” là dữ kiện đề bài, không phải dữ liệu đã lấy từ SAP. Chưa có thao tác hệ thống thực tế trong bài.

Các chức năng, mã trạng thái và ví dụ thông báo được giải thích theo phạm vi nguồn SAP dẫn kèm. Khi làm trên hệ thật, cần xác định edition/release, ứng dụng có sẵn, quyền và cấu hình đang áp dụng; không mặc định mọi màn hình SAP GUI, Fiori, ERP và S/4HANA đều giống nhau.

## 2. Mở đúng estimate và cố định cơ sở so sánh

Trước khi phân tích lỗi, cần chắc chắn hai người đang nhìn cùng một kết quả. “Cùng material” là điều kiện chưa đủ.

### 2.1. Phiếu nhận diện estimate

Ghi tối thiểu các thông tin sau. Nếu hệ thống cung cấp estimate number hoặc một định danh chi tiết, lưu cả định danh đó; không dùng một tên đặt tay thay cho khóa hệ thống.

| Nhóm | Cần ghi | Tại sao ảnh hưởng kết luận |
|---|---|---|
| Đối tượng | Material, plant, bối cảnh định giá | Cùng mã vật tư có thể khác dữ liệu ở plant khác |
| Mục đích | Costing variant, costing version và costing type liên quan | Có thể chọn quy tắc lượng/giá và mục đích cập nhật khác nhau |
| Lượng gốc | Costing lot size và UoM | Tổng cho 100 EA khác tổng cho 1 EA |
| Ngày | Costing from/to, quantity structure date, valuation date | Chọn cấu trúc và dữ liệu giá theo các mốc khác nhau |
| Cấu trúc | Production version nếu dùng, BOM, task list/routing đã chọn | Xác nhận phương án đã thực sự đi vào kết quả |
| Hiển thị | Cost base, currency/currency type, cost component view | Cùng estimate có thể hiển thị các tổng khác nhau |
| Phần chi phí | Full/fixed/variable; main hoặc auxiliary split nếu có | Tránh so hai cách phân rã khác nhau |
| Nguồn và lịch sử | Thời điểm tạo, trạng thái, nguồn dữ liệu chuyển/tham chiếu | Phân biệt kết quả lưu cũ với kỳ vọng dùng master data mới |

Quantity structure date làm mốc chọn BOM/routing hợp lệ; valuation date làm mốc tìm dữ liệu giá. Costing date from/to thể hiện thời hạn của estimate theo kiểm soát áp dụng. Nguồn: [SAP Help – Costing Dates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/0395d7531a4d414de10000000a174cb4.html).

Ví dụ: một báo cáo dùng quantity structure date tháng 2 và báo cáo kia dùng tháng 3. Nếu BOM đổi từ đầu tháng 3, việc chênh chi phí có thể hoàn toàn phù hợp với hai bộ đầu vào; chưa phải lỗi tính toán.

### 2.2. Phân biệt cost base hiển thị với costing lot đã tính

Cost base là cơ sở trình bày chi phí. Khi đổi cost base trên màn hình phân tích, các dòng có thể được quy đổi tỷ lệ, kể cả khoản có fixed cost như setup. Thao tác này không tương đương tính lại với một costing lot mới và công thức mới. Nguồn: [SAP Help – Analyzing the Results](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/7b85d7531a4d424de10000000a174cb4.html).

Ví dụ tự tạo:

~~~text
Estimate đã tính cho 100 EA:
Chi phí chạy = 10.000.000 VND
Setup = 400.000 VND
Tổng = 10.400.000 VND

Hiển thị quy về 200 EA theo tỷ lệ:
Tổng hiển thị = 20.800.000 VND

Tính lại thật cho 200 EA, nếu setup vẫn một lần:
20.000.000 + 400.000 = 20.400.000 VND
~~~

Hai giá trị khác nhau vì hai câu hỏi khác nhau. Khi người dùng nói “tôi đổi lot mà setup cũng tăng đôi”, cần xác minh họ đã đổi cơ sở hiển thị hay đã chạy một estimate với lot mới.

### 2.3. Cost view và currency là điều kiện so sánh

Cost component views có thể thể hiện chi phí sản xuất, giá vốn hoặc stock valuation theo tập component được cấu hình. View dành cho stock valuation có vai trò trong xác định phần chi phí đi vào giá chuẩn; không mặc định tổng của mọi view phải bằng nhau. Nguồn: [SAP Help – Cost Component Views in Material Costing](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/b4a2d553088f4308e10000000a174cb4-233.html?q=Translation+Ratios+Currency).

Để tránh kết luận sai, ghi rõ:

~~~text
Estimate nào
+ Chi phí cho bao nhiêu đơn vị
+ Currency/currency type nào
+ Cost view nào
+ Full hay fixed/variable
+ Cấp tổng hợp nào
~~~

Nếu một trường chưa xác nhận được, đánh dấu “chưa xác định” và giới hạn kết luận. Không bù chênh lệch bằng tỷ giá tự chọn hoặc bằng một dòng điều chỉnh thủ công.

## 3. Chọn báo cáo theo câu hỏi cần trả lời

### 3.1. Năm góc nhìn bổ sung cho nhau

| Góc nhìn | Dùng để trả lời | Điều không thể kết luận chỉ từ góc nhìn này |
|---|---|---|
| Header/overview | Đúng khóa, ngày, lot, view và trạng thái chưa? | Mọi dòng đã dùng đúng giá |
| Message log | Đối tượng nào có thông báo gì, ở lần xử lý nào? | Không có E nghĩa là nội dung đã đúng |
| Itemization | Dòng nào tạo nên chi phí, lượng và nguồn định giá ra sao? | Tổng nhiều cấp được cộng thẳng tất cả dòng |
| Costed multilevel BOM | Chi phí đi qua các cụm/cấp nào? | Dữ liệu lưu cũ đã tự đổi theo BOM vừa sửa |
| Cost component split | Chi phí tập hợp vào nhóm nào, full/fixed/variable ra sao? | Đã có bút toán actual theo các nhóm đó |

Trong màn hình phân tích material cost estimate được SAP mô tả, có thể xem log, itemization, cost component split và cấu trúc nhiều cấp; các tab còn cung cấp dữ liệu costing, dates, quantity structure, valuation và history. Nguồn: [SAP Help – Analyzing the Results](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/7b85d7531a4d424de10000000a174cb4.html).

Quy trình thực hành nên mở một góc nhìn để đặt giả thuyết rồi dùng góc nhìn khác kiểm tra. Ví dụ, component “Máy” tăng bất thường thì mở itemization để xem activity nào và rate nào tạo ra tăng; không sửa tên component trước khi hiểu dòng nguồn.

### 3.2. Itemization là bằng chứng chi tiết

Itemization liệt kê chi phí đã tính và nguồn hình thành; có thể bố trí theo costing item, cost element/component hoặc operation. Trong bố cục chuẩn được nguồn SAP mô tả, các nhóm thường gặp gồm material M, internal activity E và overhead G. Nguồn: [SAP Help – Itemization](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a7795653b54dcc5de10000000a4450e5-1380.html).

Khi điều tra một dòng, chọn layout đưa ra được thông tin cần thiết. Phiếu trích xuất đề xuất:

| Thông tin | Ví dụ dữ liệu cần ghi |
|---|---|
| Nhận diện dòng | Item number, item category, material hoặc activity |
| Vị trí cấu trúc | Parent assembly, BOM item, operation |
| Tổ chức | Plant, work center/cost center nếu liên quan |
| Lượng | Quantity, UoM, cơ sở quy đổi |
| Giá | Price, price unit, currency, strategy/source |
| Giá trị | Full amount, fixed amount và variable nếu có |
| Phân loại | Cost element, origin group, cost component |

Không yêu cầu mọi cột đều có giá trị cho mọi item category. Một overhead line cần cách giải thích base/rate; không nên ép nó thành “giá mua mỗi EA”.

### 3.3. Costed multilevel BOM giúp truy từ thành phẩm xuống cụm

Costed multilevel BOM là góc nhìn phân cấp của các costing items. Có thể xem thêm activity/overhead ngoài materials và hiển thị price strategy trong layout phù hợp. Giá trị phụ thuộc cost view và cost base; báo cáo này lấy từ itemization đã lưu, nên thay master data sau đó không tự đổi kết quả cũ. Nguồn: [SAP Help – Costed Multilevel BOM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a4fb56538043f663e10000000a4450e5-2554.html?version=2023.latest).

Khi một thành phẩm dùng chung cụm với nhiều thành phẩm khác, hãy kiểm tra chi phí tại cụm đó trước. Việc cùng một vật tư giá sai xuất hiện ở nhiều nhánh có thể tạo nhiều dòng thông báo nhưng chỉ cần một thay đổi dữ liệu nguồn đúng phạm vi.

### 3.4. Không có log hoặc itemization chưa chứng minh hệ thống không tính

Khả năng lưu kết quả, itemization và log phụ thuộc thiết lập costing variant. Khi cho phép lưu kết quả, cost component split được lưu; itemization và log có các lựa chọn lưu tương ứng. Nguồn: [SAP Help – Saving Material Cost Estimates](https://help.sap.com/docs/SAP_ERP/4808e98a72a54bb48612befba5ead85b/7885d7531a4d424de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Do đó, khi mở một estimate cũ mà không có log:

1. Xác nhận đúng estimate và đúng chức năng display.
2. Kiểm tra điều kiện log/itemization được lưu.
3. Phân biệt dữ liệu chưa từng lưu với dữ liệu đã lưu nhưng hiện không xem được.
4. Ghi rõ giới hạn bằng chứng.
5. Nếu cần tái hiện trong môi trường học tập, dùng lần tính mới có tham số và điều kiện lưu phù hợp; không ghi đè lịch sử chỉ để tạo một hồ sơ trông đầy đủ.

Không ghi “không có lỗi” chỉ từ một khung log trống khi chưa biết log có được thu và lưu hay không.

## 4. Đọc message log để tìm nguyên nhân

### 4.1. Đọc cả mã, đối tượng và long text

Message log có thể chứa reference object, plant, message type, application area/number, text và item number liên quan. Long text cung cấp thêm thông tin về nguyên nhân và hướng xử lý. Khi display estimate, việc xem lại log còn phụ thuộc log đã được lưu và costing variant cho phép lưu. Nguồn: [SAP Help – Message Log](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9495d7531a4d414de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Một hồ sơ lỗi tốt ghi:

~~~text
Bước xử lý:
Estimate/run và lần thực hiện:
Message class/number:
Loại thông báo thực tế:
Short text:
Đối tượng/plant/item:
Chi tiết long text liên quan:
Giả thuyết:
Bằng chứng xác nhận/bác bỏ:
Hướng xử lý và phạm vi ảnh hưởng:
~~~

Không chép một mã lỗi từ tài liệu khác rồi mặc định long text và severity trong hệ đang dùng sẽ giống hoàn toàn.

### 4.2. Severity cho biết cách xử lý, không đo đủ mức sai kinh tế

Thông báo I và W có thể đi cùng trạng thái không lỗi, còn thông báo E đưa kết quả về trạng thái có lỗi theo cơ chế costing được nguồn mô tả. Một số message types có thể được cấu hình. Nguồn: [SAP Help – User-Defined Message Types](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9d95d7531a4d414de10000000a174cb4-1616.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Vì thế, “chỉ có warning” không đồng nghĩa “có thể bỏ qua”. Một warning về dùng dữ liệu thay thế vẫn cần đánh giá liệu nguồn thay thế có đúng mục tiêu nghiệp vụ không.

Trong hồ sơ, tách hai cột:

| Severity hệ thống | Đánh giá nội dung của người kiểm tra |
|---|---|
| W | Nguồn giá fallback có hợp lệ về nghiệp vụ hay không? |
| I | Có thông tin về dữ liệu chuyển dùng làm thay đổi cách hiểu kết quả không? |
| E | Điều kiện nào không thỏa, đối tượng nào cần sửa, còn phụ thuộc cấp trên nào? |

Đổi một E thành W không tự tạo ra giá, lượng hay mapping còn thiếu. Khi phạm vi công việc là kiểm tra nội dung, không dùng thay severity để làm kết quả “xanh”.

### 4.3. Tách lỗi nguồn và thông báo đi theo

Một cụm SUB dùng RM-Z chưa định giá được. Thành phẩm FG dùng SUB. Log của FG có thể khiến người kiểm tra chú ý đến FG, nhưng dữ liệu cần giải quyết có thể ở RM-Z hoặc tại cách định giá SUB.

Cách điều tra đề xuất:

~~~mermaid
flowchart TD
    L["Đọc log của đối tượng cần kiểm tra"] --> O["Xác định material/item/activity cụ thể"]
    O --> P{"Vấn đề nằm ở cấp dưới?"}
    P -->|"Có"| D["Đi xuống cụm hoặc input có vấn đề"]
    P -->|"Không"| H["Kiểm tra đầu vào tại đối tượng hiện tại"]
    D --> R["Tìm bằng chứng về cấu trúc, lượng, giá hoặc mapping"]
    H --> R
    R --> C["Chọn thay đổi đúng nguồn và phạm vi"]
    C --> N["Tính lại đối tượng chịu tác động theo luồng áp dụng"]
    N --> V["Đối chiếu log mới và kết quả chi tiết"]
~~~

Đừng xử lý lặp lại cùng một thiếu sót ở từng thành phẩm nếu chúng cùng phụ thuộc một dữ liệu nguồn. Cũng không mặc định mọi thông báo của cấp trên đều là follow-up; phải chứng minh quan hệ phụ thuộc bằng cấu trúc và chi tiết log.

### 4.4. Một số nhóm thông báo có nguồn SAP xác nhận

| Ví dụ mã/nhóm | Ý nghĩa dùng để bắt đầu điều tra | Điều cần đọc thêm |
|---|---|---|
| CK465 | Không xác định được giá cho material/batch và plant liên quan | Strategy, giá khả dụng, ngày và phạm vi vật tư |
| CK466 | Không xác định được giá cho internal activity | Rate, currency/price unit và các điều kiện định giá hoạt động |
| KW407 | Không tìm được price cho đối tượng trong quy trình liên quan | Đúng object, strategy và validity/kỳ |
| CK239 | Cost element chưa được gán vào cost component | Cấu trúc component và mapping đang áp dụng |
| CK869 | Itemization và cost component split có tổng khác nhau | So sánh cùng cơ sở, cấu hình và vấn đề kỹ thuật có liên quan |

Các mô tả CK465/CK466/KW407 được SAP cung cấp trong FAQ Public Edition; cách phân tích phải theo đúng edition và long text thực tế. Nguồn: [SAP Help – Material Cost Estimates: FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/cc8739dc617e4a799437935883c1f838.html?q=manage+material+valuation).

CK239 và CK869 được nhắc trong nội dung hỗ trợ về cost component split; đây là điểm khởi đầu tra cứu, không phải chỉ dẫn tự áp một SAP Note vào mọi release. Nguồn: [SAP Help – Cost component split](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361879005.html).

## 5. Phân tích itemization và cost component split

### 5.1. Hai báo cáo có cùng tổng nhưng trả lời câu hỏi khác

Itemization là danh sách chi phí theo nguồn chi tiết. Cost component split là cách nhóm các cost element vào các “bucket” được cấu hình. Cùng một activity có thể xuất hiện ở itemization dưới cost element phân bổ, rồi được gom vào component sản xuất; cùng tổng nhưng khác mục tiêu sử dụng.

Cost component được định nghĩa bằng cách nhóm cost element, có thể bổ sung origin group. Cấu hình component còn quy định có đưa vào inventory valuation, COGM, fixed/variable và rollup lên cấp cao hơn hay không. Nguồn: [SAP Help – Cost Component](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b1a2d553088f4308e10000000a174cb4.html).

Ví dụ:

~~~text
Itemization:
  LAB activity = 1.800.000 VND
  cost element = secondary activity allocation

Cost component split:
  Production labor = 1.800.000 VND
~~~

Không cộng 1.800.000 ở cả hai báo cáo. Dòng thứ hai là phân loại lại của dòng thứ nhất.

### 5.2. Kiểm tra đủ ba tổng

Khi báo cáo nói “component split lệch itemization”, lập ba tổng cùng điều kiện:

1. Tổng itemization theo cost base và currency.
2. Tổng cost component split theo cùng view và base.
3. Tổng từng nhóm sau khi làm rõ dòng loại trừ, làm tròn, co-product/by-product hoặc fixed/variable.

Bảng reconciliation:

| Khoản | Itemization | Cost component split | Chênh lệch | Kiểm tra tiếp |
|---|---:|---:|---:|---|
| Vật tư | | | | cost element/origin/account determination |
| Hoạt động nội bộ | | | | activity cost element và primary split nếu dùng |
| Overhead | | | | costing sheet/credit key |
| Additive/process | | | | item category, view và thời hạn |
| Tổng | | | | cost base, currency, rounding |

Nếu component split không có dòng hoạt động nhưng tổng vẫn đúng, có thể đang xem view không phân rã primary costs hoặc mapping component không như người dùng kỳ vọng. Không kết luận activity bị mất nếu itemization vẫn thể hiện dòng đó.

### 5.3. Fixed và variable không phải hai khoản chi phí cộng thêm

Một cost component có thể chứa tổng và phần fixed; variable có thể được suy ra theo cấu hình. Khi hiển thị full costs, tổng đã bao gồm fixed và variable. Khi hiển thị variable view, chỉ phần phù hợp được lấy. Vì vậy:

~~~text
Full = Fixed + Variable
Variable view ≠ Full + Variable
~~~

Một cost estimate có setup cố định 400.000 VND và chi phí chạy biến đổi 10.000.000 VND có full cost 10.400.000 VND. Nếu view variable là 10.000.000, không được cộng thêm 400.000 lần nữa rồi gọi đó là “tổng variable”.

Cost component structure còn quy định component nào được roll up. Chi phí nguyên liệu của cụm có thể xuất hiện tại thành phẩm qua cost rollup; chi phí S&A có thể có quy tắc khác. Người kiểm tra phải xem thuộc tính component thay vì tự suy từ tên “material” hay “production”.

### 5.4. Primary cost component split là góc nhìn khác

Primary cost component split có thể phân rã chi phí của internal activity/process về các yếu tố gốc như wages, energy hoặc depreciation. Nó hỗ trợ phân tích nguyên nhân chi phí nhưng không phải một khoản chi phí thứ hai. Nguồn: [SAP Help – Primary Cost Component Split](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/a8a2d553088f4308e10000000a174cb4-1368.html?q=KEU5&version=2023.latest).

Ví dụ:

~~~text
Activity MACHINE = 2.000.000 VND
COGM split: Production activity = 2.000.000
Primary split: Energy = 700.000, Depreciation = 800.000, Labor = 500.000
~~~

Primary split giúp trả lời “2.000.000 này bắt nguồn từ yếu tố nào?”. Nó không cho phép cộng 2.000.000 với 700.000 + 800.000 + 500.000.

### 5.5. Component sai có thể là mapping sai, không phải số tiền sai

Các nguồn gán cost element vào component khác nhau: vật tư qua account determination, internal activity qua activity type master, overhead qua costing sheet; origin group cho phép tách thêm vật tư cùng cost element. Nguồn: [SAP Learning – Explaining the Cost Component Split](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/explaining-the-cost-component-split).

Khi số tiền đúng nhưng component sai, kiểm tra theo thứ tự:

- Cost element thực sự của dòng.
- Origin group hoặc thông tin phân loại trên material.
- Cost component structure gắn với costing variant.
- Cost component view đang hiển thị.
- Thuộc tính rollup, COGM, inventory và fixed/variable.
- Có main/auxiliary split hay primary split không.

Không sửa material quantity hay activity rate chỉ để chuyển một dòng sang component khác.

## 6. Overhead: kiểm tra base, rate và credit

### 6.1. Costing sheet được xử lý theo các dòng

Costing sheet liên kết calculation base, overhead rate/điều kiện và credit. Các base row, overhead row và totals row được xử lý theo thứ tự; overhead row tham chiếu base hoặc totals row. Nguồn: [SAP Help – Costing Sheet](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/b412d553088f4308e10000000a174cb4-979.html?q=Deriving+the+Functional+Area&version=2023.latest).

Một dòng overhead cần được kiểm tra như một phép tính có dấu vết:

~~~text
Đối tượng áp dụng
→ calculation base gồm dòng/cost element/origin nào
→ dependency chọn rate nào
→ rate theo % hoặc theo lượng
→ credit key/cost element của overhead
→ số tiền itemization
→ component nhận chi phí
~~~

Rate giống nhau nhưng base khác vẫn tạo tổng khác. Base giống nhau nhưng dependency plant/material/overhead group khác vẫn có thể chọn rate khác.

### 6.2. Overhead theo tỷ lệ và theo lượng

Với overhead theo tỷ lệ:

~~~text
Overhead = Base cost × Rate %
~~~

Với overhead theo lượng:

~~~text
Overhead = Quantity basis × Amount per unit
~~~

Không áp công thức phần trăm cho một dòng được cấu hình theo lượng. Cũng không lấy “tổng material” làm base nếu costing sheet chỉ chứa một nhóm cost element hoặc origin.

SAP mô tả calculation base có thể phân biệt fixed/variable, cost element/origin hoặc cost center/activity type theo loại overhead. Nguồn: [SAP Help – Costing Sheet for Overhead Calculations](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880267.html?locale=en-US&state=PRODUCTION&version=1.0).

### 6.3. Credit không phải phép giảm chi phí estimate

Credit key xác định object/cost element được ghi có khi overhead phát sinh trong actual/event-based allocation. Trong preliminary/material cost estimate, credit có thể là thông tin điều khiển dòng overhead chứ không phải bằng chứng đã có một bút toán actual. Khi người dùng hỏi “vì sao cost estimate có overhead nhưng cost center chưa được credit?”, tách planned calculation khỏi actual posting trước khi điều tra.

Một costing sheet bị thay đổi base, dependency hoặc custom definition có thể tạo số bất ngờ. Nếu tổ chức có user-exit hoặc dependency tùy chỉnh, ghi rõ đã kiểm tra hay chưa; không gọi kết quả là “SAP standard” khi chưa biết phần cấu hình mở rộng.

### 6.4. Overhead kéo theo component split

Cost view và component structure có thể xác định phần chi phí dùng làm base overhead cho cấp dưới hoặc phần được đưa vào inventory valuation. Do đó khi so overhead giữa hai estimate, cần giữ cùng cost view và cùng phạm vi rollup. Nguồn: [SAP Help – Cost Component Views in Material Costing](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/b4a2d553088f4308e10000000a174cb4-233.html?q=Translation+Ratios+Currency).

Nếu base overhead của estimate mới chứa thêm một component vì cấu hình view đổi, chênh lệch không phải do activity rate tăng. Hãy mô tả thay đổi view trước khi mở ticket cho CO rate.

## 7. Quy trình khoanh vùng theo lớp

### 7.1. Bước A — Chụp header và điều kiện chạy

Trước khi mở log, tạo snapshot:

~~~text
Material/plant:
Costing variant/version/type:
Costing lot + UoM:
Quantity structure date:
Valuation date:
Costing validity:
Production version/BOM/routing:
Currency/cost view/cost base:
Status và thời điểm:
~~~

Nếu không có snapshot, một lần chạy lại sau khi sửa master data có thể bị nhầm với kết quả ban đầu. Tách “as-is result” và “rerun result” thành hai hồ sơ.

### 7.2. Bước B — Phân loại thông báo

Tách log theo:

- Lỗi ngăn hoàn thành hoặc ngăn chuyển giá.
- Cảnh báo cần đánh giá về nội dung.
- Thông tin chỉ mô tả dữ liệu đã chọn.
- Thông báo lặp lại do nhiều cấp của cùng một input.

Ghi item number/reference object của từng thông báo. Một lỗi ở material cấp thấp có thể tạo thông báo phụ thuộc ở material cấp cao. Sửa cấp cao trước khi sửa nguồn thường chỉ che triệu chứng.

### 7.3. Bước C — Kiểm tra cấu trúc trước giá

Nếu itemization thiếu component hoặc operation:

1. Đọc production version/BOM/routing đã chọn.
2. Kiểm tra ngày hiệu lực, lot range, usage/status và costing relevance.
3. Kiểm tra control key/costing indicator của operation.
4. Kiểm tra phantom/special procurement/transfer/reference nếu có.
5. Chỉ sau đó kiểm tra material price hoặc activity rate.

Quantity structure date là mốc chọn BOM và routing, nên một giá đúng không bù được cấu trúc sai. Nguồn: [SAP Help – Cost Estimate with Quantity Structure: Process Flow](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/c4a4b9537cceb44ce10000000a174cb4.html).

### 7.4. Bước D — Kiểm tra lượng và đơn vị

Với mỗi dòng, lập cầu nối:

~~~text
Lượng nguồn + base quantity
→ costing lot
→ scrap/fixed quantity/quy đổi UoM
→ activity formula hoặc quantity basis
→ quantity itemization
~~~

Nếu chênh lệch 10, 100 hoặc 1.000 lần, ưu tiên kiểm tra base quantity, price unit và UoM trước khi mở vấn đề rate. Ghi lại cả lượng gốc và lượng quy đổi; chỉ ghi lượng cuối cùng sẽ khó phát hiện lỗi ở giữa.

### 7.5. Bước E — Kiểm tra nguồn định giá

Vật tư:

- Valuation variant và strategy sequence.
- Material/plant, valuation date, validity.
- Giá, price unit, UoM và currency.
- Planned/standard/purchasing price thực sự được chọn.
- Giá thuộc batch/valuation view nào nếu có.

Internal activity:

- Cost center và activity type từ work center.
- Formula/standard value/efficiency tạo ra quantity.
- Activity price, kỳ, version/plan category theo cấu hình.
- Currency conversion và price unit.

SAP Public Edition mô tả strategy sequence dùng giá đầu tiên có sẵn; plant-specific valuation variant có thể ưu tiên hơn variant không gắn plant trong phạm vi đó. Nguồn: [SAP Help – Configuration of Valuation Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/63652bacb5b2443688fee1ed26f1d38f.html?locale=en-US). Dùng như ví dụ edition-specific, không áp cứng cho mọi hệ.

### 7.6. Bước F — Kiểm tra overhead và component mapping

Sau khi vật tư và activity khớp, đối chiếu base overhead. Nếu overhead lệch, không sửa trực tiếp số tiền; hãy xác định base row, rate row, dependency, credit key và cost component nhận giá trị.

Sau đó cộng theo itemization và so với split trên cùng view. Nếu total khớp nhưng component sai, điều tra mapping; nếu total không khớp, điều tra dòng thiếu, double count, rounding, view/base hoặc cost rollup.

### 7.7. Bước G — Tái tính và lưu dấu vết

Khi đã sửa đúng nguồn:

1. Ghi master data/configuration trước sửa.
2. Xác định estimate/run nào cần tái tính.
3. Chạy lại với cùng khóa so sánh hoặc ghi rõ tham số đã đổi.
4. Đọc status và log mới.
5. So sánh itemization, multilevel BOM, split và total.
6. Chỉ sau khi nội dung được duyệt mới xem xét mark/release theo quy trình doanh nghiệp.

Costing run có các bước selection, BOM explosion, costing, analysis và price update; nếu một bước có lỗi, log của bước đó là bằng chứng để lặp đúng bước cần thiết. Nguồn: [SAP Help – Costing run](https://help.sap.com/docs/SUPPORT_CONTENT/ficontrolling/3361880913.html).

Không xóa log cũ hoặc ghi đè expected bằng observed mới. Lưu kết quả trước và sau sửa để có thể giải thích biến động.

## 8. Ca kiểm tra giả định: tổng đúng, nguồn sai và component sai

### 8.1. Dữ kiện ca

Công ty giả định tính cost estimate cho FG-QA01 tại plant P300, costing lot 100 EA. Các ngày và mã sau chỉ phục vụ học:

| Tham số | Dữ kiện |
|---|---|
| Material/plant | FG-QA01/P300 |
| Costing lot | 100 EA |
| BOM base quantity | 10 EA |
| Quantity structure date | 01/03/2027 |
| Valuation date | 01/03/2027 |
| Cấu trúc | PV-QA01, BOM alternative 01, routing RT-QA01/counter 01 |
| Currency | VND |
| Phạm vi | Chi phí sản xuất dự kiến, một cost component view |
| Loại trừ | Không scrap, không additive cost, không external operation, không co-product |

BOM:

| Item | Component | Lượng cho 10 EA | Giá hợp lệ theo strategy |
|---|---|---:|---:|
| 0010 | RM-A | 20 KG | 50.000 VND/KG |
| 0020 | RM-B | 10 EA | 12.000 VND/EA |
| 0030 | PK-C | 1 EA | 5.000 VND/EA |

Routing:

| Operation/activity | Lượng cho operation base 10 EA | Rate |
|---|---:|---:|
| MACH | 0,40 H | 300.000 VND/H |
| LAB | 0,80 H | 150.000 VND/H |
| SET | 2 H cho một lot | 250.000 VND/H |

Costing sheet giả định:

- Overhead vật tư 2% trên RM-A + RM-B; không gồm PK-C.
- Overhead sản xuất 5% trên MACH + LAB; không gồm SET.

### 8.2. Expected theo dữ kiện ca

Hệ số BOM và routing = 100 / 10 = 10.

| Dòng | Lượng | Giá | Chi phí |
|---|---:|---:|---:|
| RM-A | 200 KG | 50.000 | 10.000.000 |
| RM-B | 100 EA | 12.000 | 1.200.000 |
| PK-C | 10 EA | 5.000 | 50.000 |
| **Tổng vật tư** | | | **11.250.000** |
| MACH | 4 H | 300.000 | 1.200.000 |
| LAB | 8 H | 150.000 | 1.200.000 |
| SET | 2 H | 250.000 | 500.000 |
| **Tổng hoạt động** | | | **2.900.000** |
| OH vật tư | base 11.200.000 × 2% | | 224.000 |
| OH sản xuất | base 2.400.000 × 5% | | 120.000 |
| **Tổng overhead** | | | **344.000** |
| **Tổng estimate** | | | **14.494.000 VND** |
| **Đơn giá cho 1 EA** | | | **144.940 VND/EA** |

Expected component view của ca:

| Component giả định | Giá trị |
|---|---:|
| Material | 11.250.000 |
| Internal activity | 2.900.000 |
| Overhead | 344.000 |
| **Tổng** | **14.494.000** |

Đây là mốc kiểm tra tay, không phải observed result.

### 8.3. Snapshot observed giả định và log

Giả sử lần chạy đầu trả về status KA và log có một cảnh báo mô phỏng M-01 “giá kế hoạch của RM-A được sử dụng”. M-01 là nhãn tình huống do bài đặt, không phải mã thông báo SAP. Người dùng cho rằng vì status KA nên kết quả đúng. Khi mở itemization, thấy:

- RM-A: 200 KG × 45.000 = 9.000.000 VND.
- RM-B, PK-C, MACH, LAB và SET có lượng/rate như expected; hai tỷ lệ overhead giữ nguyên, còn base và số tiền overhead vật tư đi theo giá RM-A quan sát được.
- Cost component split hiển thị “Material” 10.250.000 VND, “Internal activity” 2.900.000 và “Overhead” 324.000.

Tổng observed = 10.250.000 + 2.900.000 + 324.000 = **13.474.000 VND**.

Bảng phân loại:

| Quan sát | Kết luận được phép | Chưa được kết luận |
|---|---|---|
| Status KA | Costing hoàn thành không có lỗi loại E theo status hiện tại | Tất cả giá và quantity đúng nghiệp vụ |
| Cảnh báo M-01 | Có dấu hiệu dùng nguồn giá kế hoạch/fallback cần xem | Cảnh báo tự chứng minh giá 45.000 là sai |
| RM-A 45.000 | Itemization đang định giá theo giá quan sát được | Chưa biết strategy, validity hoặc plant setting có phù hợp |
| Tổng thấp hơn expected 1.020.000 | Chênh lệch khớp một dòng giá và overhead đi theo base | Chưa biết có lỗi cấu hình hay expected dùng sai nguồn |

Chênh lệch được nối số:

~~~text
RM-A trực tiếp:
200 × (45.000 − 50.000) = −1.000.000

OH vật tư đi theo base RM-A:
−1.000.000 × 2% = −20.000

Tổng chênh lệch:
−1.020.000

13.474.000 + 1.020.000 = 14.494.000
~~~

Kết quả này cho thấy tổng và overhead có thể khớp hoàn toàn với **một nguồn giá khác**. Để kết luận lỗi, phải kiểm tra valuation variant/strategy, validity, plant-specific override và price source trên item; không sửa trực tiếp tổng.

### 8.4. Một lỗi phân loại nhưng không đổi tổng

Giả sử sau khi chỉnh nguồn giá, itemization đã khớp expected 14.494.000. Tuy nhiên component split quan sát:

| Component observed | Giá trị |
|---|---:|
| Material | 12.450.000 |
| Internal activity | 1.700.000 |
| Overhead | 344.000 |
| **Tổng** | **14.494.000** |

Tổng vẫn khớp nhưng 1.200.000 VND đã dịch từ component hoạt động sang material so với expected. Khi drilldown snapshot mô phỏng, giả sử dòng LAB vẫn có đúng lượng, rate và số tiền nhưng allocation cost element của LAB đang được gán vào component Material. Đây là **ca kiểm tra mapping**: chi phí hoạt động có mặt đầy đủ nhưng nằm sai nhóm theo thiết kế đã duyệt của ca.

Hướng xử lý:

1. So itemization theo cost element để xác nhận tổng hoạt động và overhead thật sự.
2. Kiểm tra cost component structure và thuộc tính component.
3. Kiểm tra việc gán allocation cost element của LAB vào component; xác nhận có cùng origin và cùng view.
4. Xác nhận main/auxiliary hoặc primary split có đang bị trộn không.
5. Chỉ khi mapping đúng mới bàn đến số liệu dùng cho inventory/standard price.

Thông điệp học tập: tổng đúng không đủ chứng minh component split đúng.

### 8.5. Expected và observed phải có cột bằng chứng

| Dòng | Expected | Observed snapshot | Bằng chứng cần lấy |
|---|---:|---:|---|
| RM-A quantity | 200 KG | 200 KG | BOM item, base quantity, UoM |
| RM-A price | 50.000/KG | 45.000/KG | Price strategy/source, validity, plant |
| RM-A cost | 10.000.000 | 9.000.000 | Itemization và price unit |
| OH vật tư | 224.000 | 204.000 | Costing sheet base + rate |
| Total | 14.494.000 | 13.474.000 | Same view/base/currency |
| Component mapping | Material 11.250.000; activity 2.900.000; OH 344.000 | Snapshot khác | Cost element/component mapping |

Nếu chưa có source price detail, observed “45.000” chỉ là số đang hiển thị, chưa phải lý do cuối cùng. Ghi trạng thái bằng chứng như “đã quan sát”, “đã xác nhận cấu hình”, “chưa xác nhận”.

## 9. Ca có lỗi kỹ thuật và lỗi kế thừa nhiều cấp

### 9.1. Dữ kiện

Ca độc lập khác: FG-QA02 dùng SUB-QA02. Costing variant yêu cầu định giá planned price trước, current standard sau.

- SUB-QA02 có BOM và routing hợp lệ nhưng RM-Z không có giá nào thỏa sequence tại valuation date.
- Log của SUB-QA02 có CK465.
- FG-QA02 dùng SUB-QA02 làm input.

Kỳ vọng hợp lý là lỗi nguồn ở RM-Z hoặc level SUB cần được xử lý trước. Nếu log của FG-QA02 cũng báo không thể xác định giá cho SUB-QA02, đó có thể là follow-up, không phải một vấn đề giá riêng ở thành phẩm.

### 9.2. Cách điều tra

1. Mở log theo costing level để xác định lỗi đầu tiên phát sinh.
2. Kiểm tra RM-Z: material/plant, strategy, ngày, price unit, currency và dữ liệu giá.
3. Tái tính SUB-QA02 và xác nhận status/log.
4. Chỉ sau đó tái tính FG-QA02; kiểm tra cost rollup và itemization.
5. Ghi rõ log trước và sau, tránh xóa thông báo kế thừa.

SAP mô tả costing level xác định thứ tự cost material và hiển thị status/message count theo level. Nguồn: [SAP Help – Costing Level Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/6b95d7531a4d414de10000000a174cb4.html).

Một giá không xác định ở cấp dưới có thể làm cấp trên không có giá theo. Nếu sửa một giá tùy ý ở thành phẩm để “qua lỗi”, estimate có thể mất dấu nguồn chi phí và gây sai toàn bộ rollup.

## 10. So sánh hai estimate bằng itemization

### 10.1. Khi dùng report comparison

Itemization comparison có thể đối chiếu hai cost estimate theo item number, item category, cost element, resource, material, cost center, work center, activity type, operation, BOM item và cost component. Có thể chọn cost base và currency phù hợp cho báo cáo. Nguồn: [SAP Help – Itemization Comparison](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/c1a6d7531a4d414de10000000a174cb4.html).

Đừng chỉ so tổng. Chọn các cột tạo được câu chuyện:

| Cột so sánh | Dùng để phát hiện |
|---|---|
| Material/BOM item | Thêm, bớt hoặc đổi thành phần |
| Quantity/UoM | Thay đổi lượng hoặc conversion |
| Price/price unit | Thay đổi nguồn và bậc giá |
| Operation/work center | Đổi routing hoặc work center |
| Cost center/activity type | Đổi liên kết CO |
| Cost element/component | Đổi mapping |
| Fixed/variable | Đổi cách nhìn cost component |
| Costing level | Dòng cấp dưới được rollup khác |

Nếu report hiển thị một base hoặc currency khác hai estimate gốc, đưa chúng về cùng cơ sở trước khi kết luận chênh lệch.

### 10.2. Cầu nối biến động theo bốn nhóm

Một báo cáo biến động nên tách:

1. **Structure variance:** dòng hoặc operation mới/mất.
2. **Quantity variance:** cùng dòng nhưng lượng/UoM/scrap/formula thay đổi.
3. **Price variance:** cùng lượng nhưng price/rate/source thay đổi.
4. **Classification/view variance:** tổng nguồn giống nhưng component/view/fixed-variable khác.

Với một dòng có quantity Q và price P đã chuẩn hóa:

~~~text
Cũ = Q0 × P0
Ảnh hưởng lượng = (Q1 − Q0) × P0
Ảnh hưởng giá = Q1 × (P1 − P0)
Mới = Cũ + ảnh hưởng lượng + ảnh hưởng giá
~~~

Sau đó nối overhead dựa trên base thay đổi. Đây là phân rã phục vụ phân tích, không tự đặt tên là variance category trong SAP.

### 10.3. Ví dụ cầu nối nhỏ

Estimate A: 100 KG × 50.000 = 5.000.000 VND.  
Estimate B: 120 KG × 55.000 = 6.600.000 VND.

~~~text
Ảnh hưởng lượng = (120 − 100) × 50.000 = 1.000.000
Ảnh hưởng giá = 120 × (55.000 − 50.000) = 600.000
Tổng tăng = 1.600.000
~~~

Nếu material overhead 2% trên dòng này, overhead tăng 32.000 VND; tổng chênh lệch sau overhead là 1.632.000 VND. Cần ghi rõ overhead được nối sau khi xác nhận base direct cost.

## 11. Khi nào được chuyển sang mark/release?

### 11.1. Cost estimate không tự cập nhật material master

Lưu cost estimate tạo một kết quả costing; mark cập nhật future price; release cập nhật standard price theo quy trình. Nguồn: [SAP Help – Price Update](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/8696d7531a4d414de10000000a174cb4.html).

Chỉ nên chuyển bước khi:

- Đúng material/plant và mục đích costing.
- Quantity structure đã được duyệt.
- Các dòng giá, activity, overhead và component đã có bằng chứng.
- Log không còn lỗi cần xử lý.
- Thời hạn, kỳ mở và quyền cập nhật phù hợp.
- Owner nghiệp vụ duyệt tác động của giá mới.

Costing status KF không thể chuyển kết quả sang material master theo cơ chế SAP mô tả; cần sửa lỗi và costing lại. Nguồn: [SAP Help – Costing Status](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/9195d7531a4d414de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

### 11.2. Không dùng release để kiểm tra giả thuyết

Release làm giá chuẩn mới có hiệu lực cho valuation material movements và có thể thay đổi giá trị tồn kho trong phạm vi áp dụng. Vì vậy không dùng release làm phép thử để kiểm tra một giả thuyết về số liệu. Nguồn: [SAP Help – Releasing Standard Cost Estimates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/48b24fbadbee4e0b9dae0e2b72762e68/9d96d7531a4d414de10000000a174cb4.html).

Nếu cần xác nhận tác động, dùng display/simulation/report phù hợp trước, ghi expected/observed và xin phê duyệt theo quy trình tổ chức. Bài này dừng ở kiểm tra và phân tích cost estimate.

## 12. Thực hành độc lập: tìm biến động rate và sai component

### 12.1. Đề bài

Ca FG-EX05 độc lập với các ca ở trên. Không lấy giá, mã vật tư hoặc overhead base của FG-QA01/FG-QA02 sang ca này.

Doanh nghiệp giả định đã duyệt bộ đầu vào expected cho FG-EX05 tại plant P500. Người học cần phân tích một snapshot mô phỏng để bàn giao sai lệch. Chưa có truy cập hay quan sát SAP thực tế.

| Tham số | Dữ kiện chung |
|---|---|
| Costing lot | 80 EA |
| BOM base quantity | 10 EA |
| Routing operation base quantity | 10 EA |
| Ngày cấu trúc và valuation | 01/04/2027 |
| Phạm vi | VND, full costs, một view COGM trong ca |
| Cấu trúc | Một BOM/routing hợp lệ, giống nhau giữa expected và snapshot |
| Loại trừ | Không scrap, không ngoại tệ, không additive cost, không co-product, không chuyển dùng estimate cũ |
| Price unit | Mọi giá dưới đây ghi theo một đơn vị lượng đã nêu |

Đầu vào expected đã được duyệt:

| Dòng | Lượng nguồn | Giá/rate |
|---|---|---:|
| RM-P | 20 KG cho 10 EA thành phẩm | 40.000 VND/KG |
| PK-P | 10 EA cho 10 EA thành phẩm | 6.000 VND/EA |
| MACH-P | 1 H cho 10 EA thành phẩm | 200.000 VND/H |
| LAB-P | 1,5 H cho 10 EA thành phẩm | 100.000 VND/H |
| SET-P | 1,5 H cho một costing lot | 200.000 VND/H |

Công thức run activity nhân theo lot/base quantity; setup giữ 1,5 H cho lot này. Không có efficiency/splits điều chỉnh lượng.

Overhead theo đề bài:

- Material overhead 3% trên chi phí RM-P, loại PK-P.
- Production overhead 10% trên MACH-P + LAB-P, loại SET-P.
- Hai khoản không áp chồng nhau.

Thiết kế component được duyệt: RM-P và PK-P vào Material; MACH-P/LAB-P/SET-P vào Internal activity; hai overhead vào Overhead.

Snapshot mô phỏng A có cùng khóa so sánh, status KA. Các dòng quantity khớp dữ kiện. MACH-P có rate 220.000 VND/H; các rate khác khớp expected. Hai overhead được tính theo cùng quy tắc base/rate của đề, sử dụng giá trị snapshot. Snapshot chưa cung cấp kỳ và strategy/source của rate MACH-P.

Component split của snapshot A:

| Component | Số tiền snapshot A |
|---|---:|
| Material | 8.080.000 |
| Internal activity | 2.060.000 |
| Overhead | 488.000 |
| Tổng | 10.628.000 VND |

Thông tin drilldown bổ sung của đề: số tiền LAB-P là 1.200.000 VND, allocation cost element của LAB-P đang được gán vào component Material. Dữ liệu này chỉ mô tả tình huống giả định.

Nhiệm vụ:

1. Tính expected itemization và expected component split cho 80 EA.
2. Tính snapshot A từ lượng/rate và overhead để xác minh tổng 10.628.000.
3. Phân rã chênh lệch tổng thành tác động MACH-P và production overhead.
4. Tách sai lệch số tiền khỏi sai lệch component; giải thích vì sao tổng component vẫn khớp itemization.
5. Viết kết luận ngắn nêu dữ liệu nào đã đủ xác nhận, dữ liệu nào còn thiếu để kết luận nguyên nhân chọn rate.
6. Một estimate lịch sử khác không có log hoặc itemization để mở lại: nêu hai kiểm tra đầu tiên trước khi kết luận dữ liệu bị lỗi.

Làm bảng lượng–giá và kết luận trước khi đọc phần tự đối chiếu.

### 12.2. Tự đối chiếu — expected

Hệ số lượng = 80 / 10 = 8.

| Dòng | Lượng cho lot | Rate/price | Chi phí expected |
|---|---:|---:|---:|
| RM-P | 160 KG | 40.000 | 6.400.000 |
| PK-P | 80 EA | 6.000 | 480.000 |
| MACH-P | 8 H | 200.000 | 1.600.000 |
| LAB-P | 12 H | 100.000 | 1.200.000 |
| SET-P | 1,5 H | 200.000 | 300.000 |
| Material overhead | Base 6.400.000 | 3% | 192.000 |
| Production overhead | Base 2.800.000 | 10% | 280.000 |
| **Tổng** | | | **10.452.000 VND** |

Expected một EA = 10.452.000 / 80 = **130.650 VND/EA**.

| Component expected | Giá trị |
|---|---:|
| Material | 6.880.000 |
| Internal activity | 3.100.000 |
| Overhead | 472.000 |
| **Tổng** | **10.452.000** |

Không cộng các dòng tổng component vào tổng itemization; đây là hai cách trình bày cùng một kết quả.

### 12.3. Tự đối chiếu — snapshot A và cầu nối tổng

MACH-P snapshot A = 8 H × 220.000 = 1.760.000 VND.

~~~text
Snapshot A:
Vật tư = 6.400.000 + 480.000 = 6.880.000
Hoạt động = 1.760.000 + 1.200.000 + 300.000 = 3.260.000
Material OH = 6.400.000 × 3% = 192.000
Production OH = (1.760.000 + 1.200.000) × 10% = 296.000

Tổng = 6.880.000 + 3.260.000 + 192.000 + 296.000
     = 10.628.000 VND
~~~

Cầu nối chênh lệch:

~~~text
Rate MACH-P:
8 × (220.000 − 200.000) = +160.000

Production OH đi theo base:
160.000 × 10% = +16.000

Tổng tăng = +176.000
10.452.000 + 176.000 = 10.628.000
~~~

Chi phí một EA tăng 176.000 / 80 = 2.200 VND, từ 130.650 lên **132.850 VND/EA**. Không có tác động material overhead vì base RM-P giữ nguyên.

### 12.4. Tự đối chiếu — component và kết luận

Nếu mapping đúng theo thiết kế, component của snapshot A phải là:

| Component | Theo dòng nguồn snapshot A | Snapshot A hiển thị | Chênh lệch phân loại |
|---|---:|---:|---:|
| Material | 6.880.000 | 8.080.000 | +1.200.000 |
| Internal activity | 3.260.000 | 2.060.000 | −1.200.000 |
| Overhead | 488.000 | 488.000 | 0 |
| **Tổng** | **10.628.000** | **10.628.000** | **0** |

Có hai vấn đề cần tách:

- Rate MACH-P cao hơn đầu vào expected, làm tổng tăng 176.000 gồm overhead đi theo.
- LAB-P 1.200.000 được gán sang Material, làm nhóm sai nhưng không đổi tổng.

Đề đã cung cấp drilldown mapping LAB-P nên đủ căn cứ kết luận component không theo thiết kế đã duyệt. Với rate MACH-P, chỉ đủ kết luận số đang dùng khác expected; còn phải lấy source/strategy, cost center/activity type, kỳ và bối cảnh kế hoạch/thực tế để xác định vì sao chọn 220.000. Không kết luận “rate master sai” chỉ từ tổng chênh.

Mẫu kết luận:

> Snapshot mô phỏng A cao hơn expected 176.000 VND cho 80 EA do MACH-P tăng 160.000 và production overhead tăng 16.000. LAB-P bị phân loại sang Material 1.200.000 theo dữ kiện drilldown, làm component sai nhưng tổng không đổi. Cần xác nhận nguồn và kỳ của rate MACH-P trước khi chỉ định dữ liệu cần sửa. Chưa xem xét price update.

Với estimate lịch sử không mở được log/itemization, hai kiểm tra đầu là đúng khóa/chức năng display và điều kiện lưu log/itemization của costing variant tại lần tính liên quan. Không có dữ liệu chi tiết để đọc là giới hạn bằng chứng; không tự chứng minh estimate chưa từng được tính.

## 13. Mẫu hồ sơ bàn giao lỗi

~~~text
Tiêu đề:
Material/plant:
Estimate number hoặc khóa:
Mục đích và costing variant:
Costing lot/UoM:
Quantity structure date:
Valuation date:
Costing date from/to:
Production version/BOM/routing thực tế:
Currency/cost view/cost base:
Status trước:
Thông báo và item/level liên quan:

Expected:
Observed:
Chênh lệch:
Giả thuyết ưu tiên:
Bằng chứng đã có:
Bằng chứng còn thiếu:
Nguồn dữ liệu cần sửa:
Phạm vi tác động (material/plant/level):
Estimate/rerun sau sửa:
Status sau:
Đề nghị mark/release: Chưa xem xét / Đủ điều kiện sau duyệt
~~~

Một hồ sơ tốt cho phép người khác tái hiện câu hỏi mà không phải đoán report nào, kỳ nào hay currency nào đã được dùng.

## 14. Checklist thực hành

### Trước khi kết luận

- [ ] Đúng material, plant, estimate và mục đích.
- [ ] Đã ghi costing lot, cost base, currency và cost view.
- [ ] Đã ghi cả quantity structure date và valuation date.
- [ ] Đã xác nhận production version/BOM/routing thực tế.
- [ ] Đã đọc status và log theo đúng lần chạy.
- [ ] Đã kiểm tra itemization, quantity, UoM, price unit và source.
- [ ] Đã kiểm tra operation, work center, cost center, activity type và rate.
- [ ] Đã kiểm tra costing sheet, base, rate, dependency và credit.
- [ ] Đã so tổng itemization với component split trên cùng view.
- [ ] Đã phân biệt main/auxiliary/primary split nếu có.
- [ ] Đã kiểm tra cost rollup và lỗi cấp dưới.
- [ ] Đã tách expected khỏi observed.
- [ ] Đã ghi source data cần sửa và phạm vi ảnh hưởng.
- [ ] Chưa mark/release khi chưa duyệt nội dung.

### Kết quả học tập

Người học đạt mục tiêu khi có thể:

1. Giải thích một cost estimate bằng header, log, itemization, multilevel BOM và component split.
2. Phân biệt lỗi kỹ thuật, lỗi nội dung và lỗi phân loại.
3. Nối một chênh lệch tổng về quantity, price, overhead hoặc mapping.
4. Tìm nguyên nhân ở cấp dưới thay vì sửa triệu chứng ở thành phẩm.
5. Lập expected/observed và hồ sơ bàn giao có thể tái hiện.
6. Biết giới hạn của kết quả planned trước khi liên hệ mark/release.

Với ca FG-QA01, mốc expected là **14.494.000 VND cho 100 EA**, tương ứng **144.940 VND/EA**. Snapshot observed thấp hơn **1.020.000 VND** vì giá RM-A trong dữ kiện quan sát thấp hơn 5.000 VND/KG và overhead vật tư đi theo base. Đây là phép nối số học của ca giả định; không phải dữ liệu SAP thực tế và không nên dùng để khẳng định cấu hình của một hệ thống cụ thể.
