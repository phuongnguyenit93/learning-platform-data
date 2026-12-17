# Phân định SAC Planning với IBP và thiết lập phiên bản actual, budget, forecast cùng quyền nhập kế hoạch

## 1. Mục tiêu và bối cảnh nghiệp vụ

Trong **SAP Functional**, một doanh nghiệp có thể dùng **SAP Analytics Cloud (SAC) Planning** để lập ngân sách, dự báo tài chính và phân tích *Actual vs Budget vs Forecast*, đồng thời dùng **SAP Integrated Business Planning for Supply Chain (SAP IBP)** để lập kế hoạch nhu cầu, nguồn cung, tồn kho và phối hợp Sales & Operations Planning (S&OP). Cả hai có chữ *planning*, nhưng **không có cùng đối tượng nghiệp vụ, mô hình dữ liệu, phiên bản hay cơ chế phân quyền**.

Ví dụ, IBP đưa ra dự báo tiêu thụ **2.600 EA** trong tháng, còn SAC sử dụng thông tin này cùng giá dự kiến **50.000 VND/EA** để lập forecast doanh thu **130 triệu VND**. Doanh thu kế hoạch ở SAC **không tự động** trở thành một phiên bản ở IBP, và kế hoạch sản lượng IBP **không đồng nghĩa** một bút toán FI đã được ghi nhận. Luồng chuyển dữ liệu phải có chủ sở hữu, quy tắc quy đổi, thời điểm chốt và trạng thái phê duyệt.

Bài thuộc chương **Phân tích và kế hoạch** của dịch vụ SAP_FUNCTIONAL: cấu hình và kiểm chứng nghiệp vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Bài tập trung vào **phân định SAC Planning với IBP** và **thiết lập các phiên bản Actual, Budget, Forecast cùng quyền nhập kế hoạch**.

Sau bài học, người học có thể:

1. Chọn đúng hệ thống chịu trách nhiệm cho **KPI tài chính** và **key figure chuỗi cung ứng**, thay vì lưu hai kế hoạch không nhất quán.
2. Phân biệt **SAC public/private version và category Actual/Budget/Forecast** với **IBP base version, planning version và scenario**.
3. Thiết kế quy trình **nạp Actual, khóa Budget sau duyệt, mở Forecast cho đúng phạm vi kỳ/đơn vị**, không cho phép nhập trái quyền.
4. Áp dụng nhất quán **role/model permission, Data Access Control (DAC), data locking, version permission, validation rules và workflow** trong SAC.
5. Thiết kế ranh giới truy xuất và quyền chỉnh **key figure/version/scenario** bên IBP, cùng dữ liệu tích hợp sang SAC.
6. Kiểm chứng các tình huống thay đổi dữ liệu, publish, locking, nguồn dữ liệu và số liệu Actual–Budget–Forecast bằng ví dụ số và UAT.

**Lưu ý về phiên bản:** SAP cập nhật SAC và IBP theo các chu kỳ khác nhau. Tên ứng dụng, khả năng theo mô hình cổ điển hoặc mô hình mới, quyền trên từng đối tượng và chi tiết UI thay đổi theo release, gói chức năng, license và cấu hình. Bài mô tả **nguyên tắc nghiệp vụ và kiểm soát**; khi triển khai, xác minh lại bằng tài liệu của đúng tenant/release.

## 2. SAC Planning và IBP: ranh giới rõ ràng

| Tiêu chí | **SAC Planning** | **SAP IBP** |
| --- | --- | --- |
| Trọng tâm | **Financial & enterprise planning**: ngân sách, dự báo doanh thu/chi phí, lợi nhuận, nhân sự, vốn, KPI điều hành | **Supply-chain planning**: demand, inventory, supply/response, S&OP và năng lực đáp ứng |
| Đơn vị kế hoạch điển hình | VND/USD, lợi nhuận, chi phí theo cost center, company code, account, business unit | EA, KG, ngày/tuần/tháng, product–location–customer, demand, capacity, projected stock |
| Mô hình chính | Planning-enabled model, dimensions, measures, version, time, data actions | Planning area, master data types/attributes, planning levels, **key figures**, planning operators |
| Phiên bản | **Actual**, **Budget**, **Forecast** như các members/categories của Version dimension; public/private/shared theo chức năng | **Base version**, planning versions và scenarios; version-specific key figures theo planning-area setup |
| Công cụ nhập/chỉnh | Planning stories/tables, planning actions, model, quyền phù hợp | IBP Excel add-in, Planner Workspaces/Fiori apps, job/operator tùy nghiệp vụ |
| Quyền dữ liệu | Role/model access, **dimension DAC**, version access, **data locking**, validation | Business roles/catalogs, restrictions theo planning area, key figure, version, scenario và app |
| Điểm kết nối ERP | Đọc/chuyển đổi dữ liệu FI/CO/SD/MM và nguồn khác; kết quả kế hoạch không tự là accounting posting | Nhận dữ liệu demand/supply/product/location từ ERP, đưa ra kết quả planning; không tự đồng nghĩa FI budget |
| Kết quả chính | Budget/Forecast P&L, cash flow, KPI, actual-versus-plan, phân tích chênh lệch | Forecast demand, supply plan, inventory target, đáp ứng, cảnh báo và scenario what-if |

**Không lấy chữ “version” để coi hai sản phẩm tương đương.** SAC version **BUDGET_2027_APPROVED** có thể là kế hoạch tài chính đã duyệt, còn IBP version **BASE** chứa số nhu cầu và nguồn cung điều hành. Hai phiên bản có thể liên hệ qua *mapping* do doanh nghiệp thiết kế nhưng **không tự có cùng ID, cấu trúc member, quyền, kỳ, đơn vị hoặc trạng thái phê duyệt**.

### 2.1. Khi nào nghiệp vụ thuộc SAC?

- CFO/FP&A lập **budget doanh thu, chi phí, EBITDA** theo tổ chức và năm tài chính.
- Cost center owners đề xuất chi phí năm sau, cùng vòng phê duyệt, comment và khóa dữ liệu.
- Tạo **rolling forecast** bằng Actual đã chốt các tháng qua và forecast của các tháng tương lai.
- So **Actual vs Budget vs Forecast** theo account, cost center, product group, customer segment, currency và kỳ.
- Phân quyền đội kinh doanh chỉ được nhập forecast của đơn vị phụ trách; Finance duyệt và đóng version.

### 2.2. Khi nào nghiệp vụ thuộc IBP?

- Demand planner dự báo số lượng sản phẩm theo **product, location, customer, week/month**.
- Supply planner lập phương án sản xuất, cung ứng, tồn kho và xử lý thiếu công suất.
- S&OP so **demand plan, unconstrained/constrained supply, projected inventory** qua nhiều kịch bản.
- Quản trị các **key figures** như forecast quantity, supply receipts, inventory và các giả định sản lượng.
- Điều phối **base operational plan**, phiên bản upside/downside hoặc scenario ngắn hạn theo phạm vi SAP IBP được cấu hình.

**Phân định theo metric và nguồn sự thật:** Quyết định “sản xuất được bao nhiêu EA tháng 3” là vấn đề supply planning; quyết định “doanh thu kỳ vọng tương ứng là bao nhiêu VND” là vấn đề tài chính/thương mại. Hai nhóm phải thống nhất giả định nhưng không được nhập thay nhau trực tiếp vào cùng một dữ liệu không có ownership.

## 3. Luồng dữ liệu giữa S/4HANA, SAC và IBP

~~~mermaid
flowchart TD
    ERP["SAP ERP / S/4HANA: FI, CO, SD, MM, PP"] --> ACT["Actuals tài chính và vận hành đã ghi nhận"]
    ERP --> SC["Đơn hàng, tồn, sản phẩm, nguồn cung, master data"]
    SC --> IBP["SAP IBP: demand/supply/inventory planning"]
    IBP --> KF["Approved key figures: volume, capacity, inventory projection"]
    ACT --> MAP["Data integration + mapping/cutoff/validation"]
    KF --> MAP
    MAP --> SAC["SAC Planning model"]
    SAC --> V1["ACTUAL: số đã chốt"]
    SAC --> V2["BUDGET: kế hoạch được phê duyệt"]
    SAC --> V3["FORECAST: Actual + phần tương lai"]
    V1 --> REP["Variance analysis và báo cáo quản trị"]
    V2 --> REP
    V3 --> REP
~~~

Đây là **kiến trúc logic**, không phải một giao diện tích hợp mặc định. Dữ liệu có thể đi qua kết nối trực tiếp, import, pipeline, dữ liệu trung gian hoặc giải pháp tích hợp mà hệ thống cho phép. Việc *live query*, *acquired data*, kết nối IBP và **write-back** phải được xác nhận theo sản phẩm, kết nối, mô hình SAC và phạm vi quyền; không suy luận mọi nguồn live đều cho phép người dùng ghi kế hoạch hoặc mọi forecast có thể đẩy ngược về ERP.

### 3.1. Danh mục giao tiếp tối thiểu

| Dòng dữ liệu | Owner / source of truth | Điểm mapping và kiểm chứng |
| --- | --- | --- |
| Actual revenue/expense | FI/CO hoặc nguồn tài chính đã được chốt | Company code → tổ chức SAC; G/L → account; document/posting period; currency |
| Actual units sold/produced | SD/MM/PP theo nghiệp vụ và cutoff | Material, plant, quantity/UoM; returns/cancellations; không coi order backlog là actual sale |
| Budget tài chính | Finance trên SAC theo quy trình | Version, account, org, fiscal year, approval state, currency |
| Demand/supply forecast | IBP planning area/key figure/version được xác nhận | Product–location/time, UoM, version/scenario, nguồn số đã approved |
| Giá dự kiến/chi phí đơn vị | Commercial/Finance hoặc dữ liệu được duyệt | Price assumptions, currency, FX date, tax treatment, cost drivers |
| Forecast tài chính | SAC, sau khi nhận volume và giả định khác | Amount = volume × approved price ± adjustments, mapping và khóa nguồn |
| Phân tích Actual/Budget/Forecast | SAC reporting/story | So đúng version, kỳ, chiều và currency; tránh cộng Actual vào forecast hai lần |

**Chặn lỗi từ đầu:** Tạo một bản **data contract** cho mỗi feed, gồm source system, planning area/model, key figure/measure, grain, UoM, currency, time zone/calendar, cutoff, version mapping, owner, expected volume, trạng thái load, quy tắc replacement/delta và xử lý duplicate. Một số forecast số lượng **2.600 EA** sẽ vô nghĩa trong SAC nếu không biết sản phẩm, thị trường, kỳ và giá/đơn vị.

## 4. Phiên bản trong SAC Planning và IBP không cùng mô hình

### 4.1. SAC: category khác version ID

Trong planning-enabled model của SAC, **Version dimension** có các category được sản phẩm hỗ trợ như **Actuals, Planning, Budget, Forecast, Rolling Forecast** (tên có thể khác theo giao diện/release). *Category* là phân loại logic, còn **version member** mang ID/name cụ thể trong model. Ví dụ:

| Version member ID minh họa | Category SAC | Mục đích | Trạng thái nghiệp vụ đề xuất |
| --- | --- | --- | --- |
| **ACTUAL** | Actuals | Số tài chính/thực tế đã phát sinh theo nguồn được công nhận | Chỉ đọc với người lập kế hoạch; import có kiểm soát |
| **BUDGET_2027_APPROVED** | Budget | Ngân sách năm 2027 được duyệt | Khóa sau phê duyệt |
| **BUDGET_2028_WORK** | Budget hoặc Planning theo thiết kế | Ngân sách đang xây dựng | Chỉ mở ở các cost center/kỳ được giao |
| **FCST_2027_03** | Forecast | Dự báo cập nhật tháng 03/2027 | Actual tháng đã chốt + dự kiến các tháng còn lại |
| **RF_2027_Q2** | Rolling Forecast | Dự báo cuốn chiếu theo horizon được quy định | Mở theo cửa sổ tháng/quý |

Các ID ở đây là **quy ước dự án**, không phải mã SAP bắt buộc. *Version category* **không thay thế cơ chế permission hay data locking**. Một version có tên “APPROVED” cũng không tự trở thành bất biến nếu quyền và locking cho phép chỉnh.

### 4.2. SAC: public, private và quá trình publish

- **Public version:** Dữ liệu dùng chung cho người có quyền thích hợp; khi chỉnh trực tiếp public version, SAC có thể tạo **bản nháp làm việc riêng trong Edit Mode** và chỉ cập nhật public sau khi **publish**.
- **Private version:** Cho người lập kế hoạch thử một phương án riêng mà chưa ảnh hưởng bản public; có thể chia sẻ theo tính năng hỗ trợ và quyền.
- **Publish/Publish As:** Chỉ được công bố dữ liệu vào public version hoặc tạo bản public mới nếu đáp ứng **role/model permissions, version access, DAC, data locks và validation rules**.
- **Xung đột cập nhật:** Nhiều planner cùng chỉnh vùng dữ liệu có thể xuất hiện conflict khi publish; phải kiểm tra cảnh báo và bản công bố cuối, không mặc định lưu bản nháp = đã phê duyệt.

**Điểm dễ nhầm:** Một người có thể tạo hoặc chỉnh private version cho phép giả lập một số member không có quyền write, nhưng **không có nghĩa được phép publish các thay đổi đó vào public version**. Các kiểm soát public được áp dụng tại publish. Vì vậy, UAT bắt buộc kiểm tra **số liệu đã publish thực sự**, không chỉ ảnh chụp ô nhập trong bản nháp.

### 4.3. IBP: base version, planning version và scenario

Trong IBP, **planning area** chứa các **key figures** theo mức chi tiết/quy tắc planning. **Base version** là kế hoạch hoạt động tham chiếu. Các **planning versions** khác có thể chứa bản sao toàn phần/một phần của dữ liệu version, chỉ bao gồm những key figures được cấu hình *version-specific*; các **baseline key figures** giữ theo base version. Các **scenarios** dùng để mô phỏng “what-if”, có thể lưu/chia sẻ/phát triển theo tính năng và quyền.

| Cơ chế IBP | Phân biệt | Không được đồng nhất với |
| --- | --- | --- |
| **Base version** | Kế hoạch hoạt động gốc, các key figures nền | SAC Actual |
| **Alternative version** | Phương án upside/downside hoặc các kế hoạch thay thế do admin cấu hình | SAC Budget hoặc Forecast member cùng ID |
| **Version-specific key figure** | Giá trị có thể khác giữa các IBP versions | Mọi key figure đều tự độc lập giữa versions |
| **Baseline key figure** | Lấy dữ liệu ở base version theo thiết kế | Bản sao được chỉnh riêng ở mọi version |
| **Scenario** | Bài toán mô phỏng với vòng đời riêng, có thể do planner tạo/chia sẻ | SAC public version đã phê duyệt hoặc private version đồng nghĩa kỹ thuật |

**Quan trọng:** Quyền truy cập IBP version/scenario và key figures được quản lý theo **business roles, catalogs và restrictions của IBP**, không kế thừa trực tiếp DAC của SAC. Việc copy/promote dữ liệu giữa versions hoặc scenarios phải là một tác vụ có quyền và bằng chứng, không phải hành động đồng bộ tự động sang SAC.

## 5. Thiết kế model và quy tắc dữ liệu cho Actual–Budget–Forecast

### 5.1. Chọn mức chi tiết và các dimensions

Một planning model tài chính điển hình có **Time, Version, Account, Organization/Cost Center/Profit Center, Product Group, Currency** (theo loại model/thiết kế), cùng các measures cho số tiền hoặc số lượng. Chỉ tạo những dimensions cần cho mục tiêu kế hoạch, tránh đưa mọi giao dịch FI vào một model lập ngân sách quá chi tiết. Nếu kế hoạch quản lý theo company code–cost center–account–month thì mỗi **giao điểm dữ liệu** có thể được định nghĩa như:

~~~text
(Version, Fiscal Month, Company Code, Cost Center, Account, Currency)
    -> Planned amount
~~~

Tại các mô hình có measure riêng, phải xác định **grain của mỗi measure**. Ví dụ doanh thu theo product group, còn chi phí thuê văn phòng theo cost center; không tự buộc cả hai vào tổ hợp chiều không có ý nghĩa. Cấu hình account sign/aggregation, currency conversion và hierarchy ảnh hưởng cách hiển thị Actual/Budget/Forecast.

| Đối tượng | Ví dụ | Quy tắc cần chốt |
| --- | --- | --- |
| **Time** | 2027-01 đến 2027-12 | Fiscal calendar, month/quarter/year, cutoff đóng kỳ |
| **Version** | ACTUAL, BUDGET_2027_APPROVED, FCST_2027_03 | Category, quyền, trạng thái duyệt, ngày chốt |
| **Organization** | CC_NORTH, CC_SOUTH | Owner nhập, hierarchy, nhóm công ty hoặc phân vùng |
| **Account** | REV_NET, COGS, OPEX | Nguồn FI/CO, sign, aggregation, account classification |
| **Product/Channel** nếu cần | SKU group, Sales Channel | Cấp được IBP/SD map nhất quán, tránh nhân số khi join |
| **Measure** | Amount, Quantity, Price | UoM, currency, tính cộng dồn và công thức |
| **Nguồn thực tế** | FI/CO/SD trong S/4HANA | Dòng nào là posted actual, kỳ nào, đã reversal chưa |

### 5.2. Actual phải có nguồn sự thật và cutoff

**Actual không phải số do planner tự nhập theo ý muốn**. Với financial actuals, lấy từ nguồn FI/CO đã được doanh nghiệp xác nhận; định nghĩa rõ **ledger, company code, fiscal period, posting status, local/group currency, account mapping, reversal, intercompany và cutoff**. Nếu actual quantity lấy từ SD/MM/PP, chọn rõ đơn hàng, PGI, billing, goods receipt hay production confirmation là chỉ tiêu đo; chúng không thay thế nhau.

Chỉ tải những kỳ đã đóng theo quy trình, hoặc ghi rõ kỳ mở là **preliminary actual**; không được nhập số tạm ở khu actual rồi gọi là actual đã chốt. Khi FI có late posting, phải có lịch **reload/delta**, bằng chứng reconciliation và tác động tới forecast đã xây dựng từ actual cũ.

### 5.3. Budget là baseline được duyệt, không phải vùng nhập vô hạn

Ví dụ sử dụng:

- **BUDGET_2028_WORK**: mở cho cost center owners ở giai đoạn thu thập, có vòng review.
- **BUDGET_2028_SUBMITTED**: snapshot đã gửi duyệt, dừng sửa khi review.
- **BUDGET_2028_APPROVED**: phiên bản chuẩn đối chiếu Actual, khóa theo cơ cấu tổ chức/kỳ được duyệt.

Đây là **quy ước phiên bản của dự án**. Có thể dùng workflow, calendar task, data locking và version management theo nhu cầu. **Đổi tên version thành APPROVED không tự áp đặt khóa kỹ thuật**; cần cấu hình quyền và trạng thái lock. Khi điều chỉnh ngân sách chính thức, dùng **revised budget hoặc approved adjustment có vết lịch sử**, không ghi đè âm thầm baseline ban đầu.

### 5.4. Forecast là ước tính được cập nhật theo chu kỳ

Ví dụ **FCST_2027_03** chốt tại tháng 3:

- Các tháng 1–2 đã đóng lấy từ **ACTUAL** theo quy tắc báo cáo.
- Tháng 3–12 chứa **ước tính được duyệt hoặc đang trình**, dựa trên demand/capacity/price/cost assumptions có nguồn.
- Khi bước sang kỳ mới, có thể tạo **FCST_2027_04** từ snapshot tháng 3, sau đó thay dữ liệu tháng 3 bằng Actual khi đã đóng.

Với rolling forecast, kỳ đã đóng thường **khóa**, kỳ tương lai mở theo owner. Forecast không tự là một phép cộng doanh thu theo mọi kịch bản; các nguồn như IBP có thể cung cấp quantity còn giá, FX, discounts, scrap, returns, mix hoặc cost drivers thuộc tính toán của model/SAC hoặc nguồn được duyệt. **Hạn chế double counting:** Nếu forecast version chứa đầy đủ Actual cho các tháng đã đóng, khi tính *estimate at completion* (EAC) không được cộng Actual một lần nữa.

## 6. Thiết lập các phiên bản trong SAC: quy trình mẫu

Các bước sau là quy trình **thiết kế và kiểm chứng**, không cố định vào đường dẫn UI của một release.

### Bước 1 — Tạo hoặc chọn planning-enabled model

Xác định model được phép planning; cấu hình Time, Version và các organization/account dimensions cần thiết. Kiểm tra đơn vị, fiscal hierarchy, account types và nguồn measures. Với model tạo mới, cần rà soát version Actuals có sẵn theo loại model: **không tạo trùng một Actuals member** nếu hệ thống đã cung cấp. Bổ sung các version members phù hợp **Budget/Forecast/Rolling Forecast** bằng version categories hệ thống hỗ trợ.

### Bước 2 — Định nghĩa chính sách phiên bản

Lập bảng thông số *version register*:

| Nội dung | ACTUAL | BUDGET_2027_APPROVED | FCST_2027_03 |
| --- | --- | --- | --- |
| Nguồn | FI/CO đã chốt | Kế hoạch năm được duyệt | Actual đã chốt + phần forecast |
| Category | Actuals | Budget | Forecast |
| Phạm vi thời gian | Các kỳ đã đóng | Năm tài chính 2027 | Tháng 1–12/2027, có cutoff |
| Owner nội dung | Accounting/Finance data steward | FP&A / Finance approver | Regional planners và FP&A |
| Quyền nhập của planner | Không | Không sau duyệt | Chỉ kỳ tương lai, đơn vị được giao |
| Thay đổi chính thức | Reload/correction có kiểm soát | Revised budget theo quy trình | Publish sau phê duyệt |
| Audit evidence | Job ID, đối chiếu FI | Approval/snapshot, lock state | Source assumptions, timestamp, publish log |

Nếu doanh nghiệp có ngân sách đang xây dựng, tách **WORK** và **APPROVED** thành hai members đúng chủ đích; không buộc người lập kế hoạch ghi trực tiếp vào version chuẩn đã khóa.

### Bước 3 — Nạp Actual và cân đối nguồn

Xây dựng mapping **G/L–account, company code/cost center–org, period, currency, document sign**. Chạy import/update theo cơ chế của model; so tổng số Actual với FI/CO theo **cùng ledger/kỳ/tài khoản/đơn vị tiền**. Lưu logs, số dòng trước/sau, lỗi mapping và trường hợp dữ liệu cũ bị thay thế. Nếu nguồn có nhật ký điều chỉnh cuối kỳ, phải bảo đảm reload là **idempotent** hoặc có chiến lược replace/delta đúng, không nhập chồng thành gấp đôi.

### Bước 4 — Tạo Budget và Forecast theo vùng dữ liệu

Thiết kế bản sao phiên bản phù hợp, **data action/copy step** hoặc nguồn input ban đầu, kèm phạm vi tổ chức và thời gian. Khi copy Budget vào Forecast làm điểm xuất phát, chỉ copy các tháng còn hoạch định nếu mục tiêu là giữ Actual đóng kỳ. Có thể dùng data action để tính amount theo đơn giá × khối lượng, nhưng phải kiểm soát source version và target version, nguồn/đích time, overwrite/append và default context.

### Bước 5 — Áp phân quyền và data locks trước khi cho nhập

Kết hợp **roles, model access, DAC, version access, time/org locks và validation** theo phần 7. Không dùng bộ lọc Story làm biện pháp duy nhất: người dùng có quyền ở model hoặc qua công cụ khác có thể truy cập những gì Story không hiện. Kiểm tra cả **người nhập**, **người duyệt**, **data integration service** và **admin** theo quyền thực tế.

### Bước 6 — Cấp giao diện nhập và workflow

Story/table nhập liệu phải hiển thị rõ **Version, Time, Cost Center, Account, Currency, source actual, budget comparison và status**. Có thể dùng comments/calendar workflow theo chức năng tenant. Tránh nhập trên tổng của hierarchy rồi kỳ vọng hệ thống tự phân bổ đúng nếu không có **spreading/disaggregation** được kiểm chứng. Với khóa/hạn chế, hiển thị và hướng dẫn lý do ô không được nhập thay vì cho người dùng sửa sai nơi.

### Bước 7 — Publish, duyệt và chốt phiên bản

Người nhập thực hiện thay đổi trong phạm vi được giao, xem lại số, sau đó publish phần dữ liệu hợp lệ; Finance kiểm tra số, điều kiện phê duyệt và **lock** những ô/kỳ/đơn vị đạt trạng thái duyệt. Nếu thay đổi bị chặn khi publish, phải xử lý cảnh báo, không coi việc nhấn Save là công bố thành công. Lưu **version snapshot, published totals, audit log, approver và timestamp**.

### Bước 8 — Kiểm tra báo cáo sau publish

Chọn đúng **ACTUAL, BUDGET_2027_APPROVED, FCST_2027_03**, cùng account/org/currency/time, đối chiếu giá trị với nguồn và công thức. Đảm bảo không có **private draft** bị hiểu nhầm là số public. Khi chạy data action, kiểm tra lại vùng được sửa và xem liệu quyền/lock có chặn các ô không hợp lệ.

## 7. Quyền nhập kế hoạch trong SAC: bốn lớp cần kết hợp

### 7.1. Vai trò và model permission

**Security role** xác định khả năng truy cập model, story và các thao tác như xem, duy trì dữ liệu hoặc quản trị theo quyền thực tế. **Model Data Privacy / role filters** có thể giới hạn mô hình và dữ liệu được đọc/ghi. Quyền **Full Data Access** hoặc quản trị đặc biệt có thể vượt qua một số hạn chế thông thường; vì thế phải test bằng **tài khoản người dùng thực**, không chỉ bằng admin.

### 7.2. Data Access Control (DAC) ở cấp dimension member

Khi bật DAC trên dimension như **Cost Center/Organization**, model có thể chỉ định **Read/Write** theo từng member cho người hoặc nhóm. Với **Version dimension**, DAC có thể điều khiển **Read, Write, Delete** theo version member. Quyền ghi chỉ được áp khi thỏa điều kiện quyền của model/role **và** những dimension restrictions cần thiết.

Ví dụ planner vùng Bắc có **Write: CC_NORTH**, **Read: CC_NORTH + CC_SOUTH (nếu chính sách cho phép)**, và **Write: FCST_2027_03** nhưng chỉ **Read: ACTUAL, BUDGET_2027_APPROVED**. Planner vẫn cần đúng model permissions và data locking để publish vào vùng cụ thể. Không suy rằng **Read của CC_SOUTH** cho phép sửa CC_SOUTH.

### 7.3. Data locking theo giai đoạn kế hoạch

**Data locking** giúp đặt trạng thái vùng dữ liệu kế hoạch theo dimensions và giai đoạn, ví dụ:

- **ACTUAL Jan–Feb:** khóa đối với planner; cập nhật actual thực hiện qua quy trình nguồn và quyền được chỉ định.
- **BUDGET_2027_APPROVED Jan–Dec:** khóa sau khi được duyệt.
- **FCST_2027_03 Jan–Feb:** khóa kỳ Actual đã chốt, tránh ghi đè.
- **FCST_2027_03 Mar–Dec, CC_NORTH:** mở cho các planner có quyền trong kỳ thu thập, rồi khóa theo từng nhóm khi approved.

Data locking không thay **quyền truy cập role/model**, không tự ngăn **xóa public version**; muốn bảo vệ việc xóa version cần kiểm soát quyền **Delete ở Version dimension** và các permission liên quan. Người có đặc quyền quản lý lock có thể xử lý trạng thái theo chức năng được cấp, vì vậy cần tách người nhập và người quản trị/duyệt.

### 7.4. Validation rules và vùng dữ liệu hợp lệ

**Validation rules** xác định các tổ hợp chiều được phép nhập, chẳng hạn **Account = REV_NET** chỉ hợp lệ với profit center thuộc phân hệ bán hàng và những product groups liên quan. Không dùng validation thay toàn bộ data security: một tổ hợp hợp lệ về mặt dữ liệu chưa có nghĩa mọi người được sửa. Quy tắc validation và cơ chế import có thể có phạm vi thực thi khác thao tác nhập trong Story, nên phải kiểm tra riêng **UI entry, data actions và các luồng import**.

### 7.5. Ma trận quyền minh họa

| Vai trò | Actual | Budget approved | Forecast vùng phụ trách, kỳ chưa chốt | Forecast vùng khác | Quản lý khóa / publish |
| --- | --- | --- | --- | --- | --- |
| **Regional planner North** | Read | Read | **Write**, publish trong phạm vi được cấp | Read hoặc không thấy theo chính sách | Không sửa khóa ngoài phạm vi |
| **Regional planner South** | Read | Read | **Write** chỉ CC_SOUTH | Read hoặc không thấy CC_NORTH | Không sửa khóa ngoài phạm vi |
| **FP&A approver** | Read | Read; sửa theo quy trình đặc biệt | Read/duyệt, có thể publish theo quyền | Read/duyệt | Chốt/mở kỳ theo trách nhiệm |
| **Actual data steward/service** | Import/update theo kiểm soát | Không sửa | Chỉ nạp tham số được phê duyệt nếu cần | Không tự nhập | Không tự duyệt ngân sách |
| **Executive viewer** | Read | Read | Read dữ liệu public được phép | Read nếu cấp quyền | Không Write/Publish/Delete |
| **Security/model admin** | Theo nhiệm vụ và audit | Theo nhiệm vụ và audit | Quản trị quyền, không thay người duyệt nghiệp vụ | Theo nhiệm vụ | Quản trị DAC/lock có vết kiểm soát |

Ma trận trên là **quy định mục tiêu**, không khẳng định SAC cung cấp mặc định một role tên “Regional planner North” hoặc tự giới hạn đúng các quyền đó. Cần thực thi bằng các cấu hình tương ứng, tách **quyền mở Story**, **quyền sửa bản nháp**, **quyền publish public** và **quyền xóa public version**.

## 8. Quyền và phiên bản bên IBP: kiểm soát độc lập với SAC

### 8.1. Planning area và key figure là tâm điểm

Ở IBP, kế hoạch được lưu theo **planning area**, master data attributes, planning levels, time profile và **key figures**. Một người có quyền xem planning area **không tự động có quyền sửa mọi key figure, mọi version hoặc mọi product–location**.

Ví dụ một planning area chứa:

| Key figure giả lập | Grain minh họa | Nguồn hoặc owner | Tính chất |
| --- | --- | --- | --- |
| **ACTUAL_SALES_QTY** | Product × Location × Month | Dữ liệu bán/đã giao từ ERP theo định nghĩa | Tham chiếu đã xảy ra, không mở nhập tự do |
| **DEMAND_FCST_QTY** | Product × Location × Month | Demand planner | Kế hoạch nhu cầu, có thể version-specific nếu đã cấu hình |
| **SUPPLY_RECEIPTS_QTY** | Product × Location × Week/Month | Supply planner/operator | Kế hoạch nguồn cung theo khả năng đáp ứng |
| **PROJECTED_STOCK_QTY** | Product × Location × Week/Month | Calculation/operator | Dữ liệu suy ra; có thể không được nhập trực tiếp |
| **SALES_PRICE_ASSUMPTION** nếu quản lý ở IBP | Product × Market × Month | Commercial/Finance | Chỉ là nguồn cho bridge nếu được duyệt |

Tên các key figures trong bảng **là mã ví dụ**, không phải tên kỹ thuật được mọi planning area IBP cung cấp. Những key figures thuộc baseline hoặc version-specific phải do quản trị IBP xác nhận. **Một version khác base không thể tự chứa thêm key figures không có trong planning area**, và chỉ các key figures được thiết lập version-specific mới có giá trị thay đổi độc lập giữa những versions liên quan.

### 8.2. Quyền theo nghiệp vụ và kịch bản

| Kiểm soát trong IBP | Cần xác minh |
| --- | --- |
| **Business role/catalog** | Người dùng có quyền truy cập app/Excel add-in, quản lý version/scenario, chạy job theo nhiệm vụ không? |
| **Planning area authorization** | Được xem/chỉnh planning area nào, trong phạm vi phiên bản và đối tượng nào? |
| **Key figure read/write** | Được ghi forecast quantity hay chỉ đọc actual/projected stock? |
| **Version-specific access** | Có nhìn được alternative version và các key figures của nó không? |
| **Planning scope / master data restrictions** | Chỉ sửa sản phẩm, location, khu vực được giao không? |
| **Scenario management** | Ai được tạo, chỉnh, chia sẻ, promote scenario và đẩy dữ liệu vào base/target version? |
| **Application job / operators** | Ai được chạy forecast/copy/version job có thể thay đổi lượng lớn dữ liệu? |
| **Order-based planning permissions** (nếu sử dụng) | Quyền xem/chỉnh dữ liệu order/stock có tách với quyền key figures không? |

IBP Excel add-in có khả năng chọn **Versions & Scenarios** theo cấu hình planning area. Quyền xem các phiên bản khác base có thể cần **business catalog liên quan đến version-specific key figures** cùng quyền read/write lên key figures; với order-based planning còn phải xét restrictions của dữ liệu order/stock theo chức năng release. Không áp dụng DAC của SAC như thể đó là một thiết lập an ninh IBP.

### 8.3. Quy tắc nhận key figure từ IBP sang SAC

Chỉ chuyển dữ liệu từ **đúng planning area, đúng phiên bản/scenario được duyệt, đúng key figure, time bucket, UoM và organizational mapping**. Ví dụ một scenario upside trong IBP làm demand tăng từ 2.600 lên 2.800 EA **không tự được ghi đè** forecast SAC chính thức. Quy trình phải xác định ai duyệt, khi nào scenario được promote/copy sang version phù hợp hoặc được xuất dưới nhãn scenario riêng, rồi ai quyết định tác động vào financial forecast.

Nếu IBP có **hai key figures demand forecast và constrained supply** khác nhau, Financial Planning phải xác định chỉ tiêu nào được dùng để dự báo **sales/revenue** và cái nào phục vụ **capacity/inventory**. Dùng supply receipts làm doanh thu không có căn cứ chỉ vì cả hai cùng đơn vị EA.

## 9. Ví dụ xuyên hệ thống: Actual + Budget + Forecast

### 9.1. Dữ liệu giả lập và ranh giới quyền

Một doanh nghiệp xây dựng forecast doanh thu cho **cost center/đơn vị quản trị CC_NORTH**, kỳ **Q1/2027**, account **REV_NET**, currency **VND**. Để đơn giản, mọi amount được trình bày bằng **triệu VND**, không có thuế GTGT, hàng trả lại, discount, chênh lệch tỷ giá hoặc điều chỉnh hợp nhất. Bộ số liệu độc lập với dữ liệu hệ thống thực:

- SAC **BUDGET_2027_APPROVED** có tháng 1 = **100**, tháng 2 = **110**, tháng 3 = **120** triệu VND.
- FI/CO hoặc nguồn doanh thu đã xác nhận cho SAC **ACTUAL**: tháng 1 = **95**, tháng 2 = **125** triệu VND; tháng 3 **chưa đóng và chưa có Actual được công bố**.
- Ở IBP, demand forecast **đã được phê duyệt cho tháng 3** trong planning area/version chọn đúng là **2.600 EA** của nhóm hàng thuộc CC_NORTH.
- Giá bán thuần giả định **50.000 VND/EA**, do Commercial/Finance duyệt; quy tắc bridge đã xác định đúng product/location/market/time.
- SAC **FCST_2027_03** được cấu hình dùng **Actual cho tháng 1–2**, tính dự báo **tháng 3** từ quantity × price và chỉ cho planner có quyền cập nhật tháng 3.

### 9.2. Tính số theo từng version

| Tháng | Actual (triệu VND) | Budget approved (triệu VND) | Forecast FCST_2027_03 (triệu VND) | Cách xác định forecast |
| --- | ---: | ---: | ---: | --- |
| **Jan/2027** | 95 | 100 | **95** | Lấy Actual đã đóng |
| **Feb/2027** | 125 | 110 | **125** | Lấy Actual đã đóng |
| **Mar/2027** | Chưa công bố | 120 | **130** | 2.600 EA × 50.000 VND = 130.000.000 VND |
| **Q1/2027** | 220 mới là YTD, không phải Q1 đủ kỳ | **330** | **350** | 95 + 125 + 130 |

**Đối chiếu có ý nghĩa:**

- **Actual YTD Jan–Feb = 95 + 125 = 220 triệu VND**.
- **Budget YTD Jan–Feb = 100 + 110 = 210 triệu VND**; chênh doanh thu Actual – Budget YTD **+10 triệu VND**.
- **Forecast full Q1 = 95 + 125 + 130 = 350 triệu VND**.
- **Budget full Q1 = 330 triệu VND**, nên **Forecast – Budget = +20 triệu VND**, tương đương **20/330 × 100 ≈ +6,06%** (giả sử doanh thu tăng là thuận lợi).
- Phần đóng góp vào chênh full quarter: Jan **−5**, Feb **+15**, Mar **+10** triệu VND; tổng **+20 triệu VND**.

**Tránh lỗi cộng đôi:** Forecast full Q1 đã chứa Actual Jan–Feb, nên **không tính 220 + 350 = 570 triệu VND**. **Actual Q1** chưa có vì tháng 3 chưa đóng; không coi 220 triệu VND là Actual cả quý, cũng không thay tháng 3 bằng **0** nếu dữ liệu thực tế đang là *chưa có*.

### 9.3. Vì sao IBP volume 2.600 EA chưa phải doanh thu 130 triệu?

Giá trị **130 triệu VND** chỉ hợp lệ trong bài vì có thêm **giá bán thuần 50.000 VND/EA** và giả định mọi đơn vị dự báo đều sẽ bán, không đổi mix, không chiết khấu, thuế hoặc trả hàng. Trên dự án thật, cần đối chiếu **demand vs shipment vs sales revenue**, conversion UoM, product/market mapping, business calendar, transfer pricing, exchange rates và price assumptions. Số volume IBP **không tạo bút toán doanh thu FI**. Actual revenue phải đến từ nguồn ghi nhận thực tế theo chuẩn mực và quy trình kế toán.

### 9.4. Phân quyền trong tình huống

| Người dùng | Thao tác | Kết quả phải đạt |
| --- | --- | --- |
| Planner CC_NORTH | Nhập **135** thay cho forecast Mar **130** ở private/edit draft | Có thể mô phỏng nếu đủ quyền; chỉ public đổi sau publish hợp lệ và kiểm soát phê duyệt |
| Planner CC_NORTH | Sửa forecast Jan từ **95 → 98** | **Không được publish** thay đổi vào vùng đã khóa Jan |
| Planner CC_NORTH | Sửa Budget Approved Mar từ **120 → 130** | **Không được publish** vào ngân sách đã khóa |
| Planner CC_NORTH | Sửa forecast của CC_SOUTH | **Không được publish** nếu không có write authorization |
| Executive viewer | Mở Story và nhập trực tiếp | Không có quyền write/publish |
| Finance approver | Duyệt lại Mar và publish/lock theo quyền | Thay đổi chính thức có version, số liệu, user/time và chứng cứ phê duyệt |

Nếu planner đổi Mar từ 130 thành 135 và **được duyệt/publish thành công**, forecast Q1 trở thành **355 triệu VND** và Forecast – Budget là **+25 triệu VND**. Đây là một scenario tính toán **sau điều chỉnh hợp lệ**, không đồng nghĩa hệ thống tự thay forecast mà không có vòng duyệt.

### 9.5. What-if bên IBP không được tự đổi forecast SAC

IBP có thể mô phỏng **downside 2.400 EA**, suy ra **120 triệu VND** ở cùng mức giá. Nếu chỉ dùng downside làm phân tích, Forecast chính thức ở SAC vẫn là **130 triệu VND tháng 3**. Khi phương án downside được chấp thuận để thay forecast, đội tích hợp mới cập nhật phiên bản/nguồn với mapping đúng; khi đó Q1 EAC sẽ là **95 + 125 + 120 = 340 triệu VND**, tức cao hơn budget Q1 **10 triệu VND**. Luôn lưu **scenario ID, approval ID, hiệu lực và ngày chuyển dữ liệu**, tránh cập nhật âm thầm.

## 10. Đối chiếu dữ liệu và bảo vệ forecast khi đóng kỳ

### 10.1. Quy trình rolling forecast từng tháng

~~~mermaid
flowchart TD
    A["FI/CO: đóng và xác nhận Actual tháng M"] --> B["Nạp hoặc cập nhật ACTUAL tháng M"]
    B --> C["Đối chiếu tổng với nguồn và nhật ký tải"]
    C --> D{"Actual đã xác nhận?"}
    D -->|"Chưa"| E["Sửa nguồn/mapping, không khóa sai"]
    E --> C
    D -->|"Rồi"| F["Khóa Actual & tháng M trong forecast phù hợp"]
    F --> G["Tạo/cập nhật forecast cycle M+1"]
    G --> H["Nhận assumptions IBP, Commercial, Finance đã duyệt"]
    H --> I["Cho planner nhập vùng/tháng tương lai được cấp"]
    I --> J["Review, validate, publish public version"]
    J --> K["Duyệt, khóa kỳ, lưu snapshot và phân tích variance"]
~~~

Nếu Actual được restate sau khi forecast đã khóa, xử lý theo **quy trình điều chỉnh chính thức**: xác định ảnh hưởng, unlock bởi người có quyền, cập nhật actual, chạy lại công thức đúng phạm vi, review và publish phiên bản điều chỉnh. Không để script import tự động ghi đè forecast hoặc budget đã phê duyệt chỉ vì dữ liệu nguồn được reload.

### 10.2. Đối chiếu theo phiên bản và thời điểm

| Nội dung | Kiểm tra |
| --- | --- |
| Actual sau nạp | So với FI/CO theo kỳ/ledger/company/account/currency và dữ liệu posted hợp lệ |
| Budget approved | So baseline và snapshot phê duyệt; phiên bản không bị chỉnh sau lock |
| Forecast cycle | Chốt tháng actual và kỳ tương lai; không cộng trùng hoặc bỏ kỳ |
| IBP bridge | Planning area, version/scenario, key figure, product-location mapping, time bucket, UoM |
| Data permissions | User có quyền write đúng org/account/version/time; không chỉ thấy/ẩn Story |
| Public publish | Dữ liệu trên public thực đổi; cảnh báo phần bị chặn được ghi nhận |
| Data action | Source/target version, filter, overwrite semantics và validation trước/sau |
| Báo cáo tài chính | Budget vs Actual YTD và Forecast EAC có cùng time hierarchy, currency và sign |

## 11. Lỗi thường gặp khi triển khai và cách khoanh vùng

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm chứng / khắc phục |
| --- | --- | --- |
| Planner thấy bảng Forecast nhưng không nhập được | Chỉ có quyền Read, sai version, org member bị DAC chặn, locked cell hoặc tổ hợp dimension không hợp lệ | Xem role/model/DAC/lock/validation theo đúng giao điểm; không mở quyền admin đại trà |
| Nhập được private version nhưng public không đổi | Chưa publish hoặc publish bị chặn do DAC/lock/permission | Kiểm tra publish warning, thay đổi bị loại, audit và giá trị public thật |
| Người dùng nhìn thấy ô Actual có vẻ sửa được | Model/category và quyền được thiết kế chưa đủ hoặc đang ở private draft | Kiểm tra **public ACTUAL**, quyền Write/Delete và trạng thái lock; phân biệt mô phỏng với số chính thức |
| Budget “Approved” vẫn thay đổi | Chỉ đổi tên version, chưa lock hoặc admin có quyền quá rộng | Bật quản trị version/data locking, tách người nhập và người duyệt, test sau publish |
| Forecast cộng Actual hai lần | FCST chứa Actual Jan–Feb, báo cáo lại cộng YTD Actual vào tổng forecast | Làm rõ EAC formula và range tháng, không cộng 220 + 350 trong ví dụ |
| Tháng chưa có actual hiển thị số 0 | Hệ thống/báo cáo gán empty thành 0 không kiểm soát | Phân biệt **missing/unbooked actual** và 0 thật; quản lý trạng thái kỳ |
| Forecast từ IBP sang SAC sai 1000 lần | Nhầm EA với nghìn EA, VND với triệu VND, hoặc scale key figure | Quy đổi UoM, currency, scaling và test lượng × price |
| Số forecast không khớp dù volume IBP giống | Pricing/mix, discounts, time bucket, currency rate hoặc organization mapping khác | Trace product-location-month/version, nguồn giá, cắt kỳ và công thức bridge |
| IBP scenario upside tự thay Forecast chính thức | Integration lấy nhầm scenario hoặc không có approval gate | Khóa source version/scenario trong data contract; review trước public load |
| IBP alternate version không có một key figure | Key figure chưa được cấu hình version-specific hoặc không nằm trong version | Kiểm tra planning area/version config, không tạo số giả |
| Planner IBP thấy planning view nhưng không sửa quantity | Thiếu quyền key figure/version, planning area restrictions hoặc field chỉ tính | Kiểm tra catalog, read/write restrictions, key figure editability và scope |
| Công thức Forecast đã chạy nhưng không cập nhật vùng đúng | Data action filter, source/target, category, version hoặc permission/lock không đúng | Xem execution parameters/log và đối chiếu từng giao điểm dữ liệu |
| Phân quyền theo Cost Center chỉ có bộ lọc Story | Người dùng vẫn truy model qua màn hình khác hoặc API nếu có quyền | Bổ sung DAC/model restrictions; UAT bằng các đường truy cập được cấp |
| Một planner vô tình xóa cả public version | Chưa hạn chế quyền Delete/maintain thích hợp | Kiểm tra DAC trên Version dimension và privilege ở model/role |
| Khóa kỳ đã duyệt nhưng import vẫn làm lệch số | Service account hoặc admin có đặc quyền, mapping sai hoặc lock không áp vào đường nạp | Kiểm tra quyền/job log và phương án feed, không dựa riêng UI locking |
| Số Actual SAC lệch FI | Sai account sign, company/ledger, cutoff, currency hoặc import delta trùng | Truy source-to-target, tổng Nợ/Có, reversal, job ID và dữ liệu sau load |
| Report Forecast xuất hiện hai bản số | Người xem nhầm private draft và public, version naming trùng hoặc version không đồng bộ | Đọc version ID, state, owner, published timestamp và version filter |
| Kết quả không thống nhất giữa người duyệt và planner | Người duyệt xem public, planner đang ở unpublished edit mode hoặc khác planning area | Chốt version, publish status, story filter và thời gian refresh |

**Nguyên tắc sửa lỗi:** Truy **đúng lớp nguyên nhân** trước: nguồn Actual/IBP → tích hợp và mapping → SAC model/version → quyền/locking → data action/publish → báo cáo. Không tạo quyền quản trị toàn cục hoặc sửa một dòng FI chỉ để làm đẹp Forecast. Mọi thay đổi nguồn, phép tính và quyền phải có chủ sở hữu, người duyệt và đường truy vết.

## 12. Bài thực hành độc lập

### 12.1. Đề bài

Một doanh nghiệp khác có kế hoạch doanh thu cho **BU_CENTRAL**, account **REV_SALES**, kỳ **Q2/2027** (Apr–Jun) và tiền tệ **VND**, trình bày bằng **triệu VND**:

- Budget đã duyệt: **Apr = 200, May = 210, Jun = 220**.
- Actual được xác nhận từ FI: **Apr = 198, May = 215**; Jun chưa đóng.
- IBP demand forecast cho Jun của sản phẩm/địa điểm đã chọn là **3.000 EA**, được phê duyệt trong bản kế hoạch nguồn tương ứng.
- Commercial phê duyệt giá thuần cho kế hoạch **75.000 VND/EA**, không có chiết khấu, trả hàng, thuế hoặc biến động tỷ giá trong ví dụ.
- Forecast version **FCST_2027_06** phải giữ Apr–May đúng Actual; chỉ Jun mở nhập với planner của BU_CENTRAL.
- Người dùng **PLANNER_OTHER** thuộc đơn vị BU_EAST, có quyền xem Actual/Budget của BU_CENTRAL nhưng **không có quyền ghi Forecast của BU_CENTRAL**.

Hãy trả lời:

1. Tính **Budget Q2**, **Actual YTD Apr–May**, **Forecast Jun**, **Forecast full Q2** và chênh **Forecast − Budget** theo triệu VND.
2. Cần thiết lập những kiểm soát nào để chỉ planner có trách nhiệm sửa **Jun** của **FCST_2027_06**, không sửa Apr/May hoặc Budget Approved?
3. Nếu PLANNER_OTHER tạo một private draft sửa Forecast Jun của BU_CENTRAL rồi cố publish, hệ thống phải bảo vệ public data thế nào?
4. Nếu IBP scenario thay Jun demand từ 3.000 thành 3.200 EA nhưng chưa được duyệt, forecast SAC phải xử lý ra sao?

### 12.2. Đáp án và phân tích

| Chỉ tiêu | Phép tính | Kết quả |
| --- | --- | ---: |
| Budget Q2 | 200 + 210 + 220 | **630 triệu VND** |
| Actual YTD Apr–May | 198 + 215 | **413 triệu VND** |
| Forecast Jun | 3.000 × 75.000 | **225 triệu VND** |
| Forecast full Q2 | 198 + 215 + 225 | **638 triệu VND** |
| Forecast − Budget | 638 − 630 | **+8 triệu VND** |
| Tỷ lệ chênh Forecast/Budget | 8 / 630 × 100 | **+1,27%** (xấp xỉ) |

**Phân quyền:** Planner BU_CENTRAL cần role/model permission phù hợp, **Write DAC** trên BU_CENTRAL và FCST_2027_06; data locking khóa Apr–May và toàn bộ Budget Approved; Jun Forecast được mở đúng vùng trong kỳ lập kế hoạch. Người dùng PLANNER_OTHER chỉ có quyền Read BU_CENTRAL; dù thử thao tác trong private version, **không được publish thay đổi bị hạn chế** vào public. Người duyệt cần kiểm tra **giá trị public sau publish** và trạng thái lock/approval.

**Scenario chưa duyệt:** 3.200 EA chỉ là what-if, suy ra giả định doanh thu tháng Jun **240 triệu VND** (3.200 × 75.000). Public forecast chính thức **vẫn giữ 225 triệu** cho đến khi nguồn scenario được phê duyệt và quy trình cập nhật được chạy có kiểm soát. Không đếm 240 triệu như Actual hay tự thay Budget.

## 13. Bộ kiểm thử nghiệp vụ/UAT

Trong môi trường kiểm thử, chuẩn bị **planning-enabled SAC model** với các version, org members và một bộ dữ liệu nhỏ; chuẩn bị **planning area IBP** có các key figures/versions/scenarios thực sự được cấu hình. Dùng tài khoản có quyền giống từng vai trò, không chỉ tài khoản admin. Lưu ID version, user, organizational slice, thời điểm, source job ID, log publish và số dữ liệu **sau publish** để đối chiếu.

| Mã ca | Đầu vào/thao tác | Kết quả cần kiểm chứng |
| --- | --- | --- |
| PLAN-01 | Nạp Actual Jan–Feb từ FI/CO vào SAC | Số liệu khớp nguồn theo period/account/currency; không trùng khi reload |
| PLAN-02 | Chọn Actual, Budget, Forecast cùng account/org/time | Mỗi version hiển thị đúng category, member ID và currency |
| PLAN-03 | Tạo Budget Work rồi chốt Budget Approved | Có snapshot/phê duyệt; Budget Approved không bị sửa bởi planner |
| PLAN-04 | Dùng data action tạo FCST_2027_03 từ Actual đóng kỳ + tháng tương lai | Forecast Jan–Feb = Actual; Mar được tính riêng; không cộng Actual hai lần |
| PLAN-05 | Planner North sửa Mar Forecast 130 → 135 và publish khi được phép | Public cập nhật chính xác giao điểm được cấp; lưu audit và log |
| PLAN-06 | Planner North cố sửa Jan Forecast đã khóa | Không thể đưa thay đổi bị khóa vào public; cảnh báo/phạm vi reject đúng |
| PLAN-07 | Planner North cố sửa Budget Approved | Không publish được vì thiếu write hoặc locked slice theo thiết kế |
| PLAN-08 | Planner North sửa Forecast của CC_SOUTH | DAC hạn chế; public dữ liệu vùng South không đổi |
| PLAN-09 | Planner không có quyền publish mở private version để mô phỏng | Private draft không ảnh hưởng public; publish bị từ chối/giới hạn đúng quyền |
| PLAN-10 | Executive viewer truy Story, model và các giao diện được phép | Chỉ xem; không được nhập/publish/delete |
| PLAN-11 | User cố xóa public version đã duyệt | Version delete permission/role bảo vệ version đúng thiết kế |
| PLAN-12 | Data action tính doanh thu với IBP 2.600 EA × 50.000 VND | Forecast Mar = 130 triệu VND, không lệch scale/UoM |
| PLAN-13 | IBP scenario downside 2.400 EA chưa được duyệt | Không ghi đè Forecast chính thức SAC; scenario có nhãn riêng |
| PLAN-14 | IBP alternate version thiếu một key figure version-specific | Hệ thống/bài kiểm tra phân biệt key figure chỉ tồn tại ở base, không tự bịa số alternative |
| PLAN-15 | IBP planner không có quyền Write demand key figure hoặc version | Không sửa được dữ liệu mục tiêu dù có thể xem planning view |
| PLAN-16 | IBP planner được quyền một product-location, thử sửa location khác | Restriction theo planning area/master data và phiên bản được thực thi |
| PLAN-17 | Chạy copy/promote scenario hoặc version bên IBP | Có quyền, source/target và job log đúng; không đồng nghĩa SAC tự được cập nhật |
| PLAN-18 | Financial approver khóa Forecast sau hạn nộp | Không planner nào được publish vào vùng khóa; owner lock xử lý quyền đặc biệt |
| PLAN-19 | FI có late posting vào kỳ đã chốt | Hệ thống báo lệch Actual; adjustment/reload theo quy trình, không tự phá Forecast |
| PLAN-20 | Một Story dùng sai Cost Center hierarchy hoặc version filter | Báo cáo kiểm thử phát hiện số liệu không khớp, không sửa fact gốc sai cách |
| PLAN-21 | Model validation chặn tổ hợp Account × Org bất hợp lệ | Không nhập/publish dữ liệu sai tổ hợp qua luồng áp dụng validation |
| PLAN-22 | Hai planner cùng sửa một vùng public version | Cảnh báo conflict/biện pháp xử lý theo chức năng tenant; không mất dữ liệu âm thầm |
| PLAN-23 | Nạp lại volume IBP nhưng mapping nhầm EA và nghìn EA | Kiểm soát scale, UoM và reasonableness check chặn forecast sai |
| PLAN-24 | So Forecast EAC với Budget và Actual YTD sau publish | Q1 Forecast 350; Budget 330; Actual YTD 220; chênh +20 theo ví dụ |

**Tiêu chí nghiệm thu:** Mọi version có mục đích và owner; số Actual truy được về ERP; ngân sách phê duyệt giữ nguyên; Forecast ghép đúng kỳ thực tế với kỳ dự kiến; planner chỉ được ghi đúng org/version/time; không có publish trái quyền; IBP scenarios không thay kế hoạch SAC khi chưa duyệt; báo cáo chính thức nhất quán theo kỳ, đơn vị tiền và version.

## 14. Checklist thiết lập và vận hành

- [ ] Đã phân công **SAC = kế hoạch tài chính**, **IBP = kế hoạch chuỗi cung ứng**, trừ trường hợp đặc thù được thiết kế rõ và phê duyệt.
- [ ] Đã có **data contract** giữa FI/CO, IBP và SAC với grain, owner, source version, unit, currency, time bucket và mapping.
- [ ] SAC planning model có Time, Version, Account, Organization và measures đúng yêu cầu; account sign và aggregation đã kiểm chứng.
- [ ] Version Actual được kiểm soát theo nguồn và cutoff, không nhập tự do; kiểm tra cách reload late postings.
- [ ] Budget Work và Budget Approved có quy trình submit/approve/snapshot; bản đã duyệt được khóa.
- [ ] Forecast cycle có convention nhất quán; actual closed periods không bị ghi đè; future planning periods mở có giới hạn.
- [ ] Phân quyền theo cả **role/model + DAC organization/version + data locking**, không chỉ filter Story.
- [ ] Quyền **Write, Publish, Delete, Maintain, Admin** được đánh giá riêng; kiểm tra người dùng thường và tài khoản service.
- [ ] Data actions có source/target version, overwrite/append logic, phạm vi time/org và audit evidence.
- [ ] IBP planning area có key figures, planning levels, version-specific configuration và restrictions đúng vai trò.
- [ ] Chuyển số lượng IBP sang tài chính có price/cost assumptions được duyệt; kiểm tra UoM, FX và không dùng scenario chưa approved.
- [ ] Đối chiếu **Actual vs Budget vs Forecast**, YTD vs full-year EAC, bản private vs public và kỳ chưa đóng.
- [ ] UAT gồm negative tests cho **nhập sai quyền, xóa version, ghi vào kỳ khóa, overwrite actual và scenario chưa duyệt**.
- [ ] Có quy trình theo dõi lỗi import/job/publish, dữ liệu thay đổi, người phê duyệt và cách xử lý chênh lệch liên phân hệ.

### Tài liệu tham khảo sản phẩm (đối chiếu theo release của tenant)

- [SAP Help — Version dimension và các category trong SAC](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/861a276019554b578f2f5161e5eb75ba.html).
- [SAP Help — Set Up Data Access Control trong SAC](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/b46f2f74aea04c399ccb5c9b1bcc225e.html).
- [SAP Help — Planning on Public Versions trong SAC](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/b6e3d093988e4c3eba7eb6c1c110e954.html).
- [SAP Help — Configuring Data Locking trong SAC](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e07d46e950794d5a928a9b16d1394de6.html).
- [SAP Help — Versions trong SAP IBP](https://help.sap.com/docs/SAP_INTEGRATED_BUSINESS_PLANNING/feae3cea3cc549aaa9d9de7d363a83e6/7df607aa68cf4239a88901ea9e1400f5.html).
- [SAP Help — Choosing the Version and Scenario You Want to Work With (IBP Excel add-in)](https://help.sap.com/docs/PRODUCT_ID/b28ffdd739bf45678ef36c44e64652d7/2c47a158a6194f2ca15558b2a75a2253.html).

**Nguyên tắc cốt lõi:** SAC Planning và SAP IBP phục vụ **hai lớp quyết định khác nhau**: IBP lập kế hoạch **số lượng/khả năng đáp ứng chuỗi cung ứng**, SAC lập kế hoạch **giá trị tài chính và ngân sách**, với luồng chuyển dữ liệu có owner và kiểm soát. Trong SAC, **Actual là dữ liệu đã được công nhận từ nguồn**, **Budget Approved là baseline phải bảo vệ**, và **Forecast là ước tính theo chu kỳ**; cách phân quyền phải dựa trên **model/role, member-level DAC, version access, locks và publish**, không chỉ tên phiên bản hay Story. Đối chiếu đáng tin cậy phải kiểm tra **source → version → dimension slice → authorization → published amount → báo cáo**, đồng thời đảm bảo kịch bản IBP chưa được duyệt không làm thay đổi forecast tài chính chính thức.



