# Thu thập triệu chứng, bước tái hiện, người dùng và phạm vi tổ chức

## 1. Vì sao chẩn đoán sai lệch phải bắt đầu bằng hồ sơ tái hiện?

Trong SAP, câu báo lỗi “tồn kho không khớp”, “hóa đơn sai tiền”, “người A nhìn thấy số khác người B” hoặc “bút toán không xuất hiện trong báo cáo” mới là **triệu chứng**, chưa phải nguyên nhân. Nếu nhân viên SAP Functional sửa cấu hình, mở thêm quyền hoặc tạo chứng từ điều chỉnh ngay ở bước đầu, sai lệch có thể nặng hơn, mất dấu vết và khó đối chiếu về sau.

Đối với **SAP_FUNCTIONAL**, mục tiêu của chương **Chẩn đoán sai lệch** là tổ chức dữ kiện đủ chính xác để kiểm tra các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics, rồi truy được từ dữ liệu chủ qua chứng từ tới bút toán FI/CO. Bài này tập trung vào **bước đầu tiên của điều tra**: thu thập triệu chứng, các bước tái hiện, bối cảnh người dùng và phạm vi tổ chức trước khi kết luận lỗi.

Sau bài học, người đọc có thể:

1. Viết một mô tả sai lệch **đo được, tái hiện được**, phân biệt kết quả mong đợi và thực tế.
2. Thu thập chính xác **hệ thống, client, phiên bản/giao diện, người dùng, vai trò, ngày giờ** mà không yêu cầu mật khẩu hay dữ liệu nhạy cảm không cần thiết.
3. Chuẩn hóa phạm vi **company code, plant, storage location, purchasing/sales organization, controlling area, ledger, fiscal period, currency** và các chiều dữ liệu liên quan.
4. Thiết kế **bước tái hiện an toàn**, kèm điều kiện tiên quyết, đầu vào, đường thao tác, dữ liệu chứng từ và bằng chứng trước/sau.
5. Phân loại sai lệch do **scope, cut-off, filter, authorization, master data, business logic, posting, interface** mà không đưa ra chẩn đoán vượt quá bằng chứng.
6. Bàn giao một hồ sơ đủ để người phụ trách FI, MM, SD, PP, QM, WM/EWM, CO, Security hoặc Integration tiếp tục xử lý có kiểm soát.

**Phạm vi giải pháp:** Tên giao dịch SAP GUI, ứng dụng Fiori, log và cơ chế authorization khác theo SAP ERP, S/4HANA, ECC, Cloud và các giải pháp tích hợp. Tình huống và mã dùng trong bài là **dữ liệu giả lập**, không phải số hiệu chứng từ hay cấu hình mặc định của SAP.

## 2. Phân biệt triệu chứng, sai lệch và nguyên nhân

Một hồ sơ chẩn đoán phải tách rõ các thành phần:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Triệu chứng (symptom)** | Người dùng quan sát điều gì bất thường? | Báo cáo kho hiển thị 75 EA, trong khi màn hình tổng tồn hiển thị 110 EA. |
| **Kết quả thực tế (actual)** | Số/mã/trạng thái cụ thể ở đâu, lúc nào? | Báo cáo A, filter plant P100 và sloc S001, 75 EA lúc 10:30. |
| **Kết quả kỳ vọng (expected)** | Theo tài liệu/quy tắc được duyệt, phải là gì? | Tổng P100 gồm S001 và S002 phải là 110 EA; chỉ S001 phải là 75 EA. |
| **Độ lệch (difference)** | Hai đại lượng so sánh có cùng phạm vi không; lệch bao nhiêu? | 75 - 110 = -35 EA, nhưng phép so đang khác storage-location scope. |
| **Điều kiện tái hiện** | Với hệ thống, user, input, thời điểm nào thấy triệu chứng? | User U-WH1 chạy báo cáo A trên client kiểm thử với selection variant V1. |
| **Giả thuyết (hypothesis)** | Điều gì *có thể* giải thích chênh lệch? | Báo cáo lọc thiếu S002; user thiếu quyền; stock type khác; hoặc snapshot khác giờ. |
| **Nguyên nhân xác nhận (confirmed root cause)** | Bằng chứng nào chứng minh giả thuyết? | Cùng report/giờ, thay filter có thẩm quyền từ S001 sang S001+S002 cho 110 EA. |
| **Biện pháp (remediation)** | Hành động đúng tầng nào cần làm? | Sửa selection variant, hướng dẫn chọn scope; **không ghi tăng tồn kho 35 EA**. |

**Đặc biệt:** Hai số **khác nhau không tự chứng minh** hệ thống sai. Chúng có thể mô tả hai thực thể hợp lệ: tổng plant và một sloc, open items tại hai key dates, giá trị theo hai ledgers, hay dữ liệu của hai người dùng có quyền khác nhau.

Một câu mô tả yếu:

> “SAP báo số sai, nhờ kiểm tra gấp.”

Một câu mô tả có thể điều tra:

> “Ngày 16/12/2026 lúc 10:30 (UTC+7), user U-WH1 trên hệ thống QA/client 200 xem material RM-100 tại plant P100: màn hình tổng theo plant báo unrestricted stock 110 EA, báo cáo theo sloc S001 báo 75 EA. Kỳ vọng đối chiếu **cùng scope** phải khớp; cần xác nhận S002 và quyền/filter của hai báo cáo trước khi coi là thiếu 35 EA.”

Không nêu **nguyên nhân đã xác nhận** trong lời mô tả nếu chưa chạy phép kiểm chứng.

## 3. Cấu trúc hồ sơ thu thập: sự kiện – ngữ cảnh – bằng chứng

### 3.1. Bộ câu hỏi 5W1H mở rộng

| Câu hỏi | Dữ kiện cần lấy | Vì sao bắt buộc |
|---|---|---|
| **What – sai lệch gì?** | KPI/field/status, actual, expected, đơn vị, chiều trừ, thông báo lỗi nguyên văn | Biết phải chứng minh điều gì, không điều tra mơ hồ |
| **Where – xảy ra ở đâu?** | System ID/tenant, client, SAP GUI/Fiori/app, transaction, screen/report/query/model | Phân biệt lỗi ở nguồn, báo cáo hay tích hợp |
| **Who – ai gặp?** | User ID công việc, role/team, phạm vi được cấp, người chạy job/interface nếu khác | Tái hiện các khác biệt do authorization và thao tác |
| **When – lúc nào?** | Timestamp kèm timezone, posting/document/entry date, fiscal period, lần chạy job | Tách lỗi kỳ, dữ liệu trễ và snapshot |
| **Which data – đối tượng nào?** | Company code, plant, sloc, material, batch, PO, order, delivery, document key, ledger/currency | Truy đúng dữ liệu và không đọc nhầm phạm vi |
| **How – thao tác thế nào?** | Các bước bắt đầu từ trạng thái sạch, input, filter, action, biến kết quả | Người khác có thể tái hiện độc lập |
| **How much – tác động bao nhiêu?** | Số dòng, quantity, amount, stock type, số người dùng bị ảnh hưởng, materiality | Xếp ưu tiên và chọn mức kiểm soát |
| **Since when – bắt đầu từ lúc nào?** | Lần chạy thành công gần nhất, lần đầu lỗi, thay đổi role/cấu hình/dữ liệu | Thu hẹp khoảng phát sinh |

### 3.2. Thông tin tối thiểu để nhận một incident

Một báo cáo đủ điều kiện phân tích ban đầu nên có:

1. **Tiêu đề triệu chứng** cụ thể và tác động nghiệp vụ (không chỉ “lỗi SAP”).
2. **System/tenant/client** và môi trường DEV/QA/PROD; không nhầm dữ liệu QA với số PROD.
3. **User/principal thực thi** và transaction/app/report/selection variant đã dùng.
4. **Ngày giờ tái hiện có timezone**, cùng các ngày nghiệp vụ ảnh hưởng số liệu.
5. **Khóa tổ chức và khóa đối tượng** đủ truy một dòng/chứng từ.
6. **Kết quả thực tế và kỳ vọng** có nguồn độc lập hoặc tiêu chuẩn đã duyệt.
7. **Các bước tái hiện** và trạng thái trước thao tác.
8. **Bằng chứng**: màn hình có filter, số chứng từ, message ID, log/job reference, số tiền/số lượng.
9. **Trạng thái giao dịch**: mới tạo, parked, posted, reversed, cleared, failed interface hoặc pending.
10. **Những gì đã thử** và liệu thao tác có tạo/sửa dữ liệu hay chưa.

Nếu chưa có expected value được kiểm chứng, ghi **EXPECTED=UNKNOWN – NEEDS BUSINESS VALIDATION**. Đừng dùng số người dùng mong muốn làm chuẩn hạch toán khi không có quy tắc độc lập.

## 4. Thu thập phạm vi tổ chức: chọn đúng chiều để so

### 4.1. Các đối tượng tổ chức thường gặp

| Phân hệ/lớp | Trục tổ chức chính | Sai lệch do so khác scope |
|---|---|---|
| **FI / G/L** | Company code, fiscal year, ledger, chart of accounts/account, currency type, profit center | G/L theo ledger chính khác alternate ledger hoặc chỉ một profit center |
| **CO** | Controlling area, cost center, internal order, WBS, functional area, version, period | Cost center report dùng controlling area/version khác FI |
| **MM – mua hàng** | Purchasing organization, purchasing group, company code, plant, vendor, PO | PO được lọc theo purchasing org nhưng báo cáo FI theo company code |
| **MM – tồn kho** | Plant, storage location, valuation area, material, batch, stock type, special-stock indicator | Báo cáo một sloc so với tổng plant, own stock so với consignment |
| **SD – bán hàng** | Sales organization, distribution channel, division, sales area, plant, sold-to/ship-to | Số theo sales area khác số doanh thu FI theo company code |
| **PP** | Plant, production order, work center, production version, cost object, posting period | Báo cáo planned quantity so với actual yield/scrap |
| **QM** | Plant, inspection lot, inspection type, batch, inspection operation/characteristic | Lot đã UD nhưng stock posting còn pending hoặc đang lọc loại inspection khác |
| **WM/EWM** | Warehouse number, storage type/bin, HU, stock category, owner/entitled party | Lượng trên bin chính khác tổng có cả staging/interim |
| **Reporting/SAC** | Query/view, company code, hierarchy, widget filters, planning version, data access | Hai người xem cùng story nhưng được cấp quyền hoặc version khác |

Trục tổ chức có **quan hệ ánh xạ theo customizing và dữ liệu chủ**; không mặc định công ty nào cũng có một plant cho một company code hoặc một warehouse cho một sloc. Phải kiểm tra mapping thực trong dự án.

### 4.2. Khóa đối chiếu tối thiểu theo loại dữ liệu

~~~text
FI line-item comparison:
  Source system/client + company code + fiscal year
  + accounting document + line item + ledger/currency type (nếu áp dụng)

MM inventory comparison:
  Source system/client + material + plant + storage location
  + batch + stock type + special-stock/owner (nếu áp dụng)
  + base UoM + as-of posting date/time

SD process comparison:
  Sales organization / distribution channel / division
  + sales order / delivery / billing + company code
  + document status + date/key date

CO comparison:
  Controlling area + cost object + fiscal year/period
  + actual/plan/version + value type/currency where applicable
~~~

Các dòng trên là **mẫu logic nghiệp vụ**. Khóa kỹ thuật chi tiết và cách truy bảng phụ thuộc phiên bản; ví dụ dữ liệu FI trong S/4HANA có thể gắn với Universal Journal và các số đồng tiền/ledger khác nhau. Không tự ghép cơ sở dữ liệu để quyết định chứng từ trùng khi chưa hiểu khóa thực.

### 4.3. Bẫy chuyển đổi đơn vị và tiền tệ

Nếu IM hiển thị **120 EA**, báo cáo kho hiển thị **10 BOX** và vật tư định nghĩa **1 BOX = 12 EA**, thì hai số có thể tương đương:

~~~text
10 BOX × 12 EA/BOX = 120 EA
Quantity delta (warehouse - IM) = 120 - 120 = 0 EA
~~~

Tương tự, **500 USD** trên chứng từ và **12.500.000 VND** trên FI có thể khớp nếu tỷ giá và ngày quy đổi thực tế là 25.000 VND/USD. Không trừ hai số khác đồng tiền. Kiểm tra thêm valuation area, price control, exchange rate type, translation date, currency decimals và phương pháp làm tròn.

## 5. Người dùng: vai trò, quyền, định danh và cơ chế chạy

### 5.1. “Cùng thao tác” chưa chắc là cùng quyền

Khi người dùng A và B nhìn thấy hai số khác nhau, cần thu thập:

| Nhóm | Nội dung tối thiểu |
|---|---|
| **Định danh** | User ID công việc hoặc định danh đã ẩn bớt theo chính sách, client/tenant, user type và trạng thái hiệu lực |
| **Vai trò** | Business role/PFCG role/team, organizational assignments và thời điểm thay đổi |
| **Bối cảnh phiên** | SAP GUI/Fiori, app/transaction, language, personalization, saved variant, user defaults, logon client |
| **Quyền dữ liệu** | Company code, plant, sales organization, purchasing organization, controlling area hoặc row-level privileges được phép |
| **Thực thi** | Dialog user, background job user, interface/technical user, delegated identity hoặc SSO |
| **Kết quả** | Cùng key/filter với user khác có được xem/post không? Mã lỗi và màn hình nào? |

**Không thu thập password, OTP, access token, cookie phiên, private key hoặc thông tin xác thực nhạy cảm**. Khi tạo ticket, chỉ dùng user ID, role và bằng chứng quyền cần thiết; ẩn dữ liệu cá nhân/đối tác không liên quan. Không yêu cầu người dùng gửi file chứa thông tin lương, ngân hàng hoặc dữ liệu khách hàng chỉ để chứng minh một lỗi hiển thị số tổng.

### 5.2. Phân biệt quyền thao tác với bộ lọc báo cáo

| Tình huống | Khả năng cần kiểm tra |
|---|---|
| User A không mở được app, B mở được | Role/menu/catalog/authorization hoặc license/application access |
| Cả hai mở report, A thấy C100, B thấy C100+C200 | Organizational authorization hoặc selection variant/filter khác |
| User A thấy dữ liệu nhưng không post được | Quyền action/posting, kỳ kế toán, approval hay trạng thái chứng từ |
| Background job trả nhiều dòng hơn dialog user | Job chạy bằng technical user có quyền rộng hơn |
| Fiori/SAC hiển thị dữ liệu khác SAP GUI | CDS/query authorization, analytic privileges, cache, identity propagation hoặc KPI definition |
| Đổi user nhưng kết quả không đổi | Có thể là shared connection identity, hard-coded filters, hoặc dữ liệu nguồn thực giống nhau |

**Không kết luận “lỗi phân quyền” chỉ vì hai user thấy khác nhau.** Khác biệt có thể hoàn toàn đúng theo tổ chức và vai trò được phê duyệt. Ngược lại, việc dùng tài khoản quản trị để “tái hiện thành công” có thể che lỗi hoặc che **rủi ro lộ dữ liệu**.

### 5.3. Kiểm tra authorization theo nguyên tắc an toàn

Trong môi trường SAP GUI truyền thống có thể gặp:

- **SU53:** hỗ trợ xem một số authorization check gần nhất bị từ chối trong ngữ cảnh người dùng; không bảo đảm giải thích tất cả tình huống và dễ bị thay thế bởi lần kiểm tra khác.
- **PFCG:** kiểm tra role và các authorization object theo quy trình quản trị quyền; không tự sửa role nếu chưa được phê duyệt.
- **STAUTHTRACE / SU56** hoặc các công cụ tương ứng khi có quyền: hỗ trợ phân tích authorization trace/user buffer với quy trình của đội Security.
- **Ứng dụng Fiori, CDS, BW, HANA, SAC:** quyền vào nội dung và quyền đọc dữ liệu có thể nằm ở nhiều tầng; cần kiểm tra principal được backend sử dụng.

Người thực hiện cần có quyền được cấp và tuân thủ chính sách bảo mật. **Không bật trace rộng hoặc tăng quyền trên PROD để thử** khi chưa được phê duyệt. Lưu log đã tối thiểu hóa và có thời hạn bảo quản theo quy định.

## 6. Thiết kế các bước tái hiện: đủ chi tiết nhưng không gây hậu quả

### 6.1. Một test case tái hiện có cấu trúc

| Trường | Mô tả | Ví dụ |
|---|---|---|
| **Precondition** | Dữ liệu chủ, chứng từ, trạng thái và quyền trước thao tác | PO đã có, chưa có GR cho dòng 10 |
| **Environment** | System/tenant/client, version nếu cần | QA/client 200 |
| **Actor** | User/role hoặc job principal | U-MM1, role Buyer |
| **Path** | Transaction/app và đường thao tác | Màn hình xem PO, tab PO History |
| **Selection/input** | Tất cả field/filter/variant quyết định kết quả | PO 4500001234, item 10, company C100 |
| **Action** | Thao tác cụ thể, đúng thứ tự | Mở chứng từ → xem lịch sử GR → mở material document |
| **Observed** | Nội dung chính xác thấy được | Item 10 có GR 100 EA nhưng báo cáo X chỉ 80 EA |
| **Expected** | Tiêu chuẩn/đối chiếu độc lập | Báo cáo X cùng scope/cut-off phải có 100 EA |
| **Evidence** | Screenshot có selection, document ID, error, timestamp | E-01/E-02, material doc và đường dẫn |
| **Cleanup/safety** | Có phát sinh posting hay dữ liệu thử nào không? | Chỉ xem; không sửa trên PROD |

Tránh mô tả kiểu “vào SAP rồi chạy lại” vì không ai có thể tái hiện chính xác **selection variant, thời điểm và quyền**.

### 6.2. Mẫu bước tái hiện có thể dùng lại

~~~text
Reproduction ID: REP-001
System/client: QA / 200
User / role: U-MM1 / MM_DISPLAY
Object: RM-100, Plant P100, Sloc S001
Posting period / as-of: 12/2026 / 16-12-2026 10:30 (UTC+7)

Preconditions:
  - Material RM-100 tồn tại ở P100.
  - Bản ghi nguồn đang ở trạng thái posted.
  - Người dùng có quyền xem đúng phạm vi.

Steps:
  1. Đăng nhập đúng system/client bằng user U-MM1.
  2. Mở report A và nhập material/plant/sloc nêu trên.
  3. Đặt stock type = unrestricted, UoM = EA.
  4. Chạy và chụp màn hình có selection + value.
  5. Mở report nguồn độc lập với cùng scope và cut-off.
  6. So document keys, quantity, timestamp và filters.

Expected:
  Hai số sau chuẩn hóa cùng scope phải bằng nhau.
Actual:
  Ghi đúng con số quan sát và số document bị chênh.
Cleanup:
  Không post/sửa dữ liệu; không đổi master/authorization.
~~~

Nếu lỗi chỉ xảy ra khi **post chứng từ**, ưu tiên tái hiện trong QA bằng dữ liệu kiểm thử đã phê duyệt. Trên production, có thể sử dụng **display mode, simulation hoặc bằng chứng log/chứng từ có sẵn** thay vì thực hiện lại nghiệp vụ tạo FI document, goods issue hoặc thanh toán thật. Không thử đăng nhập bằng tài khoản người khác hoặc dùng dữ liệu chưa được phép để chứng minh khác biệt quyền.

### 6.3. Phải tái hiện trên trạng thái xác định

Một bước tái hiện không đáng tin nếu dữ liệu thay đổi giữa các lần chạy:

- Một user vừa hạch toán hoặc đảo chứng từ sau khi chụp ảnh nguồn.
- Lần đầu chạy filter “all slocs”, lần sau mặc định “S001”.
- Người dùng thay role, variant hoặc profile giữa hai lần thử.
- Warehouse task/batch job/ETL đang xử lý, tạo snapshot khác nhau.
- FI posting date và entry date khác, báo cáo dùng ngày khác nhau.

Giải pháp: **đóng băng khóa lọc/mốc thời gian trong hồ sơ**, ghi document state và job timestamps, rồi đối chiếu cùng key date. Nếu không thể đóng băng giao dịch, đánh dấu biến động có chứng từ thay vì coi mọi thay đổi là lỗi.

## 7. Thời gian và kỳ: một chiều chẩn đoán bắt buộc

### 7.1. Những ngày dễ bị nhập nhằng

| Ngày/giờ | Vai trò | Ví dụ ảnh hưởng |
|---|---|---|
| **Business event time** | Khi hàng/dịch vụ/giao dịch xảy ra thực | Hàng nhận 30/12 nhưng GR nhập 03/01 |
| **Document date** | Ngày trên chứng từ nguồn | Không mặc nhiên quyết định kỳ FI |
| **Posting date** | Ngày ghi vào sổ và xác định fiscal period theo variant | Backposting làm report kỳ cũ thay đổi |
| **Entry timestamp** | Khi SAP thực sự tạo chứng từ | Giải thích late posting sau lần export |
| **Fiscal year/period** | Kỳ kế toán theo fiscal year variant | Không phải mọi công ty dùng kỳ theo tháng dương lịch |
| **Clearing/reversal date** | Khi công nợ được tất toán hoặc chứng từ đảo | Open-item report và current balance khác nhau |
| **Interface completion** | Khi dữ liệu được chuyển tới phân hệ/hệ thống đích | Source posted nhưng báo cáo đích chưa cập nhật |
| **Snapshot/extraction time** | Lần trích dữ liệu hoặc import hoàn tất | Dashboard có thể cũ dù source mới |
| **User observation time** | Lúc người dùng mở màn hình | Không chứng minh backend đã refresh cùng giây |

Khi so báo cáo “cuối ngày”, phải ghi cả **time zone** và quy tắc as-of. Hai hệ thống có timezone khác nhau có thể hiển thị cùng giao dịch ở hai ngày giao diện, trong khi **posting date** dùng cho hạch toán vẫn có quy tắc riêng.

### 7.2. Ví dụ giao dịch ghi muộn

Một goods receipt thực tế ngày **30/12/2026**, tạo trên SAP ngày **03/01/2027**, posting date được xác định là **30/12/2026** sau khi kiểm soát kỳ cho phép. Báo cáo chạy tại 31/12 trước khi tạo chứng từ không có GR; báo cáo cùng kỳ được chạy lại sau 03/01 có thể có GR.

**Kết luận đúng:** không thể nói báo cáo đầu tiên “tính sai” chỉ vì hai bản trích kỳ 12 khác nhau; cần ghi **as-of extraction timestamp**, lần posting và trạng thái chốt sổ. Nếu doanh nghiệp đã phê duyệt báo cáo kỳ cũ, thay đổi sau chốt là vấn đề kiểm soát cần xem xét riêng.

## 8. Thu thập chứng từ theo chuỗi liên phân hệ

Nguyên tắc điều tra SAP Functional: đi từ **chứng từ nghiệp vụ nguồn** tới **dữ liệu phân hệ**, **material/accounting document**, rồi **báo cáo**. Không dùng số trên màn hình tổng hợp làm bằng chứng duy nhất.

### 8.1. Các luồng cần nhận biết

| Luồng | Chứng từ liên quan | Các cột phải đối chiếu |
|---|---|---|
| **Mua hàng và hóa đơn** | PO → goods receipt/material document → logistics invoice → GR/IR → FI/AP | Material, plant, PO item, qty/UoM, net price, taxes, dates, company code, accounting entries |
| **Bán hàng** | Sales order → delivery → post goods issue → billing → FI/AR | Sales area, delivery/billing status, qty, net value, posting date, revenue/COGS |
| **Sản xuất** | Production order → component GI/confirmation → FG goods receipt → settlement/CO | Plant/order, planned vs actual, yield/scrap, quantity, order costs, posting period |
| **Chất lượng** | Inspection lot → results/usage decision → stock posting/material document | Inspection type, material/batch, stock type, UD date, quantity released/blocked |
| **Kho nâng cao** | IM material document ↔ WM/EWM delivery/warehouse task/HU/bin | Warehouse number, stock category, owner, task status, bin/quant, integration queue |
| **Kế toán và đối chiếu** | Subledger/AP/AR/AA/CO posting → FI journal → G/L/report | Company code, ledger, fiscal year, posting date, currency, accounts, clearing/reversal |
| **Báo cáo/analytics** | Source report/CDS/BW query → ETL/live → model/story | Query, grain, filters, refresh timestamp, identity, version, row count |

### 8.2. Ví dụ giao dịch tra cứu thường gặp

Trong các hệ thống SAP GUI còn hỗ trợ, người thực hiện có thể gặp:

| Mục đích | Công cụ ví dụ | Ghi chú |
|---|---|---|
| Xem material stock, material documents | **MMBE**, **MB51** | Phân biệt tồn hiện tại với lịch sử movement theo posting date |
| Xem PO và PO history | **ME23N** | Kiểm tra PO item, GR/IR quantities, prices |
| Xem goods movement và invoice | **MIGO**, **MIRO** (chức năng hiển thị hoặc chứng từ liên quan khi hỗ trợ) | Không nhập giao dịch thật chỉ để tái hiện trên PROD |
| Xem FI accounting document | **FB03** | Kiểm tra company code, fiscal year, posting date, tài khoản, tiền tệ |
| Xem sales order, delivery, billing | **VA03**, **VL03N**, **VF03** | Truy document flow và trạng thái kế toán |
| Xem controlling postings | Ví dụ **KSB1** hoặc ứng dụng CO tương ứng | Cần xác nhận cost object, value type và period |
| Theo dõi inspection lot | **QA32** hoặc ứng dụng QM được triển khai | Phân biệt kết quả đặc tính, UD và stock posting |
| Trạng thái EWM | Warehouse Monitor, ví dụ **/SCWM/MON** | Truy WT, HU, bin, stock category và queue khi phù hợp |

Tên ứng dụng và phạm vi hỗ trợ khác theo SAP S/4HANA Cloud, on-premise, ECC và quyền tại dự án. **Đọc chế độ display** là đủ để lấy chứng cứ giai đoạn intake; không tự gọi thay đổi/cấu hình.

### 8.3. Bộ chứng cứ có thể kiểm toán

Một ảnh chụp tốt nên thấy được **mã màn hình/app, filters hoặc tham số, giá trị, timestamp và document reference**, đồng thời đã ẩn dữ liệu không cần thiết. Thêm file hoặc bảng control total có khóa:

~~~text
Evidence ID: E-02
System / client / environment:
User role (masked business ID when required):
Transaction / report / query / variant:
Selection filters and key date:
Document ID / item / line key:
Currency, unit, posting status:
Expected amount/quantity and actual:
Timestamp + timezone:
Source/target link:
Redaction applied:
Hash/file location under approved incident storage:
Collected by / review status:
~~~

Không lưu ảnh hoặc exports trong kênh công khai. Mọi quyền xem evidence cần phù hợp quyền dữ liệu gốc; nhãn “screenshot kiểm thử” không miễn trừ quy định bảo mật.

## 9. Quy trình intake → tái hiện → khoanh vùng

~~~mermaid
flowchart TD
    A[Nhận phản ánh sai lệch] --> B[Ghi actual, expected và business impact]
    B --> C[Chốt system, client, user, role, tổ chức và key date]
    C --> D[Chụp selection/variant, source document, log và timestamp]
    D --> E{Expected đã có căn cứ độc lập?}
    E -->|Chưa| F[Xác minh business rule và phạm vi với data owner]
    F --> E
    E -->|Có| G[Tái hiện an toàn theo bước cố định]
    G --> H{Reproducible?}
    H -->|Không| I[Đánh dấu intermittent; lấy job/queue/change logs]
    H -->|Có| J[So cùng khóa, unit, currency, scope và cut-off]
    I --> J
    J --> K[Đặt giả thuyết theo tầng, thu bằng chứng phân biệt]
    K --> L{Có root cause được chứng minh?}
    L -->|Chưa| M[Phân công owner và yêu cầu bằng chứng cụ thể]
    L -->|Có| N[Đề xuất xử lý đúng tầng có phê duyệt]
    M --> K
    N --> O[Retest, đối chiếu bút toán và đóng ticket]
~~~

**Không bắt buộc phải tái hiện được mới tiếp tục điều tra.** Sự cố ngắt quãng do queue, job, authorization session hoặc dữ liệu thay đổi có thể chỉ có **timestamp, log và chứng từ**. Khi đó trạng thái đúng là **NOT REPRODUCED YET – EVIDENCE PRESERVED**, không phải “không có lỗi”.

### 9.1. Phương pháp thử một biến mỗi lần

Để phân biệt nguyên nhân, giữ nguyên dữ liệu/cut-off rồi thay **một biến có kiểm soát**:

1. **Đổi filter:** cùng user, cùng report, thay phạm vi sloc/stock type theo quyền.
2. **Đổi user:** cùng report/filter, so user có quyền tương đương và user có quyền khác.
3. **Đổi nguồn:** cùng KPI định nghĩa, so query nguồn và report đích.
4. **Đổi thời điểm:** cùng phạm vi nhưng kiểm tra snapshot source trước/sau job đã hoàn tất.
5. **Đổi trạng thái chứng từ:** xem posted/reversed/parked hoặc open/cleared, không post thử trên PROD.

Không đổi cùng lúc user, sloc, kỳ và source query rồi kết luận một yếu tố là nguyên nhân: thử nghiệm như vậy không cô lập được biến.

### 9.2. Phân biệt lỗi dữ liệu với lỗi quyền

Nếu user A thấy 75 EA và user B thấy 110 EA, nên kiểm chứng **cả hai**:

- **Selection scope:** A lọc S001, B lọc S001+S002 có thể giải thích đúng.
- **Authorization scope:** A được phép đọc S001, B được phép đọc cả hai; khác kết quả có thể đúng theo chính sách.

Lỗi thật được xác nhận khi ví dụ **user A có quyền S001+S002, chọn đúng cùng scope và có nguồn đối chiếu 110**, nhưng vẫn chỉ thấy 75 do bộ lọc ẩn, báo cáo/mapping hoặc chương trình sai; hoặc user A không được phép C200 nhưng report lại tiết lộ C200. Hai tình huống này có **biện pháp xử lý khác nhau**.

## 10. Tình huống A – “Thiếu 35 EA” nhưng có thể là sai phạm vi

### 10.1. Bộ dữ liệu giả lập

Ngày **16/12/2026 lúc 10:30 (UTC+7)**, vật liệu **RM-100** (base UoM **EA**) ở plant **P100**, công ty **C100**, không có batch, owner khác hoặc stock special. Chỉ xét **unrestricted-use stock**, giả định chưa có giao dịch mới giữa hai lần chụp:

| Plant | Storage location | Quantity (EA) |
|---|---|---:|
| P100 | **S001** | **75** |
| P100 | **S002** | **35** |
| **P100 tổng** | **S001 + S002** | **110** |

User **U-WH1** mở báo cáo A, chọn material RM-100, plant P100 nhưng selection variant **SL-ONLY** chỉ bao gồm **S001**, nhận **75 EA**. User **U-WH2** mở báo cáo B theo toàn plant, thấy **110 EA**.

### 10.2. Ghi nhận đúng sự cố

~~~text
Reported symptom:
  Report A returns 75 EA; report B shows 110 EA.
Comparable delta before normalization:
  75 - 110 = -35 EA
Scope check:
  A = P100 + S001
  B = P100 + all slocs (S001, S002)
Expected for P100 + S001:
  75 EA
Expected for P100 all included slocs:
  75 + 35 = 110 EA
~~~

Với bộ dữ liệu giả định, **không có bằng chứng mất 35 EA**. Chênh lệch chỉ xuất hiện vì phép so thiếu chuẩn hóa scope. Cần lưu selection variant và test lại trên cùng plant/sloc, user và stock type.

### 10.3. Điều cần kiểm tra nếu sau khi sửa filter vẫn lệch

- **Authorization:** U-WH1 có quyền đọc S002 không, và báo cáo có kiểm soát ở sloc hoặc organizational scope khác không?
- **Stock type:** có đang cộng unrestricted với quality/blocked không?
- **Cut-off:** hai báo cáo dùng current stock hay stock at posting date?
- **UoM và batch:** tất cả EA, đúng material/batch/owner chưa?
- **Đồng bộ:** IM stock và EWM warehouse/bin stock có chênh giao dịch đang chuyển không?
- **Chứng từ:** material movement/reversal nào làm tăng/giảm sau thời điểm ảnh chụp?

Nếu tái hiện **cùng bộ lọc** trên user có quyền mà vẫn lệch, tiếp tục truy report/query logic trước khi đề xuất điều chỉnh kho. Không tạo GR/GI **35 EA** để ép số khớp.

## 11. Tình huống B – PO, GR và invoice có giá khác nhau

### 11.1. Bộ dữ liệu giả lập độc lập

Company code **C100**, plant **P100**, material **RM-200**, mua **100 EA**. Giả định hàng hóa ghi nhận theo **standard price S = 50.000 VND/EA**, giá PO cũng 50.000 VND/EA; đã có **valuated goods receipt** đủ 100 EA. Hóa đơn thực tế của nhà cung cấp là **52.000 VND/EA** cho cùng 100 EA, **không có thuế, vận chuyển, ngoại tệ hoặc lượng trả lại** trong bài tập. Hóa đơn được hệ thống **cho phép post** theo tolerance và cấu hình giả định; nếu bị block thì cần thu log và không giả định FI đã ghi.

| Chứng từ | Lượng | Đơn giá | Giá trị |
|---|---:|---:|---:|
| PO item 10 | 100 EA | 50.000 VND | **5.000.000 VND** |
| GR cho item 10 | 100 EA | 50.000 VND theo chuẩn giả định | **5.000.000 VND** |
| Invoice receipt | 100 EA | 52.000 VND | **5.200.000 VND** |
| **Chênh giá invoice – GR** | | **2.000 VND/EA** | **200.000 VND** |

### 11.2. Triệu chứng và dữ kiện cần lấy

User AP phản ánh: “MIRO ghi 5.200.000 VND, PO/GR chỉ có 5.000.000 VND, SAP tính sai 200.000 VND”. Bộ hồ sơ phải ghi:

1. **PO/item**, giá, điều kiện giá, currency, quantity và các thay đổi đã duyệt.
2. **GR/material document** và quantity, giá trị theo valuation, posting date.
3. **Invoice/MIRO document** cùng invoice amount, price, quantity, tax code, tolerance, trạng thái posted/blocked.
4. **Accounting document** từ GR và IR, GR/IR clearing, material/price-difference accounts và currency.
5. **Price control S/V**, valuation area, stock coverage và logic phân bổ price difference theo hệ thống.
6. **User, company code, plant, posting period**, source reference và bất kỳ manual override nào.

Với giả định **standard price S** và bút toán IR được phân loại vào **price-difference account** trong thiết kế cụ thể, một cách diễn giải kinh tế của **invoice sau GR** có thể là:

| Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GR/IR clearing | **5.000.000** | 0 |
| Chênh lệch giá mua | **200.000** | 0 |
| Phải trả nhà cung cấp | 0 | **5.200.000** |
| **Tổng** | **5.200.000** | **5.200.000** |

Đây **không phải sơ đồ bút toán mặc định cho mọi MIRO**; price control, account determination, stock coverage và các nghiệp vụ khác có thể tạo phân bổ khác. Bộ số **200.000 VND** là **price variance cần phân tích**, chưa phải chứng cứ lỗi SAP hay thất thoát hàng.

### 11.3. Bước tái hiện không gây hạch toán lại

~~~text
1. Mở PO và item 10 ở chế độ xem, ghi quantity/price/conditions.
2. Từ PO history, mở GR và xác minh 100 EA, 5.000.000 VND.
3. Mở invoice đã có, kiểm tra 100 EA, 5.200.000 VND.
4. Mở FI document của invoice (nếu posted).
5. So GR/IR, price difference, AP và document references.
6. Xác minh 200.000 VND là variance dự kiến hay vượt tolerance.
7. Chỉ kết luận sau khi data owner xác nhận giá hợp đồng và policy.
~~~

**Không nhập lại invoice 5.200.000 VND** để chứng minh nó sẽ post. Trên PROD, tái hiện read-only qua chứng từ sẵn có; nếu cần thử posting, dùng QA với chứng từ giả lập và approval.

## 12. Tình huống C – Hai người thấy KPI FI khác nhau

### 12.1. Bộ dữ liệu giả lập độc lập

Query FI hiển thị **doanh thu thuần đã ghi sổ**, một ledger, cùng fiscal period **12/2026**, đơn vị **VND**, không có khác biệt currency/filters/hierarchy ngoài company-code scope:

| Company code | Số chứng từ | Doanh thu thuần |
|---|---:|---:|
| **C100** | **120** | **480.000.000 VND** |
| **C200** | **30** | **120.000.000 VND** |
| **Tổng** | **150** | **600.000.000 VND** |

User **U-FI-A** có quyền C100; user **U-FI-B** có quyền C100+C200. Cả hai dùng cùng một story/report, cùng key date và đều có quyền đọc các công ty được cấp.

| User | Scope hợp lệ | Số kỳ vọng |
|---|---|---|
| U-FI-A | C100 | **120 chứng từ, 480.000.000 VND** |
| U-FI-B | C100+C200 | **150 chứng từ, 600.000.000 VND** |

Chênh lệch quan sát **120.000.000 VND** và **30 chứng từ** có thể là **đúng theo authorization**. Để phân biệt, phải xem:

1. **User ID và scope quyền thực tại nguồn** chứ không chỉ screenshot report.
2. **Company code filter** do user nhập, user default hay quyền dữ liệu tự áp đặt.
3. **Identity ở connection** nếu report qua SAC/BW/CDS; dùng per-user SSO hay shared technical identity?
4. **Source query output** cho cùng principal, ledger, period, currency và source cut-off.
5. **SAC story/model/data access control** nếu đã nhập dữ liệu vào model.

**Trường hợp an ninh cần xử lý riêng:** U-FI-A chỉ được phép xem C100 nhưng một imported SAC model cho thấy cả C200. Đây có thể là **lỗi truy cập dữ liệu** ngay cả khi giá trị tổng 600 triệu là toán học đúng. Không gửi ảnh chụp chi tiết dữ liệu C200 vào ticket chung; chuyển kênh Security/Data Owner theo chính sách.

## 13. Tình huống D – Chứng từ thuộc kỳ cũ nhưng báo cáo thay đổi sau chốt

Một ca **độc lập**: có 10 chứng từ FI với tổng giá trị **80.000.000 VND** thuộc fiscal period **12/2026**, được tạo trên SAP ngày **05/01/2027** với posting date **31/12/2026** theo quy trình được phê duyệt. Báo cáo cuối kỳ xuất ngày **02/01/2027** chưa chứa các chứng từ đó. Báo cáo cùng scope chạy lại **06/01/2027** chứa thêm 10 chứng từ.

~~~text
Difference in later report = +10 posted documents
                             +80.000.000 VND
Potential explanation      = approved backposting after first snapshot
Need to confirm            = posting date, entry timestamp,
                             approval, ledger, report refresh,
                             fiscal year/period and document keys
~~~

Không vội sửa báo cáo cũ hoặc kết luận người chạy báo cáo sai. Phải kiểm tra **closing cut-off, posting period status, authorized reopen, accounting documents, report extraction time và sign-off lại**. Nếu 10 chứng từ đã có trước snapshot đầu nhưng bị lọc thiếu, nguyên nhân khác hoàn toàn: cần chứng cứ về input query/filters và thời gian sẵn có của dữ liệu.

## 14. Phân loại giả thuyết và chọn bằng chứng phân biệt

| Nhóm nghi vấn | Triệu chứng thường gặp | Phép kiểm chứng đầu tiên | Hướng bàn giao |
|---|---|---|---|
| **Selection/scope** | Tổng plant khác sloc; tổng C100+C200 khác C100 | Cố định cùng filters, organizational keys, stock type/ledger | Report owner / functional consultant |
| **Master data/configuration** | Tài khoản, valuation, đơn vị, ngày hiệu lực khác | Kiểm tra dữ liệu chủ, trạng thái và bản config áp dụng | Module owner, customizing với approval |
| **Transaction status** | Có PO nhưng không có GR; billing chưa chuyển FI | Xem posted/parked/blocked/reversed/cleared statuses | MM/SD/FI process owner |
| **Timing/cut-off** | Dashboard cũ, FI report thay sau kỳ chốt | Posting/entry dates, refresh, job, timezone, snapshots | Finance Close / integration |
| **Authorization/identity** | User A/B khác số hoặc bị từ chối | Role, organizational authorization, query identity, filters | Security + functional |
| **Conversion/aggregation** | Giá trị nhân 100, sai dấu, cộng trùng dòng | Currency/UoM/factor, grain, join, distinct doc keys | Reporting/model owner |
| **MM–FI valuation** | Quantity đúng nhưng giá trị/tài khoản khác | Material valuation, price control, FI document/account determination | MM/FI |
| **Interface/queue** | Nguồn posted nhưng đích chưa có | Message/job/queue ID, status, retry history, timestamp | Integration/Basis |
| **Physical inventory/warehouse** | Stock book khác thực đếm hoặc bin | WT/HU, count sheet, physical posting status | Warehouse/MM/EWM |
| **Business rule mismatch** | Người dùng kỳ vọng tính giá/thuế khác chính sách | Contract/specification, pricing/tax/ledger rule đã duyệt | Business owner/Finance |

**Mỗi giả thuyết phải có chứng cứ có thể bác bỏ.** Ví dụ “do phân quyền” chỉ được xác nhận khi cùng report/filters/snapshot, quyền A và B khác theo thiết kế, và kết quả tuân thủ đúng scope. Nếu không, tiếp tục điều tra thay vì kết thúc ticket.

### 14.1. Phân mức độ ưu tiên

Khi intake, lượng hóa:

- **Tác động tài chính:** số tiền/số lượng, kỳ báo cáo, có ảnh hưởng báo cáo đã phát hành hay không.
- **Tác động vận hành:** ngăn nhập hàng, xuất hàng, hóa đơn, sản xuất, đóng kỳ hoặc thanh toán hay chỉ ảnh hưởng hiển thị.
- **Phạm vi ảnh hưởng:** một user, một company code, nhiều plant, tất cả giao dịch hay chỉ một chứng từ.
- **Dữ liệu nhạy cảm:** sai lệch có khiến người dùng **xem dữ liệu không được phép** không.
- **Khả năng tái hiện và độ biến động:** tái hiện được mọi lần, ngắt quãng, theo job/queue hoặc sau lần đổi cấu hình.

Ví dụ **một người dùng không xem được báo cáo** và **một người dùng thấy dữ liệu ngoài quyền** là hai rủi ro khác nhau. Trường hợp lộ quyền dữ liệu cần xử lý theo quy trình an ninh, không chờ đủ các phép đối chiếu tài chính thông thường.

## 15. Bộ ca kiểm thử chức năng cho bước intake

Các ca sau là **tiêu chí kiểm thử quy trình thu thập và tái hiện**, không phải yêu cầu tạo/sửa chứng từ trên production. Dùng môi trường kiểm thử hoặc chứng từ display có sẵn; số trong các ca tham chiếu những tình huống độc lập của bài.

| Test ID | Tình huống | Tiêu chí PASS cho hồ sơ chẩn đoán |
|---|---|---|
| **TC01** | Báo cáo S001 = 75, toàn P100 = 110 | Ghi rõ sloc filter và giải thích 35 EA ở S002, không tạo stock adjustment |
| **TC02** | Hai báo cáo cùng plant nhưng khác stock type | Có stock-type breakdown và so cùng loại |
| **TC03** | IM 120 EA, kho 10 BOX với 1 BOX = 12 EA | Quy đổi UoM đúng; delta = 0 EA |
| **TC04** | Một ảnh là current stock, ảnh kia stock-at-date | Có cut-off, posting date và phương pháp tái tạo snapshot |
| **TC05** | User A/B dùng saved variants khác | Ghi tên variant, filters, user defaults; thử cùng filter được phép |
| **TC06** | User A/B có organizational authorization khác | Có phạm vi quyền hợp lệ và kết quả theo user thực, không dùng admin giả định |
| **TC07** | User A bị lỗi authorization | Có error text/time, user/principal và dấu vết trace hợp lệ; không thu credential |
| **TC08** | Job nền có dữ liệu khác dialog user | Có job user, execution timestamp, source filters và quyền thực thi |
| **TC09** | Một report lấy source FI, report khác lấy SD billing | Có KPI dictionary, trạng thái chuyển FI và document keys |
| **TC10** | PO = GR 5m, IR 5,2m | Ghi source documents, price control, tolerance, tax; không vội gắn nhãn SAP bug |
| **TC11** | MIRO blocked/parked thay vì posted | Báo cáo nêu rõ trạng thái chứng từ, không coi là AP đã vào G/L |
| **TC12** | Chứng từ FI bị reversal ở kỳ sau | Ghi cả original/reversal number, posting dates, fiscal periods |
| **TC13** | Late posting thuộc kỳ cũ | Có entry timestamp, posting date, extraction date và approval |
| **TC14** | Dữ liệu chỉ sai sau import/ETL | Có job ID, snapshot, load status, row count và source control total |
| **TC15** | Interface source posted nhưng đích thiếu | Có queue/message ID, timestamps và trạng thái; không post tay trùng |
| **TC16** | MM quantity đúng nhưng FI value khác | Có valuation area, price control, ledger, currency, FI docs |
| **TC17** | User SAC thấy company code ngoài quyền | Được phân loại security incident, bằng chứng tối thiểu hóa, route đúng owner |
| **TC18** | Report aggregation nhân đôi một document line | Có unique keys, count, measure/joins và phép so nguồn theo grain |
| **TC19** | Lỗi chỉ xảy ra một lần | Ghi NOT REPRODUCED YET, giữ timestamp/log và thay đổi liên quan |
| **TC20** | Reproduction cần một posting thật | Chuyển sang QA/simulation hoặc display; không thử trực tiếp trên PROD |
| **TC21** | Chứng từ dùng hai currency types/ledgers | Cặp giá trị so sánh được chuẩn hóa currency/ledger/translation date |
| **TC22** | Production order có xác nhận nhưng thiếu GI | Có production order, confirmation/backflush, material doc và order cost |
| **TC23** | QM lot đã usage decision nhưng stock chưa chuyển | Có UD, stock posting và material document riêng biệt |
| **TC24** | Incident đã xác nhận nguyên nhân | Có nguồn chứng cứ, expected vs actual, người duyệt fix và retest |

## 16. Bài thực hành độc lập và đáp án

Mỗi bài dùng **dữ liệu riêng biệt**, không cộng số hoặc trộn chứng từ của các bài với nhau. Nêu rõ **thông tin còn thiếu**, đừng suy đoán rằng một chênh lệch chắc chắn là lỗi hệ thống.

### Bài A – Phạm vi tồn kho

Người A thấy **RM-X01 = 90 EA** tại **P100/S001**, người B thấy **140 EA** tại **P100**. Kiểm tra stock source cho biết **S001 = 90 EA**, **S002 = 50 EA**; cùng unrestricted, cùng base UoM, cùng mốc thời gian.

**Yêu cầu:** tính observed delta A – B, xác định có thiếu hàng ở tổng plant không, liệt kê tối thiểu bốn trường selection cần ghi vào hồ sơ.

### Bài B – Chênh giá PO/IR

PO và GR của vật liệu **RM-X02** là **40 EA × 80.000 VND/EA**; invoice là **40 EA × 82.000 VND/EA**, không thuế, không foreign currency, standard price, đầy đủ quantity, giả định invoice đã được phép post theo cấu hình. Có người báo “SAP ghi dư 80.000”.

**Yêu cầu:** tính số PO/GR, invoice, variance; nêu ba nhóm chứng cứ phải xem trước khi kết luận có lỗi.

### Bài C – Khác quyền người dùng

Một query FI của cùng fiscal period cho **C100: 200.000.000 VND**, **C200: 70.000.000 VND**. USER-A chỉ được nguồn cấp C100, USER-B được C100+C200. USER-A thấy 200 triệu, USER-B thấy 270 triệu.

**Yêu cầu:** chênh lệch là bao nhiêu? Đây có mặc định là lỗi không? Nêu cách chứng minh theo đúng scope và quyền.

### Bài D – Ngày chốt báo cáo

Báo cáo kỳ 12 xuất **02/01/2027** có giá trị **1.200.000.000 VND**. Ngày **05/01/2027**, có ba chứng từ tổng **50.000.000 VND** được post vào kỳ 12 theo một yêu cầu hợp lệ; báo cáo chạy **06/01/2027** thành **1.250.000.000 VND**. Không có thay đổi khác.

**Yêu cầu:** xác định observed delta mới – cũ và dữ liệu nào chứng minh đây là thay đổi sau cut-off chứ không phải lỗi báo cáo.

### Đáp án tự đối chiếu

| Bài | Kết quả | Bằng chứng/diễn giải |
|---|---|---|
| **A** | **90 - 140 = -50 EA**; không có bằng chứng mất hàng vì **90 + 50 = 140 EA** | Ghi material, plant, storage location, stock type, base UoM và cut-off; cùng scope thì phải khớp |
| **B** | PO/GR = **3.200.000 VND**; invoice = **3.280.000 VND**; variance = **80.000 VND** | Kiểm PO price/conditions; invoice quantity/price/tolerance; FI GR/IR, price difference, valuation; chênh giá có thể hợp lệ |
| **C** | USER-B – USER-A = **70.000.000 VND** | Có thể đúng theo authorization; thử cùng source/query/key date/filter, xác nhận organizational scope và principal từng user |
| **D** | **1.250.000.000 - 1.200.000.000 = 50.000.000 VND** | Lấy original/report snapshot, posting date 12/2026, entry date 05/01, document IDs, phê duyệt và report extraction timestamp |

Nếu tài liệu nguồn không chứng minh được expected value hoặc trạng thái đã post, kết luận phù hợp là **cần bổ sung chứng cứ**, không tự “điền nguyên nhân” để hoàn thành phiếu.

## 17. Mẫu phiếu chẩn đoán có thể sao chép vào ticket

~~~text
INCIDENT_ID / Severity / Business owner / Functional owner:
TITLE: [object + symptom + environment]

OBSERVED_SYMPTOM:
  Actual value / count / error text / status:
  Expected value / approved source or rule:
  Difference formula with signed direction:
  Business impact and affected users:

ENVIRONMENT:
  System / tenant / client / landscape (DEV, QA, PROD):
  SAP release / GUI or Fiori app / T-code / report / query:
  User ID / role / principal / technical job ID:
  Identity and organizational authorizations (no credentials):
  First observed timestamp + timezone:
  Last known good timestamp:

ORGANIZATIONAL_SCOPE:
  Company code / plant / storage location / warehouse:
  Purchasing org / sales area / controlling area / cost object:
  Material / batch / vendor / customer / special stock / owner:
  Ledger / fiscal year-period / posting date / document date:
  Currency type / currency / UoM / stock type / KPI measure:
  Selection variant, prompts, report/story filters:

REPRODUCTION:
  Preconditions / sample document keys:
  Step 1:
  Step 2:
  Step 3:
  Expected:
  Actual:
  Reproduction state: ALWAYS / INTERMITTENT / NOT YET:
  QA versus PROD and safety precautions:

EVIDENCE:
  Source document IDs and statuses:
  Material / FI / warehouse / reporting document chain:
  Screenshot IDs with filters and timestamps:
  Error message ID / job / queue / query logs:
  Amount/quantity calculation and control totals:
  Redaction and approved storage location:

ANALYSIS:
  Hypotheses ranked, evidence for/against:
  Missing information and explicit next owner:
  Root cause confirmed? YES/NO:
  Approved remediation, risk and affected scope:
  Retest expected/actual and accounting reconciliation:
  Business sign-off / Security approval if relevant:
~~~

Đối với ticket chưa đủ dữ kiện, có thể dùng trạng thái **INTAKE INCOMPLETE** và yêu cầu chính xác trường còn thiếu; tránh dồn toàn bộ trách nhiệm cho người dùng bằng câu chung chung “gửi thêm screenshot”.

## 18. Checklist chấp nhận hồ sơ và bài học rút ra

| Tiêu chí | Hồ sơ đủ đạt khi |
|---|---|
| **Triệu chứng cụ thể** | Có actual, expected, đơn vị, chiều tính delta và nguồn expected |
| **Tái hiện** | Có precondition, hệ thống, app/transaction, filter, step và trạng thái trước/sau |
| **Người dùng** | Có user/principal, vai trò và effective organizational scope; không chứa credentials |
| **Tổ chức** | Company code/plant/sloc/sales area/controlling area phù hợp đã được xác định |
| **Thời gian** | Có timestamp + timezone, posting/document/entry dates, fiscal period và cut-off |
| **Chứng từ** | Có source→downstream document flow và trạng thái posted/parked/reversed/pending |
| **Đơn vị** | Currency/ledger/UoM, valuation/stock type, key date được chuẩn hóa |
| **Kiểm chứng giả thuyết** | Có phép thử phân biệt scope/authorization/time/model thay vì suy đoán |
| **An toàn** | Không post thử trên PROD, không nâng quyền hoặc ghi lại mật khẩu, bằng chứng được ẩn phù hợp |
| **Bàn giao** | Có root cause confirmed hoặc lý do chưa thể xác nhận, owner và hành động kế tiếp cụ thể |

**Ghi nhớ:**

- **Triệu chứng không phải nguyên nhân.** Một sai lệch được mô tả chính xác có thể hóa ra là hai phạm vi báo cáo hợp lệ.
- **Cùng material hoặc cùng company code chưa đủ:** phải khớp plant/sloc, stock type, batch/owner, ledger, currency, kỳ và trạng thái chứng từ.
- **Cùng thao tác chưa chắc cùng kết quả** khi user, variant, data authorization, SSO principal hoặc snapshot khác nhau.
- **Ngày chứng từ, posting date, entry timestamp và thời điểm người dùng mở report** là các thông tin độc lập cần lưu.
- **Bằng chứng chất lượng** gồm số chứng từ, filter, message ID, timestamp, log và expected rule có thể kiểm tra, không chỉ một ảnh chụp kết quả.
- Với **SAP_FUNCTIONAL**, hồ sơ tốt cho phép truy **dữ liệu chủ → chứng từ nghiệp vụ → material/accounting document → FI/CO và báo cáo**, xác định sai lệch ở đúng tầng trước khi phê duyệt bất kỳ thay đổi nào.
