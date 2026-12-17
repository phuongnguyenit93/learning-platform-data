# So sánh phạm vi Oracle Fusion Cloud ERP và NetSuite với yêu cầu mẫu dựa trên tài liệu đúng phiên bản

> **Chương:** Lab và đối chứng  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.
>
> **Mốc tài liệu đối chứng:** 15/12/2026. Dùng bộ tài liệu **Oracle Fusion Cloud Applications 26D** (Financials, Procurement và — khi yêu cầu kho — Supply Chain & Manufacturing) và **NetSuite 2026.2**. Release Notes NetSuite 2026.2 ghi ngày chỉnh sửa **14/12/2026**. Các nhận xét trong bài chỉ áp dụng trong phạm vi phiên bản, tài liệu, cấu hình và quyền sử dụng được nêu; phải xác minh lại khi triển khai cho khách hàng cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Đặt các yêu cầu ERP mẫu thành **tiêu chí kiểm tra được**, phân biệt yêu cầu nghiệp vụ, dữ liệu, tích hợp, phân quyền và bằng chứng nghiệm thu.
2. Tra cứu đúng **sản phẩm, offering/phân hệ, bản phát hành và ngày cập nhật** để tránh gán chức năng của sản phẩm khác hoặc phiên bản khác cho phương án đang chọn.
3. Dựng **ma trận đối chứng Oracle Fusion Cloud ERP – NetSuite** có đường dẫn tài liệu, điều kiện bật tính năng, phạm vi license và câu hỏi chưa được chứng minh.
4. Phân loại kết quả thành **có tài liệu chứng minh khả năng nền, cần cấu hình/giải pháp khác, cần PoC, hoặc chưa đủ bằng chứng**, tránh biến nhận định trên giấy thành cam kết triển khai.
5. Thiết kế lab kiểm tra các luồng **P2P, tồn kho đa địa điểm, khóa kỳ, bảo mật, chuyển dữ liệu và tích hợp**, rồi chuyển kết quả vào fit-gap, RFP và kế hoạch SIT/UAT.

## 2. Hiểu đúng hai đối tượng đem so sánh

### 2.1. Không đồng nhất tên thương mại với toàn bộ phạm vi mua được

**Oracle Fusion Cloud ERP** là tên nhóm giải pháp doanh nghiệp; trong tài liệu 26D, phạm vi **Financials** bao gồm General Ledger, Payables, Receivables, Cash Management, Fixed Assets, Financial Reporting…; phạm vi **Procurement** thuộc một offering riêng có requisition, purchase order, quản lý nhà cung cấp và các cấu hình mua hàng. **Inventory Management** được hướng dẫn ở **Oracle Supply Chain & Manufacturing 26D**, với offering *Manufacturing and Supply Chain Materials Management*, không được mặc định coi đã được mua chỉ vì đã chọn gói có nhãn “ERP”. [O1], [O2], [O3]

**NetSuite** có tài liệu Applications Suite chung cho tài chính, mua hàng, đơn bán, quản lý tồn kho, phân tích, quy trình phê duyệt và tích hợp. Tuy nhiên **NetSuite OneWorld**, **Multi-Location Inventory**, **SuiteFlow**, các SuiteApp và một số khả năng chuyên sâu phụ thuộc tính năng được kích hoạt, quyền, edition, hợp đồng hoặc gói bổ sung. Danh sách feature trong tài liệu **không chứng minh** tài khoản đang thử nghiệm có quyền sử dụng tính năng. [N1], [N2], [N3], [N4]

So sánh công bằng đòi hỏi ít nhất ba lớp:

| Lớp | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| **Năng lực sản phẩm theo tài liệu** | Sản phẩm hoặc offering phù hợp có mô tả chức năng nào ở bản phát hành xét tới? | Tài liệu chính thức có tên sản phẩm và phiên bản |
| **Phạm vi được cấp phép/kích hoạt** | Tính năng ấy có nằm trong bản chào giá, hợp đồng, tenant và role khách hàng được dùng không? | BOM/quote, hợp đồng, ảnh màn hình phiên bản, feature list của tenant |
| **Đáp ứng yêu cầu cụ thể** | Sau cấu hình, tính năng có chạy đúng quy tắc của doanh nghiệp trên dữ liệu và vai trò thật không? | Demo theo kịch bản, PoC, log, kết quả đối soát, biên bản fit-gap |

**Tài liệu hỗ trợ một khả năng nền không tương đương kết luận “đạt 100% yêu cầu”.** Ngược lại, không tìm thấy chức năng trong một trang giới thiệu chưa đủ để kết luận sản phẩm không hỗ trợ.

### 2.2. Kiểm tra bản phát hành trước khi nghiên cứu tính năng

- Với **Oracle Fusion**, ghi mã quarterly update (**26D**) ở từng tài liệu Financials/Procurement/SCM; xác nhận **tenant thử nghiệm thực tế đang ở bản nào**, các opt-in và các feature được bật. Một tính năng trong tài liệu 26D chưa chắc đã có trên tenant ở bản cũ hoặc chưa bật offering.
- Với **NetSuite**, trang Release Notes **2026.2** được chỉnh sửa ngày **14/12/2026** và nêu rõ bản cập nhật chỉ khả dụng sau khi account được nâng cấp; có tính năng/SuiteApp cần mua bổ sung. Ghi phiên bản hiển thị ở cuối trang Home của tài khoản thực tế. NetSuite còn có **monthly releases** và **SuiteApp releases** với lịch phát hành riêng. [N1]
- Với các trang **NetSuite Help Center** thường xuyên cập nhật nhưng không đóng dấu version trong chính URL, ghi **trang, ngày truy cập, phiên bản tài khoản kiểm thử và bản release notes tham chiếu**. Không suy ra mọi mô tả trên trang Help đã hoạt động trong mọi account 2026.2.
- Với hai nhà cung cấp, **hợp đồng và môi trường khách hàng có thể khác** tài liệu tổng quát. Kết quả lab phải ghi trạng thái xác minh chứ không tuyên bố đã triển khai khi chưa có tenant để thử.

## 3. Nguồn đối chứng chính thức và quy tắc trích dẫn

Các mã nguồn dưới đây được dùng trong bảng so sánh; URL đầy đủ có tại **mục 15**.

| Mã | Loại nguồn | Phạm vi bằng chứng | Cách sử dụng đúng |
|---|---|---|---|
| **O1** | Oracle Financials 26D — Overview of Implementing Financials | Ledger, Payables, Receivables, Financial Reporting, Intercompany, thanh toán | Xác nhận **nhóm chức năng/thiết lập**, không suy ra hợp đồng đã gồm mọi option |
| **O2** | Oracle Procurement 26D — Implement Procurement | Requisition, PO, sourcing, nhà cung cấp, supplier portal | Chỉ áp dụng khi **Procurement offering** nằm trong phương án |
| **O3** | Oracle SCM 26D — Implementing Inventory Management | Kho, đếm tồn, di chuyển, subinventory, locator, lô/serial | Thuộc tài liệu **SCM**, cần xác minh phạm vi cung cấp bổ sung |
| **O4** | Oracle Financials 26D — FBDI | Danh sách đối tượng Financials nhập bằng tệp | Chứng minh **kênh nhập**, không tự suy ra kênh xuất |
| **O5** | Oracle Procurement 26D — Integration Playbook FBDI | Cơ chế nạp ngoài vào Procurement, lưu ý thay template giữa các release | Kiểm tra đúng template 26D, import lỗi và đối soát |
| **O6** | Oracle Financials/Procurement 26D — APIs | Danh mục REST/SOAP, đối tượng, tích hợp | Kiểm tra endpoint, version, quyền và phạm vi API thực tế |
| **N1** | NetSuite **2026.2 Release Notes**, sửa 14/12/2026 | Thay đổi so với kỳ trước; điều kiện nâng version | Mốc bản phát hành, không dùng thay hướng dẫn cấu hình |
| **N2** | NetSuite — SuiteFlow approval workflows | Workflow duyệt giao dịch, SuiteApps chuẩn hoặc tùy chỉnh | Xác minh bật SuiteFlow, vai trò, quy tắc từng chứng từ |
| **N3** | NetSuite — Inventory/Multi-Location Inventory | Tracking kho, địa điểm, chuyển kho, các feature phụ thuộc | Phải kiểm tra feature đã bật trong tenant |
| **N4** | NetSuite — OneWorld setup | Subsidiary, tổ chức đa pháp nhân, intercompany | Không coi OneWorld đã có khi chưa xác nhận edition/hợp đồng |
| **N5** | NetSuite — CSV Import Assistant | Nạp dữ liệu qua CSV theo loại record và mapping | Chỉ chứng minh **import**, phải xem record type và giới hạn |
| **N6** | NetSuite — REST Supported Records | Danh sách record có thể thao tác qua REST | Không tự khẳng định mọi field/operation được hỗ trợ |
| **N7** | NetSuite — SuiteAnalytics Workbook/Saved Search | Phân tích và báo cáo theo record/dataset | Kiểm tra chỉ tiêu, permission, join và lịch cập nhật |
| **N8** | NetSuite — System Notes/Transaction Audit Trail | Dấu vết chỉnh sửa record/giao dịch | Kiểm tra phạm vi log, phiên bản System Notes, quyền xem |
| **N9** | NetSuite 2026.2 — Vendors, Purchasing, and Receiving | Payment Runs và cập nhật Bill Capture | Minh họa cách so **thay đổi đúng kỳ** và quyền sử dụng |
| **N10** | NetSuite — Manage Accounting Periods | Khóa/mở kỳ, Period Close Checklist, quyền theo loại giao dịch | Kiểm tra feature/role và trạng thái kỳ trong tenant |

### 3.1. Bằng chứng phải đủ chi tiết để tái kiểm tra

Mỗi khẳng định trong hồ sơ lựa chọn nên ghi:

~~~text
Requirement ID
  -> Sản phẩm / offering / module
  -> Phiên bản phần mềm và trạng thái nâng cấp tenant
  -> Link tài liệu + tiêu đề mục + ngày tra cứu
  -> Đoạn bằng chứng về khả năng/giới hạn
  -> Tính năng cần bật / role / license / SuiteApp / tích hợp
  -> Kịch bản demo hoặc PoC
  -> Kết quả thực tế, file/log, người xác minh
  -> Trạng thái fit-gap và quyết định
~~~

Không sử dụng video quảng bá hay trang thông tin phiên bản không rõ để kết luận về một yêu cầu kiểm soát trọng yếu. Tài liệu kỹ thuật có thể chứng minh **hệ thống có cách thực hiện**, nhưng kết quả demo và kiểm thử mới chứng minh **cách thực hiện ấy thỏa yêu cầu khách hàng**.

## 4. Bộ yêu cầu mẫu của doanh nghiệp

> **Tình huống hoàn toàn giả định:** Công ty An Phú là doanh nghiệp phân phối có **một pháp nhân**, **hai kho**, **80 người dùng ERP**, khoảng **600 PO/tháng**, **900 hóa đơn mua/tháng** và **4.000 mã hàng**. Hệ thống mua hàng hiện tại, kho và kế toán đang rời nhau. Giai đoạn 1 cần P2P, tồn kho và tài chính, tích hợp với ứng dụng vận tải ngoài ERP. Doanh nghiệp có kế hoạch **cân nhắc thêm pháp nhân thứ hai sau giai đoạn 1**, chưa đưa đa pháp nhân vào nghiệm thu đợt đầu. Số liệu chỉ để luyện đánh giá, không đại diện khách hàng thật hoặc khả năng xử lý đã được kiểm thử của sản phẩm.

**Định nghĩa yêu cầu:** Yêu cầu không chỉ nêu tên phân hệ, mà mô tả **đầu vào, quy tắc, nhóm người dùng, ngoại lệ, dữ liệu đầu ra và điều kiện PASS**. Với các yêu cầu có phụ thuộc module/edition, kết quả hợp lệ có thể là “cần offering bổ sung” hoặc “chưa chứng minh”.

| ID | Yêu cầu cần kiểm tra | Mức ưu tiên | Điều kiện nghiệm thu mẫu |
|---|---|---|---|
| **R01** | GL/AP/AR, hạch toán liên kết và khóa kỳ | **Bắt buộc** | Hóa đơn nhà cung cấp ghi đúng AP; hóa đơn bán ghi AR; tổng số liệu đối chiếu với GL; người không có quyền không sửa kỳ đã khóa |
| **R02** | Đề nghị mua và PO có phê duyệt theo cấp/hạn mức | **Bắt buộc** | Người mua tạo PR; PO vượt mức phải được người có quyền duyệt trước khi phát hành; có từ chối/ủy quyền có kiểm soát |
| **R03** | Nhận hàng từng phần và đối chiếu đơn mua–nhận hàng–hóa đơn | **Bắt buộc** | Một PO nhận hai đợt; hóa đơn lệch giá bị gắn cờ và không đi tiếp trái chính sách; chứng từ có thể truy vết |
| **R04** | Quản lý tồn theo hai kho, điều chuyển và kiểm kê | **Bắt buộc** | Biết tồn theo kho, chuyển kho không nhân đôi tồn, xử lý chênh lệch có quyền và dấu vết |
| **R05** | Phân tách quyền và truy vết điều chỉnh | **Bắt buộc** | Người tạo không tự duyệt ngoại lệ bị cấm; ghi nhận người, thời gian, nội dung trước/sau |
| **R06** | Di chuyển dữ liệu đầu kỳ và chứng từ mở | **Bắt buộc** | Nạp 4.000 mã hàng, đối chiếu master/PO mở/AP mở; lỗi import được báo và sửa có kiểm soát |
| **R07** | Kết nối hệ thống vận tải, giám sát lỗi và retry | **Bắt buộc** | Nhận/gửi dữ liệu giao hàng qua giao diện được hỗ trợ; không tạo trùng khi gửi lại; có báo cáo đối soát |
| **R08** | Báo cáo tồn kho, công nợ và giao dịch theo đơn vị/kho | **Bắt buộc** | Cùng bộ lọc kỳ, kho và quyền cho báo cáo; tổng số liệu khớp chứng từ nguồn |
| **R09** | Mở rộng đa pháp nhân và giao dịch nội bộ | **Giai đoạn sau** | Nếu được phê duyệt: hai pháp nhân có báo cáo riêng, kiểm tra giao dịch liên công ty và quyền theo đơn vị |
| **R10** | Luồng bán hàng–giao hàng–ghi công nợ xuyên suốt | **Phạm vi cần xác nhận** | Kiểm tra Sales Order → fulfillment → invoice → AR với thông tin vận tải |
| **R11** | Thuế, hóa đơn và báo cáo theo pháp luật áp dụng | **Bắt buộc theo địa bàn** | Có thiết kế được Finance/pháp lý chấp thuận, kiểm thử biểu mẫu/dữ liệu và chứng từ |
| **R12** | Nhóm chi trả nhà cung cấp với duyệt trước khi tạo thanh toán | **Tùy chọn** | Gom các khoản đủ điều kiện, kiểm tra tổng tiền, duyệt nhóm và sinh giao dịch thanh toán |

Trong bài thực hành, **R09 chưa phải cam kết giai đoạn 1**, R10 cần làm rõ liệu doanh nghiệp mua thêm chức năng quản lý đơn bán/giao nhận; R11 không thể được chấm đạt chỉ bằng tên phân hệ mà cần xác định quốc gia, kỳ hiệu lực pháp luật, chứng từ và giải pháp bản địa hóa.

## 5. Ma trận so sánh khả năng nền theo tài liệu đúng phiên bản

**Quy ước trạng thái:**

- **DOC** = Tài liệu chính thức nêu khả năng hoặc thành phần liên quan, **chưa kiểm tra yêu cầu cụ thể**.
- **ADD** = Cần xác nhận/bổ sung offering, edition, feature, SuiteApp hoặc module liên quan.
- **POC** = Phải thực hiện demo hoặc proof of concept mới kết luận fit.
- **OPEN** = Chưa đủ bằng chứng để đưa ra nhận định; hỏi nhà cung cấp.

Một ô có thể chứa nhiều trạng thái, ví dụ **DOC + ADD + POC**. Không dùng DOC như điểm đạt nghiệm thu.

| ID | Oracle Fusion 26D: bằng chứng/điều kiện | NetSuite 2026.2: bằng chứng/điều kiện | Kết luận ở mức tài liệu |
|---|---|---|---|
| **R01** | **DOC + POC.** Financials có GL, Payables, Receivables và thiết lập báo cáo, quyền/kỳ cần thử [O1] | **DOC + POC.** Tài liệu kế toán, AP/AR và Period Close Checklist; xem quyền đóng kỳ thực tế [N6], [N7], [N10] | Cả hai có nhóm chức năng nền; **chưa xác nhận quy tắc khóa kỳ của An Phú** |
| **R02** | **DOC + ADD + POC.** Procurement offering có requisition, PO và cấu hình approval [O2] | **DOC + POC.** SuiteFlow/Approval Routing, workflow chuẩn có thể là SuiteApp; cần kiểm tra bật tính năng và kịch bản [N2] | Cả hai cần demo chính sách phân cấp/SoD; riêng Oracle phải chốt offering Procurement |
| **R03** | **DOC + ADD + POC.** Phối hợp Procurement, Inventory/Receiving và Payables; kiểm thử nhận một phần, tolerance [O1]–[O3] | **DOC + POC.** Purchase Order, Item Receipt, Vendor Bill là record; cần thử matching, ngưỡng và quyền theo feature [N3], [N6] | **Không kết luận tự động đáp ứng three-way match** khi chưa thử cấu hình và điều kiện license |
| **R04** | **DOC + ADD + POC.** Inventory thuộc Supply Chain & Manufacturing 26D; có kho, kiểm kê, di chuyển [O3] | **DOC + ADD + POC.** Multi-Location Inventory và các tính năng phụ thuộc cần bật [N3] | Có khả năng nền về tồn theo kho; **phải kiểm chứng module/feature được mua** |
| **R05** | **DOC + POC.** Tài liệu cấu hình quyền, workflow/audit thuộc Financials và Procurement; kiểm tra actor, role/SoD [O1], [O2] | **DOC + POC.** Role/permission, SuiteFlow và System Notes/Audit Trail [N2], [N8] | Audit trail **không tự động chứng minh** SoD được cấu hình đúng |
| **R06** | **DOC + POC.** Financials/Procurement có FBDI dùng để nhập theo đối tượng; template thay đổi theo release [O4], [O5] | **DOC + POC.** Import Assistant nhận CSV và mapping theo loại record; kiểm tra danh sách record/giới hạn [N5] | Cả hai có cơ chế nhập; kiểm thử số dư/chứng từ mở và **khả năng xuất** là bài riêng |
| **R07** | **DOC + POC.** Financials/Procurement có danh mục REST và công nghệ tích hợp; endpoint tùy đối tượng [O6] | **DOC + POC.** REST supported records, SuiteCloud và các điều kiện quyền/operation [N6] | **Chưa xác nhận** giao diện vận tải của An Phú, retry, quota, idempotency và SLA |
| **R08** | **DOC + POC.** Financial Reporting Center và các công cụ báo cáo Financials [O1] | **DOC + POC.** SuiteAnalytics Workbook/Saved Search [N7] | Kiểm chứng chỉ tiêu, dữ liệu kho, phân quyền và khả năng join |
| **R09** | **DOC + POC.** Financials có cấu hình enterprise structures và Intercompany [O1] | **DOC + ADD + POC.** NetSuite OneWorld và subsidiary/intercompany [N4] | Thuộc đợt sau; cần tách giá/giai đoạn triển khai và số pháp nhân |
| **R10** | **ADD + POC.** Order fulfillment cần khảo sát **Oracle SCM/Order Management** liên quan, không suy ra từ Financials [O3] | **DOC + POC.** NetSuite có Sales Order, Item Fulfillment và AR trong hệ thống record [N6] | Xác định rõ gói chức năng bán/giao hàng trước khi chấm điểm |
| **R11** | **OPEN + POC.** Chỉ thấy cấu hình thuế chung trong Financials; tính phù hợp pháp luật phải xác minh theo nước/kỳ [O1] | **OPEN + POC.** Cần xác minh SuiteTax/bản địa hóa, edition, SuiteApp, tích hợp chứng từ [N1], [N6] | **Không phương án nào được chấm PASS** chỉ từ nguồn tổng quát |
| **R12** | **OPEN + POC.** Financials có Payments, nhưng chưa đối chứng một luồng tương đương với yêu cầu mẫu [O1] | **DOC + POC.** Release Notes 2026.2 mô tả Payment Runs trong AP; cần tenant đúng 2026.2 [N9] | Đây là **ví dụ đặc thù phiên bản**, chưa đủ căn cứ kết luận bên nào ưu việt |

**Lưu ý diễn giải:** Các ghi nhận “DOC” ở bảng chỉ nói rằng **tài liệu nhà cung cấp có mô tả năng lực liên quan**. Chúng không phải kết quả kiểm thử, chứng nhận tương thích hay bảng xếp hạng thương mại. Mục tiêu của lab là học cách **hỏi đúng và giữ bằng chứng**.

## 6. Những điểm khác biệt về phạm vi dễ bị đọc sai

### 6.1. Financials không tự bao gồm mọi nghiệp vụ kho và bán hàng

Oracle Financials 26D mô tả GL, Payables, Receivables, Cash Management, Reporting, tài sản và các đối tượng tài chính [O1]. Oracle Inventory Management 26D lại nằm trong tài liệu **Supply Chain & Manufacturing**, với offering tương ứng [O3]. Khi cần P2P có nhận hàng, quản lý vị trí kho và điều chuyển, phải xác minh **tập hợp offering đã mua**, điểm tích hợp và phân công chịu trách nhiệm của từng luồng. Khi cần O2C với xuất/giao hàng và quản lý đơn, phải làm rõ thêm thành phần Order Management/SCM, không coi Financials mặc nhiên đáp ứng toàn bộ R10.

Ở NetSuite, khả năng **Multi-Location Inventory** được mô tả như một feature cần bật, với các phụ thuộc như Inventory, Locations, Advanced Shipping và Advanced Receiving [N3]. Cần kiểm tra tài khoản và cấu hình thật. Không suy ra hai phương án có cách thiết lập kho hoặc cấu trúc chứng từ giống nhau chỉ vì cả hai hỗ trợ nhiều địa điểm.

### 6.2. Workflow có sẵn không đồng nghĩa chính sách phê duyệt đã được chứng minh

Oracle Procurement có cấu hình approval; NetSuite cung cấp SuiteFlow và các workflow chuẩn dưới dạng SuiteApps cho một số loại giao dịch [O2], [N2]. Nhưng các câu hỏi sau vẫn mở:

- Một PO vượt hạn mức có bị **chặn phát hành** trước khi được người có quyền duyệt không?
- Có chặn người tạo tự duyệt trong mọi trường hợp yêu cầu phân tách nhiệm vụ không?
- Có ủy quyền nghỉ phép, điều kiện theo pháp nhân/kho, hạn mức và bằng chứng audit không?
- Thay giá sau duyệt có yêu cầu duyệt lại không? Nhận hàng trước duyệt được xử lý ra sao?

**Câu trả lời phải đến từ PoC đúng phiên bản, đúng role và đúng dữ liệu mẫu**, không từ việc nhìn thấy nút Approve.

### 6.3. Import, API và export là ba phép kiểm khác nhau

Oracle Procurement 26D mô tả **FBDI là kênh inbound** để nạp dữ liệu theo template, đồng thời lưu ý **template có thể thay giữa các lần cập nhật** [O5]. NetSuite **CSV Import Assistant** cũng hỗ trợ nạp dữ liệu theo loại record và field mapping [N5]. Hai nguồn này **không chứng minh** có thể xuất toàn bộ lịch sử giao dịch, file đính kèm và dấu vết phê duyệt để thay giải pháp.

Ngược lại, việc tài liệu API có một record không chứng minh mọi field/operation đều xuất được, tốc độ đủ cho cutover, hay các quyền cần thiết đã được cấp. Với R06 và R07 phải thiết kế **bài thử nhập, bài thử giao diện và bài thử xuất độc lập**. [O6], [N6]

### 6.4. Số phiên bản cần đi cùng thời điểm áp dụng

Tài liệu **NetSuite 2026.2** mô tả **Payment Runs** là loại giao dịch mới thuộc AP, đồng thời nói tính năng trong release notes chỉ khả dụng **sau khi account lên đúng version** [N1], [N9]. Vì vậy chỉ được đưa R12 vào phương án thử nghiệm nếu màn hình tài khoản xác nhận đã lên 2026.2. Đối với Oracle 26D, phải đối chiếu tenant quarterly update và các lựa chọn bật chức năng tương ứng. Các tài liệu “What's New” và release notes có thể cập nhật sau ngày lập ma trận; cần lưu phiên bản cùng mốc kiểm tra.

## 7. Thiết kế lab: biến yêu cầu thành bài thử có kết quả quan sát được

### 7.1. Chuẩn bị phòng lab

Tối thiểu cần hai tenant **được cấp phép hợp lệ** hoặc môi trường demo do nhà cung cấp cung cấp, người được quyền thao tác, bản chào chức năng và dữ liệu minh họa không chứa dữ liệu cá nhân thật. Trước khi so kết quả, ghi:

| Thông tin | Oracle Fusion Cloud ERP | NetSuite |
|---|---|---|
| Version kỳ vọng theo bài | 26D | 2026.2 |
| Version nhìn thấy trên tenant | Điền khi thực hiện | Điền khi thực hiện |
| Offering/module được cấp phép | Financials, Procurement, SCM… ghi chính xác | Finance, Inventory, OneWorld, SuiteApps… ghi chính xác |
| Feature/opt-in đã bật | Checklist và ảnh cấu hình thực tế | Enable Features và SuiteApp đã cài |
| Role của người thử | Buyer, AP, Controller, Warehouse, Admin | Buyer, AP, Controller, Warehouse, Admin |
| Tài liệu và mốc tham chiếu | Link tài liệu 26D, ngày đọc | Link Help + Release Notes 2026.2, ngày đọc |
| Kết quả demo | PASS / FAIL / PARTIAL / NOT TESTED | PASS / FAIL / PARTIAL / NOT TESTED |

**Không có tenant thì không gán PASS.** Trong bài này chưa kết nối hoặc thao tác trên bất kỳ tenant Oracle/NetSuite nào; các kịch bản dưới đây là **đề kiểm chứng**, còn ma trận ở mục 5 là **bằng chứng tài liệu**.

### 7.2. Bộ dữ liệu giao dịch cho lab P2P

Đặt một nhà cung cấp **SUP-001**, một mặt hàng **ITEM-001**, hai kho **WH-HN** và **WH-BD**. Tất cả số tiền là VND **trước thuế**; bỏ qua phí vận chuyển, chiết khấu và khác biệt tiền tệ trong bài tính nhỏ này.

| Dữ kiện | Giá trị |
|---|---|
| Đơn mua PO-001 | 100 đơn vị ITEM-001 |
| Đơn giá PO | 125.000 VND/đơn vị |
| Tổng giá trị PO | 12.500.000 VND |
| Ngưỡng chênh lệch đơn giá được xử lý tự động | Tối đa **1%** của giá trị PO, theo chính sách **giả định** |
| Nhận hàng đợt 1 | 60 đơn vị vào WH-HN |
| Nhận hàng đợt 2 | 40 đơn vị vào WH-BD |
| Hóa đơn BILL-001 | 100 đơn vị × 127.000 VND = **12.700.000 VND** |
| Chênh lệch hóa đơn so với PO | **200.000 VND = 1,6%**, vượt ngưỡng 1% |
| Người tạo và người phải duyệt | Buyer U-MUA; người duyệt độc lập U-DUYET |

Kết quả nghiệp vụ mong đợi: có đủ chứng từ cho hai lần nhận; tổng nhận = **100**, số lượng còn mở của PO bằng **0** sau đợt 2; hóa đơn có chênh lệch **vượt ngưỡng** phải vào quy trình phê duyệt/giữ theo chính sách. Không cho tự động ghi AP trái quy tắc. Sau khi được người có thẩm quyền phê duyệt, hệ thống ghi nhận hóa đơn và bút toán theo **thiết kế kế toán đã chốt**; không áp đặt một cách hạch toán giá chênh lệch duy nhất cho hai sản phẩm.

### 7.3. Kịch bản POC-01 — Phê duyệt mua và SoD

**Tiền điều kiện:** Buyer chỉ có quyền tạo yêu cầu/PO; Approver có quyền duyệt đúng hạn mức; luồng yêu cầu kiểm tra là loại giao dịch phải duyệt.

1. Buyer tạo PR/PO ở trạng thái chưa duyệt, thử phát hành.
2. Buyer thử tự duyệt giao dịch do chính mình tạo.
3. Approver hợp lệ duyệt; kiểm tra thời điểm, trạng thái và dấu vết.
4. Sửa giá sau duyệt hoặc hủy/đổi loại chứng từ; kiểm tra điều kiện duyệt lại.
5. Thử trường hợp người duyệt vắng mặt và ủy quyền **có giới hạn thời gian**.

**Tiêu chí quan sát:** người thiếu quyền bị chặn; quy tắc độc lập và hạn mức được áp dụng; việc sửa sau duyệt không âm thầm vượt kiểm soát; log chứa actor, thời điểm, trước/sau và lý do khi có. Nếu chỉ thấy màn hình duyệt nhưng chưa thử bằng hai tài khoản khác nhau, kết quả tối đa là **PARTIAL**.

### 7.4. Kịch bản POC-02 — Nhận hàng hai đợt và hóa đơn lệch giá

1. Nhập PO-001 và phát hành theo luồng đã duyệt.
2. Nhận 60 đơn vị vào WH-HN, xác nhận PO còn mở 40.
3. Nhận 40 đơn vị vào WH-BD; xác nhận tổng nhận 100, không nhân đôi.
4. Nhập BILL-001 trị giá 12.700.000 VND, lệch giá 1,6% so với PO.
5. Kiểm tra cảnh báo/chặn, quyền duyệt lệch, lưu dấu vết và trạng thái ghi AP.
6. Làm thêm case hóa đơn **khớp** và case hóa đơn đến **trước khi nhận hàng** để kiểm tra nhánh hợp lệ.

**Tiêu chí quan sát:** chứng từ PO–nhận hàng–hóa đơn truy vết được; lệch giá có hành vi đúng cấu hình; đối soát kết quả hàng nhận, công nợ và GL theo quy tắc đã xác nhận. Nếu Oracle cần Procurement + SCM + Financials hoặc NetSuite cần feature nhận hàng, nhà cung cấp phải chỉ rõ **phần đã cấp phép** trước khi chấm.

### 7.5. Kịch bản POC-03 — Hai kho, chuyển kho và kiểm kê

Sau POC-02, dữ liệu tồn thử nghiệm riêng của ITEM-001 là **60 đơn vị ở WH-HN** và **40 đơn vị ở WH-BD**. Thực hiện một lệnh điều chuyển **25 đơn vị WH-HN → WH-BD** và hoàn tất nhận chuyển theo quy trình được cấu hình.

| Kho | Trước điều chuyển | Sau khi điều chuyển hoàn tất | Kiểm tra |
|---|---:|---:|---|
| WH-HN | 60 | **35** | Trừ 25 đúng nguồn |
| WH-BD | 40 | **65** | Cộng 25 đúng đích |
| **Tổng** | **100** | **100** | Không tạo/mất số lượng |

Cần kiểm thử riêng **trạng thái đang vận chuyển** nếu quy trình có in-transit, tránh kết luận sai khi chứng từ chưa hoàn tất. Thêm kiểm kê 1 kho, điều chỉnh sai lệch giả định 2 đơn vị và xác nhận chỉ người có quyền mới được phê duyệt chứng từ điều chỉnh; quyền truy cập và log phải đáp ứng chính sách.

### 7.6. Kịch bản POC-04 — Nhập liệu và đối soát chuyển đổi

**Bộ nạp mẫu riêng** gồm 4.000 mã hàng, 150 nhà cung cấp, 120 PO còn mở và danh sách AP mở đã có giá trị/tiền tệ được chốt. Cần chuẩn hóa mã, đơn vị tính, pháp nhân và kho trước khi nạp.

1. Chọn mẫu bảng mapping, phiên bản template/import assistant đúng release.
2. Nhập master data, kiểm tra cảnh báo thiếu trường/định dạng; sửa bản ghi lỗi có kiểm soát.
3. Nạp PO/AP mở theo **loại record và quy trình được tài liệu hỗ trợ**.
4. So số bản ghi nguồn–đích, trạng thái còn mở, số lượng chưa nhận, tiền tệ và tổng công nợ.
5. Thử nạp lại cùng dữ liệu, kiểm tra có ghi trùng hoặc bị chặn theo thiết kế.
6. Thử **xuất** dữ liệu chủ/giao dịch và đọc ngoài hệ thống bằng công cụ độc lập.

**Tiêu chí quan sát:** không có chênh lệch trọng yếu chưa giải thích; mỗi lỗi nạp có cách sửa và người xác nhận; có cơ chế truy cập dữ liệu đã lưu và danh mục đối tượng xuất được. **FBDI/CSV Import là chứng cứ về nhập liệu**, còn bước 6 là **bài kiểm độc lập về xuất/portability**.

### 7.7. Kịch bản POC-05 — Tích hợp hệ thống vận tải

Giả định một chứng từ giao hàng có **source ID = SHIP-001**. Ứng dụng vận tải gửi cùng thông điệp có ID này **10 lần** do timeout/phát lại; đây là thử nghiệm sự cố, không phải 10 lệnh giao hàng độc lập.

**Tiêu chí quan sát:**

- ERP ghi nhận đúng **một giao dịch nghiệp vụ** tương ứng SHIP-001 theo quy tắc idempotency được hai bên thống nhất.
- Log kỹ thuật vẫn ghi nhận các lần gửi/nhận, lỗi, retry và correlation ID.
- Người vận hành nhìn được hàng đợi/giao dịch treo và có phương án xử lý, đối soát nguồn–đích.
- Thời gian, giới hạn API, quyền truy cập và xử lý lỗi có tài liệu/bằng chứng phù hợp; không dùng một thử nghiệm 10 thông điệp để suy ra chịu được tải sản xuất.

## 8. Từ kết quả lab sang fit-gap và quyết định lựa chọn

### 8.1. Phân biệt mức độ xác thực

| Mức | Diễn giải | Được phép kết luận |
|---|---|---|
| **E0 — Chưa có nguồn** | Tên tính năng trong lời chào hoặc chưa tra được tài liệu | **OPEN**, cần chứng cứ |
| **E1 — Tài liệu chính thức** | Trang sản phẩm/module đúng bản ghi chức năng liên quan | **DOC**, chưa xác nhận điều kiện khách hàng |
| **E2 — Tenant và hợp đồng** | Có version, feature, license, vai trò, cấu hình cụ thể | Khả năng **được phép cấu hình/thử**, chưa phải PASS |
| **E3 — Demo/PoC có kết quả** | Chạy kịch bản, có dữ liệu, log và biên bản | PASS, PARTIAL hoặc FAIL cho **kịch bản đã kiểm tra** |
| **E4 — SIT/UAT và nghiệm thu** | Kiểm thử liên phòng ban, dữ liệu/chứng từ đủ đại diện, owner ký | Chấp nhận phạm vi nghiệm thu theo **mốc dự án** |

Ví dụ một nhà cung cấp chỉ đưa trang tài liệu SuiteFlow hoặc Procurement approval thì mới có **E1**. Cần thử người tạo PO tự duyệt và thay giá sau duyệt mới có kết luận R02 ở E3.

### 8.2. Mẫu bảng fit-gap sau demo

| Requirement | Phương án | Nguồn đã tra | Tenant/version/feature | Bài thử | Kết quả | Giải pháp và quyết định |
|---|---|---|---|---|---|---|
| R02 | Oracle | O2 | **Chưa ghi thực tế** | POC-01 | **NOT TESTED** | Xác minh Procurement offering, approval rule, actor/SoD |
| R02 | NetSuite | N2 | **Chưa ghi thực tế** | POC-01 | **NOT TESTED** | Xác minh SuiteFlow/SuiteApp, approval role và điều kiện |
| R04 | Oracle | O3 | **Chưa ghi thực tế** | POC-03 | **NOT TESTED** | Xác minh SCM Inventory và kho đã cấp phép |
| R04 | NetSuite | N3 | **Chưa ghi thực tế** | POC-03 | **NOT TESTED** | Xác minh Multi-Location Inventory, Advanced Receiving |
| R06 | Oracle | O4, O5 | **Chưa ghi thực tế** | POC-04 | **NOT TESTED** | Chốt template đúng 26D, record hỗ trợ và kết quả nạp |
| R06 | NetSuite | N5 | **Chưa ghi thực tế** | POC-04 | **NOT TESTED** | Chốt record CSV hỗ trợ, quyền, ngưỡng và kết quả nạp |

Bảng điền trước **NOT TESTED** là một đầu ra hợp lệ của giai đoạn nghiên cứu tài liệu. Không tự điền PASS từ nguồn E1, không suy ra FAIL chỉ vì một trang Help không mô tả ngoại lệ.

### 8.3. Các trạng thái fit-gap sau khi thật sự kiểm thử

- **FIT STANDARD:** luồng đáp ứng bằng tính năng chuẩn đã cấp phép, với cấu hình được chấp thuận.
- **FIT CONFIG:** đáp ứng bằng cấu hình workflow, quyền, chứng từ, báo cáo hoặc dữ liệu trong ranh giới sản phẩm.
- **GAP INTEGRATION:** cần giao diện/ứng dụng khác và có owner, giao thức, xử lý lỗi, đối soát.
- **GAP EXTENSION:** cần phát triển/mở rộng có ước lượng chi phí, rủi ro nâng cấp và phương án thay thế.
- **GAP PROCESS:** doanh nghiệp cần điều chỉnh quy trình/chính sách để dùng đúng cơ chế được chấp nhận.
- **DEFERRED/OUT OF SCOPE:** được phê duyệt hoãn/loại trừ, không đưa vào nghiệm thu đợt hiện tại.
- **OPEN:** còn thiếu quyền, tài liệu, bằng chứng hoặc quyết định để chốt.

Chỉ chấm **FIT** khi điều kiện kiểm tra đã đạt; nhu cầu quản lý ngoại lệ không được xóa khỏi yêu cầu chỉ vì demo đường đi chuẩn chạy thành công.

### 8.4. Chấm điểm mà không biến “không biết” thành “không có”

Có thể chấm điểm **chỉ cho các phương án đã qua những điều kiện bắt buộc** (legal, bảo mật, kiểm soát, dữ liệu, khả năng triển khai). Một công thức tham khảo:

\[
\mathrm{Điểm\ phương\ án}=\sum_{i=1}^{n}w_i\times\frac{s_i}{4}
\quad\text{với}\quad
\sum_{i=1}^{n}w_i=100,\quad s_i\in\{0,1,2,3,4\}
\]

Ở đây **wᵢ** là trọng số đã được duyệt trước khi biết kết quả demo; **sᵢ** phản ánh mức đáp ứng đã được chứng minh (0 không đáp ứng, 4 đáp ứng đầy đủ theo rubric riêng). **OPEN/NOT TESTED không được tự cho 0 hoặc 4**; giữ ở bảng quyết định chưa hoàn chỉnh và ghi tỷ lệ trọng số chưa xác minh.

Nên đặt **R01–R08 và R11** theo phạm vi pháp lý thích hợp thành các điều kiện cần xử lý, còn **R09, R10, R12** cần quyết định giai đoạn trước khi tính điểm. Không dùng tổng điểm cao để bù cho việc **không có cơ chế chặn tự duyệt hoặc đối soát công nợ bắt buộc**.

## 9. Ranh giới ngân sách, giấy phép và tổng chi phí sở hữu

Kết quả fit-gap phải được chuyển thành **bảng cấu phần được mua**, thay vì viết “Oracle triển khai ERP” hoặc “NetSuite đáp ứng kho” quá chung:

| Hạng mục chi phí/phạm vi | Câu hỏi với Oracle | Câu hỏi với NetSuite |
|---|---|---|
| Tài chính cơ bản | Những offering/modules Financials nào trong báo giá? | Những feature kế toán/edition nào trong tài khoản? |
| Mua hàng và phê duyệt | Procurement, self-service, workflow và số người dùng ra sao? | SuiteFlow, workflow SuiteApps, mua hàng/approval có điều kiện gì? |
| Kho và địa điểm | Đã có SCM Inventory/Receiving chưa? Các kho/lô/vị trí cần module nào? | Multi-Location Inventory, Advanced Receiving, WMS/feature liên quan đã bật chưa? |
| Đa pháp nhân | Enterprise structures/intercompany cần thiết lập nào, số pháp nhân ra sao? | OneWorld, subsidiary/intercompany đã nằm trong hợp đồng chưa? |
| Dữ liệu và tích hợp | FBDI, REST, middleware, giám sát, chi phí connector và hỗ trợ | CSV Import, REST, SuiteCloud, connector/SuiteApp và đơn vị tính phí |
| Tùy biến và báo cáo | Cấu hình/report, mở rộng, tác động nâng cấp hàng quý | Saved Search/Workbook, SuiteScript/SuiteApp, thay đổi khi nâng cấp |
| Di chuyển và cutover | Mapping, nạp thử, đối soát, role, lịch chuyển đổi | Mapping record, nạp thử, đối soát, quyền và lịch chuyển đổi |
| Vận hành và exit | Support, regression test khi update, quyền xuất và bàn giao dữ liệu | Thuê bao/giới hạn giao dịch, nâng version, SuiteApp, quyền xuất/exit |

Không có **báo giá thực tế, hợp đồng, chi phí nguồn lực, dữ liệu sử dụng và khối lượng giao dịch**, chưa thể kết luận giải pháp nào rẻ hơn về TCO. Cũng không thể lấy số lượng tính năng công bố làm đại diện cho giá trị kinh doanh. Một bộ so sánh hợp lệ cần cùng **kỳ 3–5 năm hoặc kỳ đã chốt**, cùng phạm vi, cùng giả định về người dùng, dung lượng, tích hợp, nâng cấp, hỗ trợ và chi phí thoát hệ thống.

## 10. Kiểm soát tài liệu đúng phiên bản khi sản phẩm thay đổi

### 10.1. Quy trình kiểm soát phiên bản bằng chứng

1. Ghi **ngày chụp hồ sơ so sánh**, URL, tên sách/trang, product family và release.
2. Chụp **version tenant** trước demo, danh sách feature/opt-in và quyền/edition theo hợp đồng.
3. Với Oracle, đọc đúng tài liệu **26D** của từng offering; đánh dấu nếu một tính năng được bật theo opt-in hoặc liên quan SCM/Procurement.
4. Với NetSuite, kiểm tra **2026.2 Release Notes** cùng **monthly updates** và **SuiteApp release notes** thích hợp với tính năng; lưu ngày sửa/chụp nguồn.
5. Nếu tenant không khớp release nghiên cứu, **không đem demo khác bản để chứng minh yêu cầu bản đang chọn**; cập nhật lại nguồn/bài thử.
6. Khi nhà cung cấp nâng bản trước go-live, chọn tập kiểm thử hồi quy cho workflow, báo cáo, quyền, tích hợp, import và ngoại lệ quan trọng.
7. Không thay bản ghi đã được duyệt âm thầm; tăng phiên bản ma trận, ghi người sửa, lý do và ảnh hưởng đến quyết định.

### 10.2. Chỉ dùng release notes cho điều nó thực sự chứng minh

Release Notes giải thích **điểm mới hoặc thay đổi**. Nó không phải danh mục đầy đủ những tính năng sản phẩm đã có từ lâu. Chẳng hạn **NetSuite 2026.2 Payment Runs** có căn cứ trong [N9], nhưng không thể suy ra những tính năng không được nhắc đến trong release notes là không tồn tại.

Ngược lại, một trang Help Center tổng quát có thể được cập nhật sau release; muốn khẳng định “tính năng X đã có ở 2026.2” cần kiểm tra release notes, Help ở mốc đó và **tenant 2026.2**. Các trang Oracle 26D có mã release trong đường dẫn nhưng vẫn phải đối chiếu môi trường đã cập nhật tới bản được tài liệu mô tả.

## 11. Ví dụ điền hồ sơ đánh giá bằng chứng

### Ví dụ A — Nhận định có giới hạn và kiểm chứng được

**REQ R04:** hai kho có tồn độc lập và chuyển kho.

- **Oracle:** Tài liệu **Implementing Inventory Management 26D** nêu các thao tác di chuyển/kiểm kê hàng tồn và cấu hình inventory organization/subinventory [O3]. Cần xác nhận khách hàng mua **Oracle SCM Inventory**, các kho và vai trò đã thiết lập, rồi thử POC-03. Trạng thái hiện tại: **DOC + ADD + POC**.
- **NetSuite:** Tài liệu **Multi-Location Inventory** mô tả tồn theo location và transfer, với feature phải bật [N3]. Cần xác nhận edition/feature đã kích hoạt, rồi thử POC-03. Trạng thái hiện tại: **DOC + ADD + POC**.
- **Kết luận có thể đưa ra:** tài liệu cả hai phương án mô tả cơ chế nền liên quan; **chưa có căn cứ chọn bên đạt nghiệm thu** hoặc so số bước vận hành thực tế.

### Ví dụ B — Nhận định sai cần sửa

**Nhận định sai:** “Oracle Fusion Cloud ERP luôn có kho và sản xuất, NetSuite chắc chắn không có quản trị kho phức tạp”.

**Cách sửa:** tách ranh giới offering Oracle Financials/Procurement/SCM và feature/edition NetSuite; xác định yêu cầu kho cụ thể như lot/serial, bin, barcode, nhận nhiều lần, lô/hạn dùng; tra tài liệu và thử tương ứng. Không được suy ra khả năng hay giới hạn từ tên thương mại.

### Ví dụ C — Tính năng mới cần kiểm tra ngày nâng cấp

**REQ R12:** duyệt lô chi trả nhà cung cấp. Tài liệu NetSuite 2026.2 nhắc **Payment Runs** tích hợp AP [N9], nhưng trong một tenant chưa nâng 2026.2 không thể dùng tài liệu này để xác nhận đã sẵn có. Với Oracle, Financials có Payments [O1], nhưng chưa có kết quả so sánh luồng chi trả đúng yêu cầu R12. Trạng thái phù hợp là **NetSuite DOC + kiểm tra version + POC**, **Oracle OPEN + POC**, không tự chấm NetSuite thắng vì đối thủ chưa được điều tra tương ứng.

## 12. Bài tập thực hành

### Đề bài

Trong tình huống công ty An Phú ở mục 4, ban dự án nhận ba câu trả lời:

- **Nhà cung cấp A:** “Oracle Fusion Cloud ERP 26D có đầy đủ phân hệ, chức năng nhận kho sẽ chạy ngay”; không nêu BOM, offering hay môi trường.
- **Nhà cung cấp B:** “NetSuite 2026.2 có Multi-Location Inventory, chỉ cần bật một tùy chọn”; chưa công bố feature phụ thuộc hoặc dữ liệu thử.
- **Báo cáo kiểm thử sơ bộ:** phiên bản tenant và quyền chưa được chụp; người demo chỉ chạy luồng PO nhận đủ một lần, không thử hóa đơn lệch, SoD hoặc chuyển kho.

Yêu cầu người học:

1. Chỉ ra tối thiểu **ba bằng chứng còn thiếu** ở từng phương án.
2. Đặt trạng thái **DOC/ADD/POC/OPEN** cho R02–R04, R06 và R07.
3. Từ bộ số PO-001, tính **giá trị PO, giá trị hóa đơn, mức chênh lệch và tỷ lệ chênh lệch**; nêu hành động hệ thống cần kiểm thử.
4. Từ tồn 60/40 giữa hai kho và điều chuyển 25 đơn vị, tính tồn sau chuyển và tổng tồn.
5. Viết một kết luận lựa chọn có thể trình ban chỉ đạo ngay tại thời điểm này mà **không khẳng định chưa được chứng minh**.

### Tự đối chiếu

1. A thiếu **danh mục offering/SCM được mua, version/opt-in tenant, dữ liệu/kết quả test nhận kho và quy tắc quyền**. B thiếu **feature/edition thực bật, phụ thuộc Multi-Location/Advanced Receiving, version account và thử chuyển kho/nhận nhiều đợt**.
2. R02 có cơ sở tài liệu nhưng cần quyền và workflow PoC; R03 cần demo tích hợp nhận–hóa đơn–đối chiếu; R04 cần kiểm tra SCM/NetSuite Multi-Location và POC-03; R06 có FBDI/CSV Import nhưng chưa xác minh đối tượng, dữ liệu và đối soát; R07 có tài liệu API nhưng chưa có tích hợp vận tải. **Không dòng nào đủ điều kiện PASS chỉ từ thông tin đề bài**.
3. PO = **100 × 125.000 = 12.500.000 VND**; hóa đơn = **100 × 127.000 = 12.700.000 VND**; chênh = **200.000 VND**, tương đương **1,6%**. Chính sách mẫu chỉ cho tự động xử lý tới 1%, vì thế phải kiểm thử **chặn/đưa qua phê duyệt ngoại lệ** theo cấu hình, không ghi AP trái quy định.
4. Sau điều chuyển hoàn tất: **WH-HN = 35**, **WH-BD = 65**, **tổng = 100**. Nếu đang vận chuyển, phải xét trạng thái in-transit thay vì cộng nhầm vào tồn khả dụng.
5. Kết luận phù hợp: **Cả hai phương án có tài liệu về các khả năng nền liên quan, nhưng chưa đủ thông tin offering/feature, tenant, PoC, hợp đồng và TCO để quyết định.** Ban chỉ đạo nên chốt bộ bài thử, phân công người xác minh và mốc quyết định; giữ những yêu cầu bắt buộc ở trạng thái OPEN/NOT TESTED.

## 13. Lỗi thường gặp trong lab so sánh

| Lỗi | Hậu quả | Cách phòng |
|---|---|---|
| Lấy bản phát hành khác nhau nhưng không ghi mốc | So sánh tính năng sai thời điểm | Version pinning và xác nhận tenant |
| Lấy tính năng Oracle SCM gộp thành Financials | Thiếu module/license trong dự toán | Tách offering và giá tương ứng |
| Coi mọi NetSuite SuiteApp/feature là có sẵn | Demo không khớp hợp đồng | Kiểm tra Enable Features, edition, SuiteApp |
| Coi “có workflow” là đạt SoD | Người lập có thể tự duyệt | Test bằng tài khoản tách biệt và audit log |
| Demo chỉ đi đường chuẩn | Bỏ sót lệch giá, nhận thiếu và thao tác sửa | Bộ test có ngoại lệ, quyền, lỗi tích hợp |
| Đồng nhất khả năng nhập với xuất dữ liệu | Rủi ro lock-in và cutover | Tách PoC import, export, reconciliation |
| Dùng điểm 0 cho mục chưa kiểm tra | Làm sai thứ hạng và có thể loại nhầm phương án | Giữ OPEN/NOT TESTED, yêu cầu bằng chứng |
| Kết luận luật thuế từ danh sách chức năng chung | Rủi ro tuân thủ và hóa đơn | Có chuyên gia bản địa và test đúng pháp nhân/kỳ |
| Không đưa nguồn và phiên bản vào ma trận | Không thể tái kiểm chứng sau nâng cấp | Lưu URL, version, ngày, tenant, ảnh và log |
| Chọn theo số tính năng thay vì giá trị/chi phí | Phạm vi phình to và TCO không kiểm soát | Chốt business case, scope, TCO và rủi ro |

## 14. Checklist bàn giao kết quả đối chứng

- [ ] Yêu cầu được mã hóa, có chủ sở hữu, điểm đầu/cuối quy trình và tiêu chí PASS rõ ràng.
- [ ] Cùng một phạm vi doanh nghiệp, số người dùng, kho, pháp nhân, kỳ chi phí và kịch bản dữ liệu khi so sánh.
- [ ] Oracle có **bộ tài liệu 26D đúng offering**; NetSuite có **Release Notes 2026.2** và trang Help tương ứng.
- [ ] Có ngày kiểm tra, version tenant, module/feature/opt-in, SuiteApp, vai trò và thông tin license.
- [ ] Mỗi tuyên bố chức năng có mã nguồn, link, bằng chứng, giới hạn và người xác nhận.
- [ ] Ma trận tách rõ **DOC, ADD, POC, OPEN** và không ghi PASS khi chưa chạy thử.
- [ ] POC có người mua, phê duyệt, kho, AP, kế toán và IT tham gia; có đường đi chuẩn lẫn ngoại lệ.
- [ ] Kiểm thử nhận nhiều lần, lệch giá, SoD, chuyển kho, kỳ kế toán, import, export và retry tích hợp.
- [ ] Các hồ sơ dữ liệu được đối soát theo số lượng, trạng thái, tiền tệ, tổng tiền, mã nguồn và quyền.
- [ ] Những khác biệt theo quốc gia, luật thuế, kỳ hiệu lực và bản địa hóa có người kiểm chứng chuyên trách.
- [ ] Fit-gap có ước lượng cấu hình, tích hợp, phát triển, đào tạo, dữ liệu và TCO theo kỳ.
- [ ] Những mục chưa xác minh có owner, hạn xử lý, quyết định tạm và ảnh hưởng mốc triển khai.
- [ ] Kết quả được đưa vào RFP/contract, scope baseline, SIT/UAT, cutover và kế hoạch vận hành sau go-live.

**Điểm cốt lõi:** So sánh Oracle Fusion Cloud ERP và NetSuite có giá trị khi biết rõ **bản nào, module nào, feature nào, tài liệu nào và kịch bản nào đã được thử**. Tài liệu đúng phiên bản là điểm bắt đầu để xác minh khả năng; **bằng chứng triển khai, quyền sử dụng, kiểm thử liên phòng ban và chi phí vòng đời** mới cho phép lựa chọn một giải pháp phù hợp với yêu cầu cụ thể.

## 15. Danh mục tài liệu chính thức để tái đối chứng

Các nguồn sau được tra cứu cho bài vào **15/12/2026**. URL NetSuite Help Center không phải URL snapshot cố định của từng đợt 2026.2; khi chạy lab thực tế, phải lưu bản chụp bằng chứng và đối chiếu release đang chạy. Các URL Oracle dùng đường dẫn **26D** rõ ràng.

| Mã | Tài liệu, product/release | Đường dẫn chính thức |
|---|---|---|
| **O1** | Oracle Fusion Cloud Financials 26D — Overview of Implementing Financials | [docs.oracle.com — Financials 26D](https://docs.oracle.com/en/cloud/saas/financials/26d/facsf/overview-of-implementing-financials.html) |
| **O2** | Oracle Fusion Cloud Procurement 26D — Implement Procurement | [docs.oracle.com — Procurement 26D](https://docs.oracle.com/en/cloud/saas/procurement/26d/oapro/implement-procurement.html) |
| **O3** | Oracle Supply Chain & Manufacturing 26D — Implementing Inventory Management | [docs.oracle.com — Inventory 26D](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26d/faims/overview-of-implementing-inventory-management.html) |
| **O4** | Oracle Fusion Cloud Financials 26D — File-Based Data Import | [docs.oracle.com — Financials FBDI 26D](https://docs.oracle.com/en/cloud/saas/financials/26d/oefbf/index.html) |
| **O5** | Oracle Procurement 26D — Integration Playbook: FBDI | [docs.oracle.com — Procurement FBDI 26D](https://docs.oracle.com/en/cloud/saas/procurement/26d/fainp/prc-file-based-data-import-fbdi.html) |
| **O6** | Oracle Fusion Financials/Procurement 26D — APIs, Business Objects, & Schema | [Financials API 26D](https://docs.oracle.com/en/cloud/saas/financials/26d/api.html) và [Procurement API 26D](https://docs.oracle.com/en/cloud/saas/procurement/26d/api.html) |
| **N1** | NetSuite **2026.2 Release Notes**, Revision Date **14/12/2026** | [docs.oracle.com — NetSuite 2026.2](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/article_72152418635.html) |
| **N2** | NetSuite — Standard SuiteFlow Workflows for Approval Routing, Custom SuiteFlow | [Standard approval SuiteApps](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_3959476640.html) và [Custom SuiteFlow approvals](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N2396465.html) |
| **N3** | NetSuite — Enabling Inventory Features, Multi-Location Inventory | [Enable Inventory Features](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/article_1111112400.html) và [Multi-Location Inventory](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N2303574.html) |
| **N4** | NetSuite — Set up OneWorld | [OneWorld setup](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N268052.html) |
| **N5** | NetSuite — Importing CSV Files with the Import Assistant | [CSV Import Assistant](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/chapter_N343158.html) |
| **N6** | NetSuite — REST Web Services Supported Records | [Supported REST records](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/chapter_1558962745.html) |
| **N7** | NetSuite — SuiteAnalytics Workbook, Saved Search | [SuiteAnalytics Workbook](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_158874665729.html) và [Saved Search](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N676039.html) |
| **N8** | NetSuite — System Notes, Transaction Audit Trail | [System Notes](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/article_160225379741.html) và [Transaction Audit Trail](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N556825.html) |
| **N9** | NetSuite 2026.2 — Vendors, Purchasing, and Receiving (Payment Runs) | [NetSuite 2026.2 — Purchasing](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_4316106140.html) |
| **N10** | NetSuite — Manage Accounting Periods, Period Close Checklist | [Manage Accounting Periods](https://docs.oracle.com/en/cloud/saas/netsuite/ns-online-help/section_N1445839.html) |

**Giới hạn học thuật:** Đây là bài lab thiết kế **phương pháp đối chứng có căn cứ**, không phải bảng chứng nhận tính năng và không phải khuyến nghị mua sản phẩm. Phiên bản tài liệu, điều kiện hợp đồng, cấu hình tenant, bản địa hóa và quy trình kinh doanh phải được xác minh lại tại thời điểm dự án thực tế trước khi chốt phương án.
