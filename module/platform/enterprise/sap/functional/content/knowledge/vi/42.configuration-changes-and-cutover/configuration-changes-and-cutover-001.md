# Phân tích phụ thuộc trước khi thay đổi cấu hình đã sử dụng trong giao dịch

## 1. Bối cảnh và mục tiêu

Trong SAP, thay đổi một dòng customizing không đồng nghĩa chỉ thay một màn hình. Một cấu hình đã được dùng có thể tác động tới **dữ liệu chủ, chứng từ còn mở, các bước xử lý tiếp theo, tài khoản hạch toán, báo cáo và giao diện liên phân hệ**. Rủi ro lớn nhất thường nằm ở khoảng chuyển tiếp: chứng từ đầu chuỗi được tạo theo quy tắc cũ nhưng chứng từ cuối chuỗi lại sử dụng quy tắc mới.

Ví dụ: doanh nghiệp đang nhận hàng mua qua một tài khoản **GR/IR clearing**. Nếu đổi xác định tài khoản GR/IR trong khi một phần goods receipt chưa được đối chiếu bằng invoice, hệ thống có thể tạo ra chứng từ mới trên tài khoản khác. **Số dư tổng toàn bộ tài khoản có thể bằng 0 nhưng các tài khoản riêng lẻ còn số dư đối ứng**, khiến đối soát cuối kỳ và xử lý các chứng từ mở trở nên phức tạp.

Bài thuộc chương **Thay đổi và chuyển đổi** của mô-đun **SAP_FUNCTIONAL**. Năng lực cần rèn luyện là cấu hình và kiểm chứng SAP trên các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch **trước và sau thay đổi**.

Sau bài học, người học có thể:

1. Xác định chính xác **đối tượng cấu hình, khóa xác định và phạm vi tổ chức** của thay đổi.
2. Lần theo chuỗi **cấu hình → dữ liệu chủ → chứng từ đang mở → chứng từ mới → FI/CO và báo cáo**.
3. Phân biệt tác động **hồi tố, chỉ áp dụng cho nghiệp vụ mới, hoặc tái xác định tại bước xử lý tiếp theo**.
4. Xây dựng **impact assessment**, bảng phụ thuộc, regression tests, cutover plan và quyết định go/no-go.
5. Nhận diện những trường hợp cần **đóng chứng từ mở, chuyển tiếp có kiểm soát, điều chỉnh được phê duyệt hoặc hoãn thay đổi**.
6. Xác minh dữ liệu và bút toán thực tế thay vì kết luận thay đổi thành công chỉ vì transport báo thành công.

**Giới hạn:** Tên giao dịch, menu IMG, cách xác định tài khoản và khả năng thay đổi sau khi tạo chứng từ có thể khác giữa SAP ECC, SAP S/4HANA, các tính năng localization và thiết kế khách hàng. Các số liệu, account và document ID dưới đây đều là dữ liệu **giả định cho đào tạo**; không áp dụng thẳng lên production.

## 2. Hiểu đúng “cấu hình đã sử dụng trong giao dịch”

### 2.1. Cấu hình không giống dữ liệu chủ và chứng từ

| Loại đối tượng | Ví dụ | Tác động thường gặp khi thay đổi |
|---|---|---|
| **Customizing/cấu hình** | Xác định tài khoản tự động, movement type, tolerance, tax procedure, document type, pricing procedure | Ảnh hưởng cách hệ thống xử lý nghiệp vụ phù hợp với khóa và điều kiện hiện hành |
| **Dữ liệu chủ (master data)** | Material valuation class, business partner, customer/material tax classification, cost center, production version | Ảnh hưởng nghiệp vụ dùng master tại thời điểm đọc hoặc sao chép dữ liệu |
| **Dữ liệu điều kiện và quy tắc có hiệu lực** | Pricing condition record, tax condition, exchange-rate entry | Phụ thuộc ngày hiệu lực, cặp tiền, loại giá/thuế và cơ chế tái xác định |
| **Chứng từ giao dịch** | PO, GR, invoice, sales order, delivery, billing, production order, FI document | Có thể giữ giá trị/điều kiện cũ đã sao chép, hoặc đọc lại cấu hình ở bước sau |
| **Enhancement/custom logic** | BAdI, user exit, substitution, validation, custom API | Có thể làm kết quả khác hành vi SAP standard; cần kiểm source và điều kiện riêng |
| **Giao tiếp/báo cáo** | IDoc, API, interface mapping, CDS/report, downstream accounting | Có thể phụ thuộc mã cấu hình, tài khoản hoặc trạng thái ở cả hệ nguồn và hệ đích |

Một giá trị master có thể **được tham chiếu động** hoặc **được chụp vào chứng từ** tại thời điểm tạo. Ví dụ giá trên PO đã được lưu tại dòng/condition; thay condition record sau đó không có nghĩa tự thay toàn bộ PO cũ. Ngược lại, account determination ở một bước **goods movement mới** có thể dùng customizing hiện hành. Phải biết **điểm nào SAP tái xác định**, không nói chung chung “cấu hình mới chỉ áp dụng cho chứng từ mới”.

### 2.2. Các trạng thái của chứng từ làm thay đổi tác động

| Trạng thái | Ví dụ | Câu hỏi quan trọng |
|---|---|---|
| **Chưa tạo** | PO dự kiến tuần sau | Cấu hình mới sẽ xác định thế nào? |
| **Đã tạo, chưa xử lý** | PO open, sales order open, production order created | Điều kiện nào đã lưu trên chứng từ và điều kiện nào sẽ được đọc lại? |
| **Xử lý một phần** | PO GR một phần, invoice một phần; delivery chưa PGI | Cấu hình cũ và mới có xuất hiện ở cùng chuỗi không? |
| **Đã ghi sổ** | Material document và FI journal đã post | Có giữ được lịch sử? Thay đổi cấu hình có tác động hồi tố không? |
| **Đã đảo/điều chỉnh** | Reversal, credit memo, return, price adjustment | Chứng từ đảo/tái lập lấy tài khoản và giá trị từ nguồn hay xác định lại? |
| **Đã khóa kỳ/đối soát** | Kỳ FI/MM đóng hoặc dữ liệu đã xuất báo cáo | Nếu phải điều chỉnh, có yêu cầu phê duyệt/kỳ đặc biệt không? |
| **Đang đồng bộ** | IDoc/queue/interface chưa xác nhận | Có phát sinh chuyển tiếp thiếu đồng nhất giữa hai hệ thống không? |

Đối tượng đã post thường không tự được viết lại chỉ vì transport thay customizing. Tuy nhiên **reversal, follow-on document, reposting, revaluation và báo cáo tái tính** có thể chịu ảnh hưởng quy tắc mới theo cách khác nhau. Cần có **bằng chứng test cho từng loại**.

## 3. Bảy tầng phụ thuộc phải phân tích

~~~mermaid
flowchart TD
    A["Thay đổi customizing: key, old/new, scope"] --> B["Tầng 1: Tổ chức và thời điểm hiệu lực"]
    B --> C["Tầng 2: Master/condition và mapping"]
    C --> D["Tầng 3: Chứng từ đang mở và lịch sử"]
    D --> E["Tầng 4: Follow-on MM/SD/PP/FI/CO"]
    E --> F["Tầng 5: Interface, workflow, authorization"]
    F --> G["Tầng 6: Báo cáo, đối chiếu và kiểm toán"]
    G --> H["Tầng 7: Transport, cutover, rollback/hậu kiểm"]
~~~

### 3.1. Tầng 1 — Cấu trúc tổ chức và khóa xác định

Một config có thể phụ thuộc **client, company code, chart of accounts, plant, valuation area, valuation grouping code, purchasing organization, sales area, document type, account key hoặc transaction key**. Không kết luận phạm vi chỉ dựa vào tên một dòng IMG.

Ví dụ trong xác định tài khoản MM, các khóa có thể bao gồm **chart of accounts, valuation grouping code, transaction/event key, valuation class và account modification** tùy loại posting. Không phải mọi key đều được dùng ở mọi transaction key. Với cấu hình SD revenue account determination, logic có thể xét **chart of accounts, sales organization, account assignment group, account key** và các yếu tố được cấu hình khác.

**Câu hỏi:** Nếu sửa một dòng config, những company code và plant nào thực sự sử dụng dòng đó? Có plant khác cùng valuation grouping code, hoặc company khác dùng cùng chart of accounts không?

### 3.2. Tầng 2 — Dữ liệu chủ và điều kiện liên quan

Kiểm material master và valuation class; business partner/customer/vendor master; G/L account và company-code extension; cost center/profit center; tax classification; pricing condition; BOM/routing/work center/production version khi liên quan sản xuất.

**Câu hỏi:** Config mới có đòi dữ liệu master hoặc condition chưa tồn tại ở một company/plant/sales area không? Dữ liệu đã có được hiệu lực đúng ngày và đủ quyền sử dụng chưa?

### 3.3. Tầng 3 — Chứng từ lịch sử và chứng từ còn mở

Lập danh sách **open PO, PO đã nhận một phần, invoice chưa đối chiếu, outbound delivery chưa PGI, billing chưa chuyển FI, production order chưa kết thúc, warehouse task đang mở, kỳ FI còn cần đảo chứng từ**. Không chỉ kiểm “bao nhiêu chứng từ open” mà phải định lượng **giá trị và số lượng của phần còn lại**.

**Câu hỏi:** Từng follow-on document sẽ dùng master/config đã được chụp từ nguồn hay được **redetermine** ở thời điểm post?

### 3.4. Tầng 4 — Các bút toán và hạch toán quản trị

Kiểm **stock account, GR/IR, revenue, COGS, expense, tax G/L, AP/AR, production order/cost center/profit center, settlement và account determination**. Không chỉ xem số dư FI tổng bằng 0: có thể lệch cơ cấu tài khoản, profit center hoặc kỳ.

**Câu hỏi:** Config mới tạo **tài khoản khác** hoặc **đối tượng CO khác** cho phần còn mở? Có cần bridge giữa số liệu cũ/mới và xử lý clearing được duyệt không?

### 3.5. Tầng 5 — Giao tiếp, quyền, vận hành

Kiểm mapping IDoc/API/EWM, tax engine, hệ thống mua hàng/bán hàng ngoài, workflow approval, batch jobs, reconciliation tools, quyền duy trì master/cấu hình. Dữ liệu gửi đi trước thời điểm cutover có thể được xử lý sau cutover.

**Câu hỏi:** Có thông điệp hoặc queue ở trạng thái đang chờ mà payload mang rule cũ nhưng hệ thống đích dùng config mới không?

### 3.6. Tầng 6 — Báo cáo và kiểm toán

Kiểm các báo cáo **open items, GR/IR aging, tồn kho, P&L, balance sheet, tax reporting, margin/CO-PA, profitability, Group Reporting** theo cùng kỳ, currency và scope. Account mapping vào chỉ tiêu tập đoàn hoặc báo cáo tùy chỉnh có thể cần được cập nhật.

**Câu hỏi:** Có chỉ tiêu báo cáo nào đang lọc cứng G/L cũ, movement type cũ hoặc plant mapping cũ? Dữ liệu trước/sau cutover có bị phân tán vào hai nhóm báo cáo không?

### 3.7. Tầng 7 — Triển khai và khôi phục

Kiểm transport object, thứ tự import, dependency với master/condition/interface, cửa sổ đóng băng thay đổi, cách hậu kiểm và kế hoạch khôi phục. Một transport thành công **không tự bảo đảm giao dịch đã hoặc sẽ hạch toán đúng**.

**Câu hỏi:** Nếu phát hiện lỗi sau khi có bút toán production, làm thế nào khôi phục **cấu hình** mà không xóa hoặc làm sai **dữ liệu đã post**?

## 4. Hồ sơ thay đổi cấu hình (configuration change dossier)

Trước khi lên kế hoạch transport, cần có **change request** với các trường tối thiểu:

| Trường | Nội dung cần ghi | Mục đích |
|---|---|---|
| Change ID / owner | CR-CFG-001, FI/MM/SD owner | Có người chịu trách nhiệm và lịch sử phê duyệt |
| Business objective | Chuyển xác định GR/IR sang tài khoản mới | Hiểu yêu cầu nghiệp vụ, không chỉ mã cấu hình |
| System/client/release | DEV/QAS/PRD, client, ECC/S/4HANA | Tránh suy từ một hệ thống khác |
| Object/IMG path/transport keys | SPRO node, view/table key, transport object | Xác định chính xác config bị đổi |
| **Old → New** | Key hiện tại và giá trị mục tiêu | Có baseline và cách so kết quả |
| Company/plant/COA scope | Công ty, plant, valuation area, sales area | Không ảnh hưởng đơn vị ngoài phạm vi |
| Effective moment | Thời điểm import và điều kiện nghiệp vụ | Phân biệt ngày kỹ thuật với ngày hiệu lực nghiệp vụ |
| Dependent master | G/L extension, material/valuation class, tax/pricing condition | Đảm bảo dữ liệu tiên quyết |
| Open-document population | PO, GR, invoice, sales order, order, interface còn mở | Xác định nghĩa vụ xử lý chuyển tiếp |
| Accounting/reporting impact | G/L, balance, GR/IR, tax, CO, report | Tránh “đúng nghiệp vụ nhưng sai sổ” |
| Test & reconciliation | Test ID, expected posting, report baseline | Bằng chứng trước khi triển khai |
| Approval | Process owner, FI controller, IT change board | Đảm bảo thẩm quyền |
| Cutover & rollback | Freeze, import order, verify, restore plan | Kiểm soát thời điểm chuyển |

**Không sử dụng duy nhất bảng transport làm hồ sơ tác động.** Một transport thường ghi được object kỹ thuật, nhưng **không chứng minh** ai đang có PO mở, hệ thống khác có dữ liệu chờ, hoặc người dùng nào cần dùng tài khoản mới.

## 5. Những điểm cấu hình liên phân hệ có nguy cơ cao

| Thay đổi | Phân hệ và phụ thuộc | Tác động cần kiểm đối với chứng từ mở |
|---|---|---|
| **Automatic account determination MM** (ví dụ OBYC) | MM/FI, chart, valuation grouping, transaction key, G/L master | GR/GI, invoice/GR-IR, return, reversal; đổi G/L ở bước tiếp theo |
| **Revenue account determination SD** (ví dụ VKOA) | SD/FI, sales area, condition/account key, master account assignment | Billing chưa chuyển FI, credit memo, invoice adjustment, revenue/margin report |
| **Tax code/tax account** (ví dụ FTXP/OB40 trong phạm vi phù hợp) | FI/MM/SD, tax procedure, country, tax date, condition | Invoice đang nhập, order pricing, tax report và tax G/L |
| **Pricing/tolerance** | MM purchasing, SD pricing, invoice verification | PO/SO được tạo theo điều kiện cũ, follow-on có thể tính lại hoặc kiểm tolerance mới |
| **Posting period** | FI/MM, fiscal year variant, account type, quyền | Chứng từ đang chờ post/reversal, kỳ cũ và mới |
| **Movement type / stock determination** | MM/WM/EWM, plant/SLoc, valuation, stock type | Reservation, goods movement, warehouse integration và tài khoản liên quan |
| **Cost center/order/account assignment** | FI/CO, production order, project, settlement rule | PO có account assignment, GI cho sản xuất, allocation/settlement và báo cáo CO |
| **BOM/routing/work center/production version** | PP/MM/CO, effective date, lot size, costing | Production order đã tạo có snapshot khác master hiện tại |
| **Customer/vendor/BP determination** | SD/MM/FI, partner functions, credit/approval, tax | Open SO/PO, billing, invoice, payment, interfaces |
| **Interface mappings** | EWM, tax engine, middleware, external procurement | Payload đang chờ, retry, duplicate business key, thay đổi format/key |

Các transaction code chỉ là **điểm tham khảo** khi hệ thống hỗ trợ. SAP S/4HANA có thể dùng ứng dụng Fiori, SSCUI hoặc đường cấu hình khác theo edition. **Không mở trực tiếp sản xuất để sửa** chỉ vì thấy đúng tên transaction.

## 6. Ví dụ định lượng: đổi tài khoản GR/IR khi PO đang xử lý dở

### 6.1. Giả định của ca học tập

Doanh nghiệp có company code **C100**, local currency **VND**, plant **P100**, storage location **RM01**, purchasing organization **P001**. Một PO cho vật tư **RM-100** với dữ liệu:

| Trường | Giá trị |
|---|---|
| PO | **4500007001**, item **00010** |
| Lượng đặt | **80 EA** |
| Đơn giá thỏa thuận | **200.000 VND/EA** |
| Giá trị PO | **16.000.000 VND** |
| GR 1 đã post | **30 EA**, giá trị **6.000.000 VND** |
| Invoice đã post trước cutover | **20 EA**, giá trị **4.000.000 VND** |
| Lượng đã GR nhưng chưa invoiced | **10 EA**, giá trị **2.000.000 VND** |
| Lượng PO chưa nhận | **50 EA**, giá trị theo đơn giá PO **10.000.000 VND** |
| GR/IR account hiện tại | **219100**, mã giả định |
| GR/IR account mục tiêu | **219200**, mã giả định |

Giả định **không có thuế, chiết khấu, phụ phí, trả hàng, chênh lệch giá, foreign currency, invoice blocking hay số lượng ngoài phạm vi**. Để minh họa bút toán, trị giá GR và invoice được giả định đúng 200.000 VND/EA và hạch toán hàng tồn kho có giá trị theo quy trình phù hợp. **Không khẳng định mọi vật tư và price control SAP đều cho bút toán giống ví dụ.**

### 6.2. Tính trạng thái trước cutover

\[
\begin{aligned}
\text{PO value} &=80\times200.000=16.000.000\ \mathrm{VND}\\
\text{GR posted} &=30\times200.000=6.000.000\ \mathrm{VND}\\
\text{Invoice posted} &=20\times200.000=4.000.000\ \mathrm{VND}\\
\text{Uninvoiced GR} &=(30-20)\times200.000=2.000.000\ \mathrm{VND}\\
\text{Open PO receipt} &=(80-30)=50\ \mathrm{EA}.
\end{aligned}
\]

Bút toán minh họa (dấu Nợ/Có theo kế toán thông thường):

~~~text
GR 30 EA:
  Nợ Inventory                   6.000.000
      Có GR/IR 219100            6.000.000

Invoice 20 EA:
  Nợ GR/IR 219100                4.000.000
      Có Vendor/AP               4.000.000

Số dư GR/IR 219100 trước cutover: Có 2.000.000 VND
Lượng PO đã nhận nhưng chưa có invoice: 10 EA
~~~

**Không coi invoice 20 EA là thanh toán 20 EA:** invoice ghi công nợ nhà cung cấp; payment và clearing AP là bước khác. Trong thực tế, đối chiếu GR/IR theo PO item và cơ chế clearing tương ứng quan trọng hơn chỉ nhìn một G/L tổng.

### 6.3. Thay đổi dự kiến và rủi ro khi nghiệp vụ đang mở

Change request đề xuất chuyển xác định GR/IR từ **219100 → 219200** cho những posting mới dùng đúng key cấu hình. Chìa khóa kỹ thuật có thể dựa trên account determination liên quan **transaction/event key WRX**, chart/valuation grouping và các điều kiện áp dụng của hệ thống.

**Tình huống giả lập phải kiểm thử, không phải khẳng định hành vi mọi SAP release:** nếu invoice phần còn lại **10 EA** được post **sau cutover** và quá trình xác định tài khoản dùng **219200**:

~~~text
Invoice thêm 10 EA sau cutover:
  Nợ GR/IR 219200                2.000.000
      Có Vendor/AP               2.000.000

Số dư riêng từng tài khoản:
  GR/IR 219100: Có 2.000.000
  GR/IR 219200: Nợ 2.000.000
  Tổng số học hai tài khoản: 0
~~~

**Kết luận:** dù tổng số học ở hai G/L bằng 0, **mỗi tài khoản vẫn còn số dư 2.000.000 VND theo hai chiều ngược nhau** trong giả định. Quy trình GR/IR clearing, aging, báo cáo và kiểm toán **có thể không được phép đối trừ tùy tiện** hai tài khoản với nhau.

Nếu invoice này thực tế vẫn dùng tài khoản 219100 do cơ chế tham chiếu chứng từ nguồn hoặc logic riêng, rủi ro nêu trên **không xảy ra theo đúng mẫu**; do đó phải lập **test thật trên cấu hình QAS** và xem FI lines. Đó là lý do không suy tác động chỉ từ việc đổi một giá trị trong OBYC.

### 6.4. Phân biệt phần còn mở của cùng PO

| Thành phần | Lượng | Giá trị minh họa | Phụ thuộc cutover |
|---|---:|---:|---|
| GR đã post, invoice đã post | 20 EA | 4.000.000 | Lịch sử ở G/L cũ; không tự chuyển thành G/L mới |
| GR đã post, invoice chưa post | 10 EA | 2.000.000 | **Cần xử lý chuyển tiếp/đối soát đặc biệt** |
| PO chưa GR | 50 EA | 10.000.000 | Future GR và invoice có thể dùng config mới; test cả hai bước |
| **Tổng PO** | **80 EA** | **16.000.000** | Không phải 80 EA đều đang tồn kho |

Điểm khác nhau quan trọng:

- **Open PO receipt 50 EA** là phần chưa nhận hàng.
- **Uninvoiced GR 10 EA** là phần đã nhận nhưng chưa có invoice đối ứng theo ví dụ.
- Tổng **60 EA chưa invoice** (10 đã GR + 50 chưa GR) là một góc nhìn khác, **không đồng nghĩa 60 EA open receipt**.
- Đối chiếu FI GR/IR 2 triệu trước cutover xuất phát từ **10 EA đã GR chưa invoice**, không phải từ 50 EA chưa nhận.

### 6.5. Quyết định chuyển tiếp có thể cân nhắc

| Phương án | Điều kiện xem xét | Rủi ro/cách kiểm |
|---|---|---|
| **Đóng hoặc xử lý dứt điểm các GR/IR mở trước cutover** | Thực tế đã đủ chứng từ, có phê duyệt và thời gian | Không tạo invoice giả; đối chiếu từng PO item và kỳ |
| **Hoãn đổi rule đến khi số mở giảm đủ mức được duyệt** | Có thể lùi thời điểm kinh doanh | Cần đánh giá lịch pháp nhân và yêu cầu báo cáo mới |
| **Thiết kế quy tắc chuyển tiếp theo chứng từ/đơn vị** | Hệ thống hỗ trợ và được FI/MM phê duyệt | Phải có test cho old/new flow, reversal, return, invoice partial |
| **Đối soát và tái phân loại kế toán có kiểm soát** | Finance quyết định phương án hợp lệ cho các số mở | Không dùng journal thủ công thiếu reference để che lỗi mapping |
| **Cutover có giai đoạn dual-reporting** | Báo cáo có thể trình bày bridge G/L cũ/mới rõ ràng | Kiểm số dư từng G/L, tổng, kỳ và dấu vết audit |

Không nên sửa trực tiếp FI tables hoặc “xóa” GR đã post. Mọi adjustment phải có **business reason, FI owner, document reference, kỳ, người phê duyệt và hậu kiểm**.

## 7. Ảnh hưởng đến cấu hình khác và dữ liệu chủ

### 7.1. G/L account mới phải thực sự sử dụng được

Trước khi đổi automatic determination, kiểm:

- **G/L 219200** có tồn tại và được mở rộng đúng company code/COA không?
- Account có loại và thuộc tính phù hợp cho GR/IR không; có bị block posting, thiếu field status hoặc yêu cầu account assignment trái quy trình không?
- Có phụ thuộc **open item management, account currency, tax settings** hay các quy tắc kiểm soát tài khoản được thiết kế không?
- Các báo cáo/clearing jobs vốn đọc 219100 đã được cập nhật hoặc có bridge không?
- Việc đổi có ảnh hưởng plant khác cùng khóa **valuation grouping** hoặc company code khác chung COA không?
- Quy trình **return, reversal, invoice correction, MR11/GR-IR maintenance khi phù hợp** có còn làm việc đúng?

**Đừng tạo hoặc sửa G/L 219200 chỉ vì kết quả một posting báo lỗi.** Phải xác nhận master yêu cầu và tác động cho những giao dịch khác cũng dùng tài khoản đó.

### 7.2. Thay đổi master không tự sửa chứng từ đã tạo

Một ví dụ PP: đổi **BOM/routing/work center** sau khi production order đã tạo. Chứng từ lệnh có thể đã sao chép component/operation/standard value từ master; cập nhật master không tự thay tất cả production order đang chạy. Cần xác định có quy trình **re-read PP master data** hợp lệ hay không, trạng thái lệnh, reservation, confirmation và chi phí kế hoạch/actual liên quan.

Một ví dụ SD: đổi **pricing condition** hoặc account assignment group. Sales order và billing document đã tạo có thể lưu điều kiện hoặc dữ liệu dẫn xuất ở thời điểm riêng; việc hệ thống có **reprice/redetermine** tại bước sau còn phụ thuộc config và loại nghiệp vụ. Không tự thay giá của sales order đã được khách hàng xác nhận chỉ vì condition record mới.

Một ví dụ MM: đổi **valuation class** có thể ảnh hưởng tài khoản các movement tương lai theo logic xác định; thay giá trị master không đồng nghĩa FI đã chuyển toàn bộ số dư tồn lịch sử sang tài khoản mới. Việc thay valuation class còn chịu điều kiện và giới hạn SAP; phải xác minh được phép trước khi đề xuất.

## 8. Ma trận phân tích phụ thuộc và mức độ rủi ro

Một biểu mẫu thực hành:

| ID | Phụ thuộc | Dữ liệu/đối tượng cần kiểm | Rủi ro nếu không xử lý | Owner | Bằng chứng |
|---|---|---|---|---|---|
| DEP-01 | Key xác định account | Chart, valuation grouping, WRX/related keys | Ảnh hưởng ngoài plant được dự kiến | FI/MM | Config snapshot old/new |
| DEP-02 | G/L master mới | 219200 theo company code | Posting lỗi hoặc sai thuộc tính tài khoản | FI | Master/account attributes |
| DEP-03 | Open GR/IR | 10 EA / 2 triệu VND từ PO 4500007001 | Credit/debit nằm trên hai tài khoản | AP/MM | PO history + FI line |
| DEP-04 | Open PO receipt | 50 EA / 10 triệu VND | Future GR/invoice không đồng nhất | MM | PO list, test new flow |
| DEP-05 | Reversal/return | Các GR, IR có thể đảo/trả lại | Reversal tạo lệch hoặc không tìm đúng đối ứng | MM/FI | Regression posting |
| DEP-06 | Reports/clearing | GR/IR aging, trial balance, month-end | Bỏ sót tài khoản cũ hoặc cộng trùng | Finance | Report baseline/after |
| DEP-07 | Interfaces | Invoices/warehouse messages đang chờ | Chạy lệch mốc và duplicate transaction | Integration | Queue log, business key |
| DEP-08 | Transport dependency | G/L master, customizing, roles | Import đúng nhưng run lỗi | Basis/Config | Import order, QAS results |

Có thể dùng điểm **1–5** cho *Likelihood* và *Impact* để ưu tiên; nếu tính **Risk score = Likelihood × Impact**, số điểm chỉ là **công cụ quản trị nội bộ**, không thay thế phê duyệt. Ví dụ DEP-03 có likelihood 4, impact 5 → **20/25**, ưu tiên xử lý trước khi cho go-live; điểm số phải dựa trên bằng chứng và thang đo của dự án, không gán tùy ý cho mọi hệ thống.

### 8.1. Cách xác định phạm vi chứng từ

Xác minh danh sách tối thiểu theo các lát cắt:

~~~text
Company code + Plant + Storage location (khi áp dụng)
+ Document type + Open/Closed/Partially processed status
+ Material / Account / Valuation keys
+ Original configuration key
+ Posting date / Fiscal period
+ Source document & follow-on document reference
+ Amount + Currency + Quantity + Base UoM
~~~

Phải tính **lượng và giá trị rủi ro** trên chứng từ đang mở, không chỉ đếm tổng số PO. Một PO 5 EA và một PO 50.000 EA không có trọng số như nhau. Với các chứng từ có ngoại tệ, so **transaction currency, local currency, ngày và tỷ giá** để không tạo chênh lệch giả.

## 9. Các công cụ SAP giúp xây bản đồ phụ thuộc

| Nhu cầu | Điểm tra cứu tham khảo | Điều cần lưu |
|---|---|---|
| Cấu hình hiện tại | SPRO/IMG, display customizing phù hợp; các ứng dụng SSCUI nếu có | IMG path, table/view key, old value, client, scope |
| Chứng cứ thay đổi | Transport record, change log khi được bật; table logging/SCU3 trong môi trường hỗ trợ | User, thời gian, old/new, transport number |
| MM automatic determination | OBYC và accounting document của goods movement | Chart, valuation grouping, key, G/L được dùng thật |
| G/L master | FS03/FS00 display hoặc ứng dụng Manage G/L Account tương ứng | Company-code extension, account control, posting blocks |
| PO và lịch sử GR/IR | ME23N, PO history, open PO report | PO/item, GR, reversals, IR, lượng/vị trí/currency |
| Material documents | MIGO display, MB51 hoặc ứng dụng Material Documents | Movement type, plant/SLoc, quantity, posting date, FI ref |
| Invoice verification | MIR4 và báo cáo invoice phù hợp | Invoice item, accounting document, tax, price, GR/IR |
| FI journal/open items | FB03, các ứng dụng Journal Entry/Open Items | G/L, company code, fiscal year, amounts, clearing status |
| SD open documents | VA03, VL03N, VF03 và document flow | Pricing, PGI, billing accounting status |
| PP open orders | CO03, COOIS và chi phí lệnh | BOM/routing snapshots, reservations, actual costs |
| Transport/move to production | STMS, Change Management/CTS theo quyền | Object, import status, thứ tự, system/client |
| Interface/queue | Application log, SMQ1/SMQ2 nếu dùng qRFC, monitor chuyên biệt | Message ID, trạng thái, retry policy, document ở đích |

Các transaction trên có thể không có hoặc được thay thế ở SAP S/4HANA Cloud. Ưu tiên **quyền chỉ đọc** khi lập impact analysis; không sử dụng giao dịch maintain, debug hay sửa trực tiếp trên production để khảo sát.

## 10. Thiết kế kiểm thử trước khi transport

### 10.1. Bốn nhóm ca kiểm bắt buộc

**A. Baseline theo rule cũ**

- Một GR và invoice khớp trước khi thay đổi để xác nhận FI posting đúng tài khoản **219100**.
- Số dư GR/IR đang mở **2.000.000 VND** của PO ví dụ và báo cáo aging khớp.
- Các đơn vị/plant ngoài phạm vi không bị ảnh hưởng.

**B. New transaction sau thay đổi**

- Tạo một PO/GR/invoice hợp lệ trong QAS sau khi đã chuẩn bị master/cấu hình mới.
- Kiểm account 219200, FI reference, account assignment, tax và kỳ.
- Kiểm một transaction cho đúng **key** và một transaction có key khác để chứng minh không ảnh hưởng ngoài phạm vi.

**C. Open/partial document xuyên cutover**

- Invoice phần 10 EA đã GR nhưng chưa invoiced.
- Goods receipt phần 50 EA chưa nhận; sau đó invoice tương ứng.
- Return/reversal của một chứng từ trước cutover.
- Invoice/credit memo hoặc price difference (nếu nghiệp vụ có) và GR/IR clearing.

**D. Downstream và hồi quy**

- Báo cáo GR/IR open items và aging theo cả G/L cũ/mới.
- Balance sheet/G/L reconciliation và Group Reporting mapping khi áp dụng.
- FI/CO posting hoặc SD/PP movement khác sử dụng cấu hình liên quan.
- Interface/queue nhận dữ liệu phát sinh trước cutover nhưng xử lý sau cutover.

### 10.2. Test matrix chi tiết

| Test ID | Trạng thái/tình huống | Kỳ vọng cần chứng minh |
|---|---|---|
| CFG-01 | Kiểm old/new configuration key | Chỉ đúng key được duyệt có giá trị mới |
| CFG-02 | Master G/L 219200 ở C100 | Sẵn sàng cho posting, đúng account control |
| CFG-03 | Plant khác cùng/khác valuation grouping | Phạm vi ảnh hưởng được giải thích bằng key thực |
| DOC-01 | New GR sau đổi | G/L, số lượng, giá trị, period đúng |
| DOC-02 | New invoice sau đổi | FI AP/GR-IR, currency/tax đúng |
| DOC-03 | Invoice cho GR cũ 10 EA | Xem thực tế dùng 219100 hay 219200, cách clearing |
| DOC-04 | PO cũ chưa GR 50 EA | Future GR→IR theo rule hợp lệ, không double count |
| DOC-05 | Reversal/return của chứng từ cũ | Không phát sinh sai tài khoản, không làm sai kỳ |
| DOC-06 | Invoice partial/credit memo | Số tiền, lượng và GR/IR theo PO item chính xác |
| INT-01 | Interface đang chờ và retry | Không tạo trùng chứng từ hoặc áp mapping sai |
| FIN-01 | GR/IR aging trước/sau | Số dư từng G/L và tổng giải thích được |
| FIN-02 | Balance sheet/Group Reporting | Mã G/L mới được đưa vào chỉ tiêu đúng |
| FIN-03 | Kỳ đóng và currency | Không ghi sai posting period hoặc currency type |
| REG-01 | Tác vụ MM/SD/PP liên quan khác | Không hồi quy account determination ngoài phạm vi |
| CUT-01 | Import transport, smoke test, sign-off | Chỉ go-live khi đủ bằng chứng và không còn blocker trọng yếu |
| CUT-02 | Rollback drill/sự cố sau import | Có phương án khôi phục config và quản lý posting đã sinh |

Với từng test lưu **trạng thái nguồn, điều kiện đầu vào, expected FI/MM/CO records, actual document number + fiscal year/company code, log và người duyệt**. Nếu một test chỉ cho message “saved” mà chưa có FI document trong nghiệp vụ cần FI, chưa thể coi là PASS.

## 11. Cutover: kiểm soát ranh giới trước và sau thay đổi

### 11.1. Trình tự tham khảo

~~~mermaid
flowchart TD
    A["Freeze scope, chốt owner và go/no-go criteria"] --> B["Chụp baseline: config, master, số mở, FI/MM/SD"]
    B --> C["Đối chiếu và xử lý open items theo phương án duyệt"]
    C --> D["Hoàn thành QAS regression và dependency transports"]
    D --> E{"Finance + Process Owner cho phép go-live?"}
    E -- "Không" --> F["Giữ cấu hình cũ, giải blocker, lên lịch lại"]
    E -- "Có" --> G["Tạm dừng giao dịch/queues theo cửa sổ được duyệt"]
    G --> H["Import cấu hình, xác nhận key và prerequisite"]
    H --> I["Smoke test: new GR/IR + chứng từ đang mở"]
    I --> J{"Posting và reconciliation đạt?"}
    J -- "Không" --> K["Kích hoạt incident và phương án rollback/correction có kiểm soát"]
    J -- "Có" --> L["Mở giao dịch, theo dõi và đối soát hậu cutover"]
~~~

### 11.2. Runbook theo mốc

| Mốc tham khảo | Việc thực hiện | Bằng chứng |
|---|---|---|
| **T−7 ngày** | Chốt scope, danh sách key, master prerequisite, transport dependency, owner | Change record + impact matrix |
| **T−3 ngày** | Chụp QAS regression, xử lý defect, thống nhất xử lý open GR/IR | Test results + sign-off Finance/MM |
| **T−1 ngày** | Baseline production read-only: config, chứng từ mở và số dư G/L | Snapshot có thời điểm, bộ lọc, currency |
| **T0 – trước import** | Freeze hoạt động phù hợp, kiểm queue/job và posting cut-off | Freeze acknowledgement, queue snapshot |
| **T0 – import** | Import theo thứ tự được duyệt; kiểm return code và key thật | Transport log + config readback |
| **T0 – smoke test** | Chạy giao dịch đại diện được phê duyệt, so accounting line/PO history | Document refs, test script |
| **T+1 ngày** | So GR/IR, tồn, invoice, FI, interfaces, old/new account bridge | Exception list + reconciliation |
| **T+7 ngày** | Đóng ngoại lệ, bàn giao BAU, ký nghiệm thu | Closure report + owner |

Các mốc chỉ là **mẫu**, không phải thời hạn bắt buộc. Freeze có thể cần khác nhau theo nhà máy, company code hoặc thời điểm close tài chính. Không chặn toàn bộ hoạt động sản xuất nếu dự án chỉ cần một phạm vi nhỏ; nhưng cũng không bỏ qua giao dịch có thể ghi số liệu qua ranh giới T0.

### 11.3. T0 có ba kiểu “ngày hiệu lực” khác nhau

1. **Transport import time:** cấu hình kỹ thuật mới được đưa vào hệ thống.
2. **Business cutover time:** thời điểm doanh nghiệp cho phép sử dụng quy tắc mới.
3. **Document effective/reference date:** có thể là posting date, pricing date, tax date hoặc hiệu lực condition record, tùy chức năng.

**Không mặc nhiên bằng nhau.** Một cấu hình không có trường valid-from không tự biết “chỉ áp dụng cho chứng từ từ ngày X” khi được import. Nếu cần phân biệt bằng ngày, phải xác minh chức năng hỗ trợ hiệu lực/điều kiện hoặc thiết kế chuyển tiếp khác. Dùng một posting date quá khứ để “bắt” hệ thống chọn rule cũ có thể không hợp lệ.

## 12. Go/no-go và rollback phải có tiêu chí định lượng

### 12.1. Ngưỡng quyết định tham khảo

| Điều kiện | Hướng quyết định |
|---|---|
| Chưa xác minh phạm vi company/plant bị ảnh hưởng | **NO-GO** |
| Có open GR/IR nhưng chưa có phương án xử lý và owner | **NO-GO** |
| G/L 219200 chưa được mở rộng hoặc posting test lỗi | **NO-GO** |
| Có test failed liên quan reversal hoặc posting kỳ đóng | **NO-GO** cho phạm vi chịu ảnh hưởng |
| Có chênh lệch không giải thích được ở một G/L trọng yếu | **NO-GO** hoặc hoãn sau khi đánh giá rủi ro |
| Transport imported nhưng báo cáo FI không xác nhận account đúng | Chưa đủ điều kiện **GO** |
| Test bắt buộc PASS, open items có phương án được duyệt, monitoring sẵn sàng | Có thể trình **GO** cho người phê duyệt |

Ngưỡng tiền, số chứng từ và mức trọng yếu cần được **Finance/Process Owner phê duyệt trước**. Không đổi ngưỡng sau khi thấy test thất bại chỉ để đạt trạng thái xanh.

### 12.2. Rollback khác reversal

- **Rollback cấu hình:** khôi phục quy tắc customizing về giá trị đã duyệt trước thay đổi, thông qua quy trình change/transport thích hợp.
- **Reversal nghiệp vụ:** đảo một chứng từ đã ghi sai theo quy trình hợp lệ và kỳ được phép, có liên kết chứng từ nguồn.
- **Reclassification/adjustment kế toán:** xử lý giá trị/tài khoản khi Finance phê duyệt, có hồ sơ kiểm toán.

Không có đảm bảo rằng **rollback một transport** sẽ tự đảo những FI documents đã được tạo trong thời gian cấu hình mới hoạt động. Nếu có chứng từ mới đã post vào G/L 219200, việc đưa config về 219100 **không tự chuyển số dư từ 219200 về 219100**. Kế hoạch rollback phải xác định **trạng thái và xử lý của giao dịch phát sinh từ T0 đến thời điểm quyết định rollback**.

**Tuyệt đối không tự sửa bảng FI/MM/SD/PP** để làm giống dữ liệu trước cutover. Với chứng từ cần correction, phải đi theo nghiệp vụ/reversal có được phép, kiểm tác động FI/CO, thời điểm posting, báo cáo và interface.

## 13. Cách đối chiếu số liệu trước/sau cutover

### 13.1. Bảng bridge theo tài khoản

Giả sử sau khi thay đổi, theo kịch bản giả lập ở mục 6 chỉ có invoice thêm 10 EA được post sang 219200 và chưa có giao dịch khác. Bảng bridge đơn giản:

| Chỉ tiêu | Trước cutover | Sau invoice 10 EA theo kịch bản | Biến động |
|---|---:|---:|---:|
| GR/IR 219100 (dấu Nợ dương, Có âm) | **−2.000.000** | **−2.000.000** | 0 |
| GR/IR 219200 | 0 | **+2.000.000** | +2.000.000 |
| Tổng hai G/L | **−2.000.000** | **0** | +2.000.000 |
| Uninvoiced GR quantity | **10 EA** | **0 EA** | −10 EA |
| Open PO quantity chưa GR | **50 EA** | **50 EA** | 0 |

**Nhận xét:** tổng GR/IR theo cả hai tài khoản đã bằng 0 khi invoiced quantity bắt kịp GR quantity. Nhưng **phân bố số dư từng tài khoản còn âm/dương**, là ngoại lệ clearing/reporting cần xử lý theo kế hoạch. Cũng phải nhớ đã ghi thêm công nợ **2.000.000 VND** ở invoice; đây không phải chênh lệch mất giá trị.

Nếu một báo cáo cuối kỳ **chỉ lọc 219100**, nó vẫn cho thấy khoản Có 2.000.000 VND và có thể làm người dùng tưởng invoice chưa có. Nếu báo cáo chỉ lọc **219200**, nó thấy Nợ 2.000.000 VND không có GR tương ứng. Do đó báo cáo hậu cutover phải xét **cả hai G/L** và truy theo PO/item.

### 13.2. Cầu nối lượng không thay thế cầu nối giá trị

Ngoài lượng GR/IR, cần kiểm:

~~~text
PO quantity 80 EA
  = Received quantity 30 EA
  + Open receipt quantity 50 EA

Received 30 EA
  = Invoiced received 30 EA
  + Uninvoiced received 0 EA (sau invoice bổ sung)

Accounting after hypothetical new-account invoice:
  GR/IR 219100 = credit 2.000.000 VND
  GR/IR 219200 = debit  2.000.000 VND
  Combined net = 0 VND, but account-level balances remain.
~~~

Nếu sau cutover có thêm return, reversal, receipt mới hoặc invoice khác, phải cập nhật bridge theo **từng chứng từ** và lưu posting period. Không dùng đúng các số 2 triệu/50 EA ở ví dụ như thể chúng là số production.

### 13.3. Thứ tự xử lý chênh lệch

1. **Khóa khóa đối chiếu:** company code, chart, valuation grouping, PO/item, G/L, currency, posting period.
2. **Đối chiếu lượng:** ordered, GR, reversal, invoiced, open.
3. **Đối chiếu tiền:** value theo PO/GR/IR, price difference, tax, currency và exchange differences khi có.
4. **Đối chiếu bút toán:** G/L 219100/219200, debit/credit, GR/IR clearing, AP, account assignment.
5. **Đối chiếu trạng thái:** có invoice blocked, missing accounting, queue chờ hay document reversal không?
6. **Giải trình bridge:** số nào còn chờ, số nào phải điều chỉnh, người phê duyệt và kỳ thực hiện.

Không kết luận **PASS** chỉ vì tổng GR/IR bằng 0 hoặc accounting document cân Nợ/Có. Một sự chuyển dịch sai tài khoản có thể bảo toàn tổng nhưng vẫn làm sai báo cáo và quy trình clearing.

## 14. Mẫu báo cáo phân tích tác động có thể sử dụng

~~~text
Change ID: CR-CFG-001
Title: Chuyển xác định GR/IR từ 219100 sang 219200
System / Client / Release: <điền theo môi trường>
Owner: FI/MM Functional + Finance Process Owner

1. Current configuration
   IMG/Rule: GR/IR transaction key theo thiết kế
   Exact key: <chart, valuation grouping, applicable fields>
   Old value: 219100
   New value: 219200
   Scope: Company C100, Plant P100 (chờ xác minh key thực)

2. Open transactions
   PO 4500007001 / 00010:
   Ordered 80 EA; GR 30 EA; invoiced 20 EA
   Open PO receipt 50 EA; GR not invoiced 10 EA
   Existing GR/IR 219100 credit 2,000,000 VND

3. Dependent objects
   G/L master 219200:
   Open PO/GR/IR:
   Reversal/credit memo:
   Period/currency:
   GR/IR clearing/reporting:
   Interfaces/queues:

4. Regression evidence
   Test IDs: CFG-01 .. CUT-02
   Before screenshot/source:
   After FI/material document:
   Open defect:

5. Cutover controls
   Freeze/start/stop time:
   Transport order / import evidence:
   Queue/job handling:
   Finance approval:
   Go/no-go decision:
   Rollback/forward-fix strategy:

6. Post-cutover
   New transaction FI account:
   Old open-item reconciliation:
   GR/IR report bridge old/new:
   User/Basis monitoring:
   Final owner and sign-off:
~~~

Không lưu mật khẩu, session token hoặc thông tin nhận dạng nhạy cảm trong file bằng chứng. Nếu cần đính kèm chứng từ thực, tuân thủ phân quyền và quy tắc dữ liệu của doanh nghiệp.

## 15. Bài tập thực hành và đáp án

Một doanh nghiệp có company code **C200**, plant **P200**, SLoc **RM02**. Dự án dự kiến đổi xác định tài khoản GR/IR từ **219300** sang **219400**. Các dữ kiện sau độc lập với ví dụ trước:

- PO **4500008002/00010** đặt **120 EA** nguyên vật liệu, đơn giá **150.000 VND/EA**.
- Đã nhận hàng **70 EA** qua goods receipt, không có return/reversal.
- Đã được invoice **50 EA** theo đúng đơn giá trên.
- Không có VAT, freight, chênh lệch giá, ngoại tệ, invoice blocking hoặc giao dịch khác trong ví dụ.
- Công ty chưa có phê duyệt xử lý phần GR/IR mở. Sau khi đổi rule, một invoice giả định cho **20 EA** đã nhận còn lại **có thể** được xác định sang G/L mới; đây là kịch bản phải kiểm thực tế, không phải hành vi SAP được khẳng định.

**Yêu cầu:**

1. Tính PO value, GR value, invoice value, open PO quantity và uninvoiced GR quantity.
2. Xác định số dư GR/IR 219300 trước cutover theo giả định G/L cũ ghi Nợ/Có phù hợp.
3. Nếu invoice 20 EA sau cutover dùng G/L 219400, số dư **từng G/L** sau posting và tổng là bao nhiêu?
4. Nêu **bốn đối tượng phụ thuộc** phải kiểm ngoài dòng customizing GR/IR.
5. Đề xuất **ba test case** bắt buộc để chứng minh thay đổi không phá các chứng từ mở.
6. Finance chưa duyệt phương án xử lý số dư mở nhưng transport đã thử thành công trên QAS. Có được kết luận GO production không? Vì sao?

<details>
<summary>Đáp án tự đối chiếu</summary>

**1. Tính lượng và giá trị:**

\[
\begin{aligned}
\text{PO value} &=120\times150.000=18.000.000\ \mathrm{VND}\\
\text{GR value} &=70\times150.000=10.500.000\ \mathrm{VND}\\
\text{Invoice value} &=50\times150.000=7.500.000\ \mathrm{VND}\\
\text{Open receipt} &=120-70=50\ \mathrm{EA}\\
\text{Uninvoiced GR} &=70-50=20\ \mathrm{EA}.
\end{aligned}
\]

**2. Số dư cũ:** GR/IR 219300 đã Có **10.500.000**, đã Nợ **7.500.000** → còn **Có 3.000.000 VND** tương ứng 20 EA đã nhận chưa invoice.

**3. Sau invoice 20 EA theo giả định dùng account mới:** invoice này Nợ GR/IR 219400 **3.000.000 VND** và Có AP tương ứng. G/L **219300 còn Có 3.000.000 VND**, G/L **219400 có Nợ 3.000.000 VND**, tổng số học hai G/L là **0 VND**. Rủi ro là số dư từng tài khoản không được clearing/report đúng mặc dù tổng bằng 0.

**4. Bốn đối tượng phụ thuộc:** (i) company/chart/valuation grouping và các plant dùng chung account key, (ii) G/L master 219400 cùng quyền và account control, (iii) PO 4500008002 lịch sử GR/invoice và chứng từ còn mở, (iv) quy trình GR/IR clearing/report và FI postings; có thể bổ sung reversal, jobs, interfaces và Group Reporting.

**5. Ba test cần có:** (i) Invoice cho GR cũ còn 20 EA, kiểm FI line và clearing, (ii) GR phần PO chưa nhận 50 EA rồi invoice tương ứng, kiểm G/L mới và số lượng, (iii) reversal/return/credit memo liên quan chứng từ trước cutover, bảo toàn FI và kỳ. Ngoài ra kiểm report old/new accounts.

**6. Không được kết luận GO.** Transport technical success không chứng minh giải quyết open GR/IR. Cần phương án chuyển tiếp được Finance/MM phê duyệt, test thật trên QAS và đối soát tài khoản sau xử lý; nếu còn blocker quan trọng phải hoãn hoặc quyết định theo cơ chế change governance.

</details>

## 16. Checklist nghiệm thu phân tích phụ thuộc

| Kiểm soát | Điều kiện PASS | Bằng chứng |
|---|---|---|
| Exact config key | Ghi rõ client/chart/company/valuation/transaction key phù hợp | Config old/new, transport scope |
| Phạm vi tổ chức | Không bỏ sót plant/company dùng chung key | Assignment/config map |
| Master prerequisite | G/L, valuation/material, BP, tax/pricing và role phù hợp | Master/config display |
| Open-document inventory | Có danh sách trạng thái và số lượng/giá trị đang mở | Open PO, GR/IR, SD/PP reports |
| Historical vs future | Tách document đã post và giao dịch phát sinh sau cutover | Document flow, posting dates |
| Mid-process behavior | Có test invoice/GR/return/reversal qua ranh giới | Regression results |
| FI/CO accounting | G/L, AP/AR, stock, tax/CO, currency/kỳ được giải thích | Accounting documents/bridges |
| Interface dependency | Queue, payload, mapping, retry policy được kiểm | Monitoring logs |
| Reporting impact | G/L cũ/mới và chỉ tiêu báo cáo đủ scope | FI, GR/IR, Group Reporting checks |
| Test coverage | Positive, negative, partial/open, reversal đủ cho rủi ro | Test ID, expected vs actual |
| Transport readiness | Object order, prerequisite và import strategy được duyệt | CTS/STMS evidence |
| Business approval | Finance/Process Owner/IT change authority đã ký | Decision record và go/no-go |
| Rollback/forward fix | Có quy trình cho config lẫn giao dịch đã post sau T0 | Incident runbook, correction plan |
| Post-cutover reconciliation | Số dư và lượng sau thay đổi giải thích được từng account | T+1/T+7 bridge + exceptions |

## 17. Ghi nhớ và tài liệu tham khảo

**Trước khi sửa cấu hình đã được giao dịch sử dụng, hãy hỏi “điều gì còn đang phụ thuộc vào quy tắc cũ?”**. Đừng chỉ nhìn transport hoặc chứng từ mới. Cần phân tích **khóa tổ chức, master data, chứng từ lịch sử, chứng từ còn mở, tài khoản FI/CO, tích hợp và báo cáo**, rồi chứng minh kịch bản chuyển tiếp bằng test có số liệu. Một thay đổi đúng về mặt customizing có thể gây sai đối soát nếu follow-on document được hạch toán theo quy tắc khác tài liệu nguồn.

Tra cứu **SAP Help Portal** (https://help.sap.com) theo release của doanh nghiệp với các chủ đề: *Configuration and Customizing*, *Automatic Account Determination in MM*, *GR/IR Clearing Account and Invoice Verification*, *Purchase Order History*, *Goods Movements and Reversals*, *Account Determination in Sales and Distribution*, *Production Order Master Data*, *Change and Transport System*, *Posting Periods* và *Integration Monitoring*. Thực hiện kiểm thử trên môi trường phù hợp và tuân thủ quy trình change management, cutover, nghiệp vụ kế toán và phê duyệt của đơn vị; ví dụ học tập không thay cho bằng chứng vận hành.
