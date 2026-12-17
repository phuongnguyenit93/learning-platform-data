# Xác nhận kiến trúc đủ hỗ trợ quy trình và lộ trình nhiều đơn vị

## 1. Vì sao phải xác nhận kiến trúc trước khi triển khai nhiều đơn vị?

Một doanh nghiệp có nhiều pháp nhân, chi nhánh, nhà máy, kho hoặc đơn vị kinh doanh thường muốn dùng chung một nền tảng ERP để chuẩn hóa quy trình, dữ liệu và báo cáo. Tuy nhiên, các đơn vị có thể khác nhau về đồng tiền, mô hình kế toán, thuế, danh mục sản phẩm, tuyến phê duyệt, hệ thống vệ tinh, ngôn ngữ vận hành và thời điểm chuyển đổi. Nếu chỉ kiểm tra một quy trình ở một đơn vị mẫu, kiến trúc có thể chạy tốt ở pilot nhưng gặp giới hạn khi mở rộng: dữ liệu bị trộn giữa pháp nhân, giao dịch liên công ty không đối soát được, báo cáo hợp nhất thiếu dữ liệu, tích hợp bị nhân bản hoặc mỗi đơn vị phải tùy chỉnh riêng.

**Xác nhận kiến trúc giải pháp (solution architecture validation)** là hoạt động kiểm chứng rằng thiết kế dự kiến có thể hỗ trợ các quy trình, ràng buộc kỹ thuật, kiểm soát và lộ trình triển khai đã được phê duyệt. Việc xác nhận cần dựa trên kịch bản nghiệp vụ, mô hình tổ chức, dữ liệu, giao diện, tải, quyền, vận hành và bằng chứng demo/PoC; không chỉ dựa trên sơ đồ tổng quan hoặc tuyên bố của nhà cung cấp.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — kiến trúc cần được kiểm chứng trước khi chốt blueprint và tiếp tục xác nhận qua SIT, UAT, cutover rehearsal và từng đợt rollout.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định phạm vi kiến trúc cần xác nhận cho doanh nghiệp nhiều pháp nhân/đơn vị.
2. Phân biệt pháp nhân, đơn vị vận hành, chi nhánh, kho và trung tâm chi phí trong mô hình ERP.
3. Đánh giá kiến trúc ứng dụng, dữ liệu, tích hợp, bảo mật, hạ tầng và vận hành theo quy trình đầu-cuối.
4. Kiểm tra mô hình dùng chung và khác biệt địa phương, tránh nhân bản tùy chỉnh không kiểm soát.
5. Lập ma trận truy vết yêu cầu → quyết định kiến trúc → PoC/test → phê duyệt.
6. Xây lộ trình triển khai theo pilot/wave có điều kiện sẵn sàng và cơ chế học hỏi giữa các đơn vị.

## 2. Kiến trúc cần chứng minh điều gì?

Kiến trúc giải pháp không chỉ là sơ đồ máy chủ hoặc danh sách module. Nó mô tả cách các thành phần công nghệ và tổ chức phối hợp để thực hiện quy trình và đạt mục tiêu kinh doanh.

| Lớp kiến trúc | Câu hỏi cần xác nhận | Ví dụ bằng chứng |
|---|---|---|
| **Business architecture** | Quy trình đầu-cuối, vai trò, chính sách và khác biệt từng đơn vị có được hỗ trợ? | Process map, scenario walkthrough, fit-gap register |
| **Application architecture** | ERP và hệ thống vệ tinh phân chia chức năng ra sao? Có nguồn dữ liệu có thẩm quyền? | Application landscape, module map, demo luồng |
| **Data architecture** | Dữ liệu chủ, giao dịch, pháp nhân, quyền sở hữu và báo cáo được tổ chức thế nào? | Logical data model, ownership matrix, mapping |
| **Integration architecture** | Sự kiện/dữ liệu đi giữa ERP, CRM, WMS, MES, ngân hàng, HRM ra sao? | Interface catalog, API contract, PoC, error/retry test |
| **Security architecture** | Định danh, phân quyền, phân tách nhiệm vụ và ranh giới dữ liệu được kiểm soát? | Role matrix, SoD analysis, access test, audit log |
| **Technology/deployment architecture** | Môi trường, kết nối, khả năng mở rộng, sao lưu và khôi phục có phù hợp? | Deployment diagram, sizing, load/restore test |
| **Operations architecture** | Ai giám sát, hỗ trợ, xử lý lỗi, nâng cấp và bàn giao? | SLA, monitoring design, runbook, support model |

Một kiến trúc chỉ được coi là đủ cơ sở khi các lớp trên **khớp nhau**. Ví dụ, quy trình mua hàng yêu cầu phê duyệt theo pháp nhân; mô hình dữ liệu phải xác định đúng pháp nhân trên yêu cầu mua; role phải giới hạn người duyệt; tích hợp ngân sách phải gửi đúng chiều dữ liệu; báo cáo phải tổng hợp theo quyền; và kế hoạch rollout phải cấu hình/kiểm thử được cho từng đơn vị.

### Phân biệt kiến trúc đích và kiến trúc chuyển tiếp

- **Target architecture:** trạng thái mong muốn khi toàn bộ phạm vi đã triển khai.
- **Transition architecture:** trạng thái trung gian theo từng wave, có thể còn hệ thống cũ hoặc giải pháp tạm.
- **Current-state architecture:** hệ thống, dữ liệu, giao diện và quy trình hiện có.

Mỗi trạng thái cần có phạm vi, thời gian tồn tại, chủ sở hữu, rủi ro, cơ chế đồng bộ và điều kiện thoát. Không để một workaround của pilot trở thành kiến trúc lâu dài chỉ vì chưa có ngày kết thúc.

## 3. Chốt mô hình tổ chức: pháp nhân không đồng nghĩa với chi nhánh hay kho

Đây là một trong những điểm quan trọng nhất khi thiết kế ERP nhiều đơn vị. Cần xác định chính xác **đơn vị nào là ranh giới pháp lý/kế toán, đơn vị nào là cấu trúc vận hành và đơn vị nào chỉ là chiều phân tích**.

| Khái niệm | Vai trò thường gặp trong ERP | Câu hỏi xác nhận |
|---|---|---|
| **Legal entity / company code** | Pháp nhân chịu trách nhiệm pháp lý, kế toán và báo cáo theo phạm vi áp dụng | Có sổ cái, đồng tiền, kỳ kế toán và báo cáo riêng không? |
| **Business unit** | Đơn vị quản trị theo ngành hàng, vùng hoặc hoạt động | Có cần P&L, ngân sách và phân quyền riêng? |
| **Branch / site** | Chi nhánh hoặc địa điểm hoạt động | Là đơn vị hạch toán hay chỉ là địa điểm thuộc pháp nhân? |
| **Plant / warehouse** | Cơ sở sản xuất/kho lưu hàng | Có tồn kho, định giá, luồng nhận-xuất và kiểm kê riêng? |
| **Sales organization** | Cấu trúc bán hàng theo thị trường/phạm vi | Có bán hàng cho nhiều pháp nhân hoặc nhiều kênh? |
| **Purchasing organization** | Cấu trúc mua hàng tập trung hoặc phân tán | Ai ký hợp đồng, ai đặt mua và ai nhận hóa đơn? |
| **Cost center / profit center** | Chiều quản trị chi phí/lợi nhuận | Có cần theo dõi kết quả theo bộ phận nhưng không tạo pháp nhân mới? |
| **Shared service center** | Đơn vị cung cấp dịch vụ nội bộ như AP, AR, HR hoặc IT | Quyền xử lý dữ liệu và phê duyệt thay mặt đơn vị nào? |

**Không tạo pháp nhân mới chỉ vì có thêm kho hoặc chi nhánh.** Ngược lại, cũng không gộp hai pháp nhân độc lập thành một company code chỉ để đơn giản hóa cấu hình nếu việc đó làm mất khả năng ghi nhận, báo cáo và kiểm soát riêng. Cấu trúc ERP phải phản ánh mô hình pháp lý và quản trị được doanh nghiệp phê duyệt.

### Ví dụ mô hình giả định

Một tập đoàn có ba pháp nhân:

- **VN01:** Công ty thương mại tại Việt Nam, đồng tiền chức năng VND, có kho HN01 và HCM01.
- **VN02:** Công ty sản xuất tại Việt Nam, đồng tiền chức năng VND, có nhà máy FAC01 và kho nguyên liệu RM01.
- **SG01:** Công ty phân phối tại Singapore, đồng tiền chức năng SGD, có kho SG-WH01.

Tập đoàn có thể dùng chung một mẫu quy trình mua hàng, bán hàng, quản lý vật tư và báo cáo quản trị. Tuy nhiên, VN01, VN02 và SG01 vẫn cần ranh giới dữ liệu và kế toán riêng theo mô hình được phê duyệt; giao dịch giữa VN01 và VN02 có thể cần luồng liên công ty; giao dịch với SG01 có thể phát sinh khác biệt về đồng tiền, điều kiện giao hàng và quy định địa phương. Đây là **dữ liệu mô phỏng**, không phải tư vấn về nghĩa vụ pháp lý hoặc thuế của các quốc gia.

### Bản đồ tổ chức phải được duyệt

Trước khi cấu hình, lập bảng gồm: mã đơn vị, tên pháp lý, quốc gia, đồng tiền, kỳ kế toán, tài khoản, kho/nhà máy, chức năng được phép, chủ dữ liệu, người phê duyệt, hệ thống vệ tinh, ngày dự kiến rollout và yêu cầu báo cáo. Mỗi thay đổi cấu trúc sau baseline phải có owner, lý do và phân tích tác động.

## 4. Mô hình dùng chung hay tách riêng?

Một quyết định kiến trúc thường gặp là dùng một môi trường/instance ERP chung cho nhiều pháp nhân hay tách thành nhiều instance. Không có lựa chọn đúng cho mọi doanh nghiệp; cần so theo ranh giới dữ liệu, khả năng chuẩn hóa, độ phức tạp tích hợp, tính liên tục, quản trị và tổng chi phí.

| Tiêu chí | Một instance dùng chung | Nhiều instance/tách theo nhóm |
|---|---|---|
| Chuẩn hóa quy trình | Dễ dùng chung template và phiên bản quy trình | Có thể linh hoạt hơn nhưng dễ phân kỳ |
| Dữ liệu liên công ty | Có thể thuận lợi khi cùng nền tảng và mô hình | Cần giao diện/đối soát giữa các instance |
| Ranh giới dữ liệu | Phải thiết kế role, company scope và kiểm soát truy cập rất rõ | Có thể tách biệt vật lý/logical rõ hơn, nhưng vẫn cần quản trị chia sẻ |
| Khác biệt địa phương | Cần cấu hình theo pháp nhân và kiểm soát ngoại lệ | Dễ tách phiên bản nhưng tăng chi phí và độ lệch |
| Nâng cấp | Một đợt nâng cấp có thể tác động nhiều đơn vị | Có thể nâng cấp theo nhóm, nhưng phải quản lý tương thích |
| Khả năng phục hồi | Sự cố nền tảng chung có thể ảnh hưởng nhiều đơn vị | Có thể cô lập một phần sự cố, tùy kiến trúc |
| Tích hợp | Có thể giảm số kết nối ERP-ERP | Nhiều điểm tích hợp và đồng bộ master data hơn |
| Vận hành | Quản trị tập trung, cần năng lực và quy trình chung | Nhiều môi trường, monitoring và hỗ trợ phức tạp hơn |
| Chi phí | Có thể giảm trùng lặp nhưng cần sizing và kiểm soát tải | Có thể tăng license, hạ tầng, support và quản trị dữ liệu |

### Câu hỏi ra quyết định

1. Có yêu cầu tách biệt dữ liệu hoặc vận hành theo pháp nhân/quốc gia mà một instance không đáp ứng được?
2. Quy trình có đủ tương đồng để dùng chung template mà không tạo quá nhiều ngoại lệ?
3. Có cần xử lý giao dịch liên công ty thường xuyên và đối soát gần thời gian thực?
4. Mức độ phụ thuộc vào hệ thống địa phương hoặc nhà cung cấp khác nhau có lớn?
5. Khi một instance bảo trì/nâng cấp, bao nhiêu đơn vị bị ảnh hưởng và có chấp nhận được?
6. Năng lực vận hành, hỗ trợ và quản trị thay đổi có đáp ứng mô hình tập trung?
7. Tổng chi phí 5 năm có tính license, tích hợp, migration, nâng cấp, backup, DR và support?

Quyết định nên được ghi trong **architecture decision record (ADR)**, có phương án đã xem xét, lý do chọn, giả định, rủi ro chấp nhận, người phê duyệt và điều kiện xem xét lại. Tránh quyết định dựa trên câu “một instance rẻ hơn” mà chưa tính phí tích hợp, hỗ trợ, downtime và chi phí ngoại lệ.

## 5. Thiết kế template toàn tập đoàn và khác biệt địa phương

Một chiến lược nhiều đơn vị thường cần **global template** (mẫu dùng chung) và **local variation** (khác biệt địa phương có kiểm soát).

### 5.1. Nội dung nên chuẩn hóa

- Mã định danh giao dịch và nguyên tắc đặt mã.
- Quy trình chuẩn P2P, O2C, R2R, quản lý kho, tài sản và phê duyệt.
- Chính sách dữ liệu chủ dùng chung: khách hàng, nhà cung cấp, vật tư, đơn vị tính.
- Nguyên tắc phân quyền, SoD, audit và quản lý tài khoản đặc quyền.
- Interface pattern, logging, monitoring, retry, chống ghi trùng và đối soát.
- Quy tắc đặt tên, cấu hình, version, tài liệu, kiểm thử và quy trình change.
- Bộ KPI và định nghĩa báo cáo quản trị cấp tập đoàn.

### 5.2. Nội dung có thể cần biến thể địa phương

- Đồng tiền, kỳ kế toán, ngôn ngữ, lịch làm việc và định dạng chứng từ.
- Quy tắc thuế, hóa đơn, lưu trữ hoặc báo cáo theo yêu cầu đã được chuyên gia xác nhận.
- Ngân hàng, phương thức thanh toán, cổng điện tử và hệ thống địa phương.
- Mô hình kho, mã địa điểm, đơn vị tính và quy trình vận chuyển đặc thù.
- Phân quyền theo pháp nhân, cơ cấu phê duyệt và người đại diện.
- Báo cáo quản trị riêng nếu có mục tiêu và owner được duyệt.

**Local variation không phải quyền tùy chỉnh tự do.** Mỗi khác biệt cần mã, lý do, phạm vi áp dụng, người duyệt, tác động đến template, kiểm thử và kế hoạch nâng cấp. Nếu một khác biệt chỉ là thói quen cũ, hãy đánh giá khả năng chuẩn hóa trước khi giữ lại.

### 5.3. Quy tắc quản trị template

| Quyết định | Thẩm quyền thường gặp | Bằng chứng |
|---|---|---|
| Thay đổi global template | Hội đồng thiết kế/ban chỉ đạo tập đoàn | ADR, impact assessment, phê duyệt phiên bản |
| Thêm local variation | Chủ quy trình địa phương và cấp quản trị template | Business rationale, gap, phạm vi, test |
| Tạm workaround cho một wave | Sponsor/owner có thẩm quyền chấp nhận rủi ro | Thời hạn, kiểm soát bù, owner và exit plan |
| Nâng cấp template | Chủ sở hữu nền tảng và các đơn vị bị ảnh hưởng | Regression test, migration, communication |

## 6. Xác nhận quy trình đầu-cuối xuyên nhiều pháp nhân

Kiến trúc cần được thử bằng kịch bản thật, không chỉ kiểm tra module riêng. Một số luồng trọng yếu:

### 6.1. Procure-to-Pay (P2P)

- Đơn vị nào tạo yêu cầu mua, đơn vị nào ký hợp đồng, đơn vị nào đặt PO?
- Nhà cung cấp dùng chung hay riêng theo pháp nhân? Mã thuế/thông tin thanh toán được phân quyền thế nào?
- Hàng giao tới kho của pháp nhân nào? Pháp nhân nhận hàng có phải pháp nhân đặt mua?
- Hóa đơn được nhận và ghi nhận ở đâu? Ai chịu công nợ và thanh toán?
- Mua tập trung cho nhiều pháp nhân có cần giao dịch bán/mua nội bộ hoặc phân bổ chi phí?

### 6.2. Order-to-Cash (O2C)

- Đơn bán thuộc pháp nhân nào, kho nào có quyền xuất và ai xuất hóa đơn?
- Một đơn có thể giao từ nhiều kho/pháp nhân không? Có cho phép giao một phần?
- Hàng từ pháp nhân khác được cung ứng theo giao dịch liên công ty hay điều chuyển nội bộ?
- Giá, đồng tiền, tín dụng khách hàng, vận chuyển và doanh thu được xác định theo đơn vị nào?

### 6.3. Record-to-Report (R2R)

- Mỗi pháp nhân có sổ cái, kỳ kế toán, đồng tiền và báo cáo riêng ra sao?
- Tài khoản, cost center, profit center có mapping về cấu trúc hợp nhất không?
- Giao dịch liên công ty được nhận diện, đối chiếu và loại trừ thế nào?
- Tỷ giá và nguyên tắc chuyển đổi báo cáo hợp nhất do ai phê duyệt?
- Khóa kỳ một pháp nhân có ảnh hưởng tới đơn vị khác trong instance chung không?

### 6.4. Inventory và sản xuất

- Tồn kho thuộc pháp nhân nào khi hàng đang ở kho của đơn vị khác?
- Chuyển kho giữa hai pháp nhân có phải chuyển quyền sở hữu hoặc lập chứng từ mua/bán?
- Lệnh sản xuất tiêu hao vật tư của pháp nhân nào và thành phẩm thuộc pháp nhân nào?
- Lot/serial, chất lượng, định giá và hàng đang chuyển có truy vết được qua ranh giới đơn vị?

### 6.5. Shared services

- Trung tâm dịch vụ chung có được nhập chứng từ thay mặt nhiều pháp nhân?
- Người dùng có thể xem/sửa dữ liệu pháp nhân nào?
- Phê duyệt cuối cùng thuộc chủ thể nào; có audit cho hành động thay mặt?
- Chi phí dịch vụ nội bộ được phân bổ theo chính sách nào?

## 7. Kiến trúc dữ liệu nhiều đơn vị

Dữ liệu là nơi nhiều lỗi kiến trúc xuất hiện muộn. Cần xác định **dữ liệu dùng chung, dữ liệu riêng và dữ liệu giao dịch**, cùng chủ sở hữu và ranh giới quyền truy cập.

| Nhóm dữ liệu | Có thể dùng chung? | Cách kiểm soát |
|---|---|---|
| Chart of accounts | Có thể dùng chung cấu trúc nhóm; vẫn cần mapping và tài khoản riêng theo chính sách pháp nhân | Chủ tài chính phê duyệt template và local account |
| Customer/vendor | Có thể có global party ID nhưng thông tin giao dịch, thuế, thanh toán có thể khác theo pháp nhân | Golden record, mapping, quyền xem và thay đổi |
| Item/material | Thường dùng mã chung nếu định nghĩa tương đương; có thuộc tính theo plant/kho | Data owner, quy tắc tạo mã, đơn vị tính và trạng thái |
| Warehouse/bin | Thường thuộc cấu trúc đơn vị/địa điểm cụ thể | Mã duy nhất, ranh giới tồn và quyền thao tác |
| Employee/user | Có thể dùng định danh chung, nhưng role và dữ liệu nhân sự phụ thuộc phạm vi | Identity federation/SSO nếu có, role theo pháp nhân |
| Transaction | Phải mang khóa pháp nhân và đơn vị liên quan | Company scope, document ID, currency, posting period |
| Intercompany reference | Cần liên kết hai đầu giao dịch nội bộ | Đối chiếu cặp chứng từ, đối tác nội bộ, trạng thái khớp |
| Consolidation mapping | Có thể quản lý tập trung | Phiên bản mapping, người duyệt và kỳ hiệu lực |

### Nguyên tắc dữ liệu cần xác nhận

1. **Một định danh, một ý nghĩa:** không dùng cùng mã cho hai đối tượng khác bản chất chỉ vì cùng tên.
2. **Có owner cho từng miền dữ liệu:** khách hàng, nhà cung cấp, vật tư, tài khoản, nhân viên, tài sản.
3. **Phân biệt global và local attribute:** trường nào dùng chung, trường nào có hiệu lực theo pháp nhân/địa điểm.
4. **Lưu khóa pháp nhân trên giao dịch:** tránh chứng từ thiếu đơn vị sở hữu hoặc ghi sai sổ.
5. **Kiểm soát thay đổi master data:** phê duyệt, hiệu lực, log, đồng bộ và xử lý trùng.
6. **Giữ được lịch sử và tham chiếu:** migration cần bảo toàn ID nguồn, ID đích và quan hệ chứng từ.
7. **Có quy tắc hợp nhất và phân quyền:** báo cáo tập đoàn chỉ tổng hợp dữ liệu đúng phạm vi được phép.

### Ví dụ vấn đề mã nhà cung cấp

VN01 và SG01 cùng mua từ một tập đoàn cung cấp có tên thương mại giống nhau nhưng có pháp nhân ký hợp đồng, thông tin thanh toán và điều kiện giao dịch khác nhau. Không nên tự động gộp hai hồ sơ chỉ vì tên giống. Có thể quản lý một **global party** và các hồ sơ supplier theo pháp nhân, với khóa liên kết và quyền phù hợp. Chủ dữ liệu và tài chính phải xác nhận cách quản lý; kiến trúc dữ liệu cần hỗ trợ mapping mà không làm trộn công nợ hoặc thông tin thanh toán.

## 8. Kiến trúc tích hợp: nguồn sự kiện, ranh giới và đối soát

Một nền tảng ERP nhiều đơn vị thường kết nối CRM, WMS, MES, HRM, ngân hàng, hóa đơn, thương mại điện tử, BI và hệ thống địa phương. Số lượng interface có thể tăng nhanh nếu mỗi pháp nhân có một biến thể riêng.

### 8.1. Interface catalog tối thiểu

| Trường | Nội dung |
|---|---|
| Interface ID | Mã duy nhất và phiên bản |
| Business purpose | Quy trình và kết quả nghiệp vụ |
| Source / target | Hệ thống và pháp nhân/đơn vị sở hữu |
| Event/data owner | Bên chịu trách nhiệm về ý nghĩa và chất lượng dữ liệu |
| Direction/frequency | Một chiều/hai chiều, real-time/batch/schedule |
| Schema/key | Trường dữ liệu, khóa nghiệp vụ, correlation ID |
| Security | Auth, secret, network, quyền, dữ liệu nhạy cảm |
| Volume/SLA | Số lượng, tải đỉnh, độ trễ và cửa sổ xử lý |
| Error/retry | Timeout, retry, idempotency, dead-letter/replay |
| Reconciliation | Số gửi/nhận/post, sai lệch và người xử lý |
| Operations | Monitoring, alert, support owner, runbook |

### 8.2. Nguyên tắc tích hợp nhiều pháp nhân

- Mọi thông điệp giao dịch phải xác định pháp nhân/đơn vị sở hữu và hệ thống nguồn.
- Khóa giao dịch phải chống ghi trùng qua retry; không dùng số chứng từ đơn lẻ nếu có thể trùng giữa các pháp nhân.
- API phải kiểm tra quyền truy cập theo scope; không để credential của một đơn vị ghi dữ liệu vào pháp nhân khác.
- Lỗi phải có correlation ID, log đã lọc dữ liệu nhạy cảm, trạng thái và chủ xử lý.
- Tích hợp liên công ty cần đối soát hai đầu, phát hiện chứng từ thiếu hoặc giá trị/số lượng lệch.
- Dữ liệu chủ dùng chung cần có quy tắc phân phối và xử lý xung đột cập nhật.

### 8.3. Sơ đồ logic tham khảo

```mermaid
flowchart TB
    subgraph Units[Đơn vị kinh doanh và pháp nhân]
      VN01[VN01: thương mại]
      VN02[VN02: sản xuất]
      SG01[SG01: phân phối]
    end
    subgraph Channels[Hệ thống nghiệp vụ]
      CRM[CRM / OMS]
      WMS[WMS]
      MES[MES]
      HRM[HRM]
      BANK[Ngân hàng / thanh toán]
    end
    subgraph Integration[Integration layer]
      API[API gateway / integration services]
      MSG[Queue / event handling]
      MON[Monitoring / reconciliation]
    end
    subgraph ERP[ERP platform]
      CORE[Quy trình và giao dịch]
      MD[Master data governance]
      FIN[Sổ cái và báo cáo pháp nhân]
      CONS[Consolidation / group reporting]
    end
    CRM --> API
    WMS --> API
    MES --> API
    HRM --> API
    BANK --> API
    API --> MSG
    MSG --> CORE
    CORE --> MD
    CORE --> FIN
    FIN --> CONS
    CORE --> MON
    MON --> API
    Units --- ERP
```

Sơ đồ thể hiện một mô hình logic dùng chung; nó **không khẳng định** mọi doanh nghiệp phải dùng một ERP instance hoặc một integration platform. Ranh giới instance, tenant, network, dữ liệu và pháp nhân phải được quyết định sau khi đánh giá yêu cầu và giới hạn sản phẩm.

## 9. Bảo mật và phân tách nhiệm vụ giữa các đơn vị

Kiến trúc nhiều đơn vị phải ngăn người dùng vô tình hoặc cố ý thao tác ngoài phạm vi được ủy quyền.

### Những lớp kiểm soát cần có

- **Identity:** danh tính duy nhất, quy trình joiner/mover/leaver, xác thực mạnh cho quyền nhạy cảm.
- **Role-based access:** vai trò theo công việc và phạm vi pháp nhân/địa điểm; không chỉ dựa trên chức danh.
- **Data scope:** giới hạn company, plant, warehouse, cost center, customer hoặc vùng dữ liệu.
- **Segregation of Duties (SoD):** ngăn tổ hợp quyền xung đột như tạo nhà cung cấp và duyệt thanh toán cho chính nhà cung cấp đó.
- **Privileged access:** tài khoản admin, service account, API credential có owner, thời hạn và audit.
- **Audit trail:** ghi người dùng, hành động, thời điểm, đơn vị, chứng từ, thay đổi trước/sau và kết quả.
- **Cross-entity authorization:** thao tác thay mặt pháp nhân khác cần ủy quyền, phạm vi và dấu vết.

### Ma trận test quyền minh họa

| Người dùng | VN01 | VN02 | SG01 | Kết quả mong đợi |
|---|---|---|---|---|
| AP clerk VN01 | Tạo/xử lý AP theo role | Không truy cập nếu chưa ủy quyền | Không truy cập | Không thấy/sửa chứng từ ngoài VN01 |
| Group controller | Xem báo cáo theo phạm vi được duyệt | Xem báo cáo theo phạm vi được duyệt | Xem theo quyền | Chỉ xem dữ liệu hợp nhất, không tự post giao dịch đơn vị |
| Warehouse operator VN02 | Không thao tác | Nhận/chuyển/xuất kho theo role | Không thao tác | Không ghi kho của pháp nhân khác |
| Shared service AP | Xử lý chứng từ theo ủy quyền | Xử lý theo ủy quyền | Xử lý theo ủy quyền | Mỗi hành động lưu pháp nhân thay mặt và người thực hiện |
| ERP administrator | Quyền kỹ thuật có kiểm soát | Quyền kỹ thuật có kiểm soát | Quyền kỹ thuật có kiểm soát | Không tự động có quyền duyệt nghiệp vụ hoặc che audit |

Đây là ma trận ví dụ, không phải thiết kế quyền mặc định. Phải thử cả **positive test** (được phép) và **negative test** (bị cấm), gồm truy cập qua UI, API, báo cáo, export và công cụ quản trị. Nếu một người được phép xem báo cáo tập đoàn, không có nghĩa họ được xem chi tiết lương, tài khoản ngân hàng hoặc hồ sơ khách hàng ở mọi pháp nhân.

## 10. Kiến trúc công nghệ, sizing và khả năng vận hành

Kiến trúc phải chịu được khối lượng thực tế và lộ trình mở rộng. Không sizing chỉ dựa vào số user hiện tại; cần xem lượng giao dịch, tải đồng thời, batch, báo cáo, dữ liệu lịch sử, interface và kỳ cao điểm.

### Dữ liệu sizing cần thu thập

| Nhóm | Dữ liệu đầu vào |
|---|---|
| Người dùng | Số user theo pháp nhân/role, concurrent sessions, mobile/remote access |
| Giao dịch | PO, SO, invoice, receipt, issue, journal theo ngày và peak hour |
| Dữ liệu | Master records, transaction history, attachment, log, retention |
| Tích hợp | Số interface, tần suất, message size, retry burst, latency |
| Batch | Chạy giá vốn, MRP, payroll, consolidation, closing và thời điểm trùng tải |
| Báo cáo | Số người dùng đồng thời, độ phức tạp, khoảng thời gian, drill-down |
| Tăng trưởng | Pháp nhân/địa điểm mới, sản lượng, SKU, khách hàng và giao dịch dự báo |
| Khả năng phục hồi | RTO/RPO được duyệt, backup frequency, restore test, DR capacity |

### NFR phải có cách đo

| NFR | Cần ghi rõ |
|---|---|
| Performance | Tác vụ, percentile, tải, dữ liệu, môi trường, thời gian đo |
| Availability | Phạm vi dịch vụ, cửa sổ đo, loại trừ bảo trì và cách tính |
| Scalability | Mức tăng user/giao dịch/pháp nhân, giới hạn và cách kiểm thử |
| Resilience | Timeout, retry, queue, failover, degraded mode |
| Recovery | RTO/RPO, backup/restore, DR test và người quyết định |
| Security | Authentication, authorization, encryption, audit, vulnerability handling |
| Maintainability | Quy trình nâng cấp, extension, version compatibility, test regression |
| Observability | Metrics, logs, traces, alert threshold và owner trực |

Không ghi “hệ thống phải hoạt động 99,99%” hoặc “khôi phục trong 15 phút” nếu chưa có chủ sở hữu nghiệp vụ/IT, nhà cung cấp và hợp đồng xác nhận phạm vi đo, điều kiện, khả năng và chi phí. NFR phải được đưa vào tiêu chí nghiệm thu hoặc SLA tương ứng.

## 11. Kiến trúc báo cáo và hợp nhất

Nhiều đơn vị cần cả báo cáo riêng và báo cáo tập đoàn. Cần phân biệt:

- **Statutory/operational reporting:** báo cáo theo pháp nhân hoặc đơn vị vận hành, dựa trên sổ và dữ liệu nguồn được xác định.
- **Management reporting:** góc nhìn theo business unit, vùng, sản phẩm, cost center, profit center.
- **Consolidated reporting:** tổng hợp theo cấu trúc tập đoàn, bao gồm chuyển đổi đồng tiền và xử lý giao dịch nội bộ theo chính sách được phê duyệt.

### Các câu hỏi kiến trúc

1. Hệ thống nào là nguồn số liệu chính thức cho báo cáo pháp nhân?
2. Chart of accounts có dùng chung cấu trúc không; tài khoản địa phương map lên group account thế nào?
3. Cost center/profit center và product hierarchy có phiên bản, owner và ngày hiệu lực?
4. Đồng tiền giao dịch, đồng tiền sổ và đồng tiền báo cáo được lưu riêng ra sao?
5. Tỷ giá, ngày hiệu lực và nguồn tỷ giá do ai phê duyệt?
6. Giao dịch liên công ty có mã đối tác, cặp chứng từ và quy tắc đối chiếu/loại trừ?
7. Báo cáo tập đoàn có quyền drill-down tới dữ liệu pháp nhân nào?
8. Số liệu chốt kỳ, dữ liệu điều chỉnh sau khóa sổ và lịch sử báo cáo được bảo toàn ra sao?

### Test liên công ty minh họa

VN01 bán vật tư cho VN02 theo giao dịch nội bộ. Kịch bản cần chứng minh:

- Đơn bán nội bộ ở VN01 có đối tác nội bộ VN02 và điều khoản được phê duyệt.
- Đơn mua/nhận tương ứng ở VN02 tham chiếu đúng giao dịch nguồn.
- Số lượng, đơn vị tính, giá, đồng tiền và thời điểm hai đầu có thể đối chiếu.
- Hóa đơn/chứng từ nội bộ được tạo theo mô hình đã duyệt; không tự giả định điều kiện thuế.
- Nếu một đầu bị hủy hoặc sửa, bên còn lại có cảnh báo và quy trình xử lý.
- Báo cáo hai pháp nhân và báo cáo tập đoàn không cộng doanh thu/chi phí nội bộ như giao dịch với bên ngoài sau bước xử lý hợp nhất phù hợp.

## 12. Xác nhận kiến trúc bằng bằng chứng: từ scenario tới PoC

Không phê duyệt kiến trúc chỉ bằng một bản vẽ đẹp. Cần xây bộ kịch bản kiểm chứng đại diện cho từng loại đơn vị và các giao dịch xuyên đơn vị.

### 12.1. Bộ scenario tối thiểu

| ID | Kịch bản | Kiến trúc cần chứng minh |
|---|---|---|
| ARC-01 | VN01 tạo PO, nhận hàng tại HN01, đối chiếu hóa đơn | Company scope, purchasing/warehouse, AP và posting |
| ARC-02 | VN02 sản xuất, tiêu hao lô nguyên liệu và ghi nhận thành phẩm | Plant, BOM/routing, lot genealogy, costing |
| ARC-03 | VN01 bán hàng giao từ hai kho | Reservation, warehouse, shipment, customer and lot trace |
| ARC-04 | VN01 bán nội bộ cho VN02 | Intercompany order/PO, matching và đối soát hai đầu |
| ARC-05 | SG01 mua bằng SGD, báo cáo tập đoàn | Currency, exchange rate, local configuration và consolidation mapping |
| ARC-06 | Shared service xử lý AP thay VN01/VN02 | Delegated authorization, company data scope, audit |
| ARC-07 | Người VN01 thử xem/sửa chứng từ VN02 | Negative access, API/report/export scope |
| ARC-08 | WMS/MES gửi thông điệp lặp hoặc timeout | Idempotency, retry, queue, monitoring, reconciliation |
| ARC-09 | Thêm pháp nhân mới theo template | Khả năng tái sử dụng cấu hình, dữ liệu, role, interface và test |
| ARC-10 | Khôi phục môi trường sau sự cố giả lập | Backup/restore, RTO/RPO, runbook, quyền và communication |

### 12.2. Quy trình kiểm chứng

1. **Chọn scenario:** có owner nghiệp vụ, phạm vi pháp nhân/địa điểm và mức độ quan trọng.
2. **Chuẩn bị dữ liệu:** master data, role, giao dịch, đơn vị tính, đồng tiền và trạng thái ngoại lệ đại diện.
3. **Xác định expected result:** chứng từ, số lượng/giá trị, trạng thái, người được phép và báo cáo.
4. **Chạy demo/PoC:** dùng phiên bản, license, môi trường và cấu hình gần thực tế; ghi thao tác và thời gian.
5. **Kiểm tra âm tính:** quyền bị cấm, dữ liệu sai, giao dịch lặp, thiếu kết nối, chênh lệch hai đầu.
6. **Thu bằng chứng:** ảnh/log/chứng từ, kết quả đối soát, lỗi, giới hạn và người chứng kiến.
7. **Phân loại kết quả:** đáp ứng chuẩn, cấu hình, tích hợp, phát triển bổ sung hoặc chưa đáp ứng.
8. **Phê duyệt:** owner, kiến trúc, bảo mật, dữ liệu, tài chính và sponsor ký trong phạm vi thẩm quyền.

### 12.3. Ma trận bằng chứng

| Kết luận | Bằng chứng đủ mạnh | Không đủ nếu chỉ có |
|---|---|---|
| Đáp ứng chức năng chuẩn | Demo trên phiên bản/edition dự kiến, test case và tài liệu sản phẩm | Slide marketing hoặc câu trả lời “hệ thống có hỗ trợ” |
| Đáp ứng bằng cấu hình | Cấu hình mẫu, quyền, regression test và export tham số | Ảnh chụp màn hình không có dữ liệu |
| Đáp ứng qua tích hợp | API contract, PoC hai chiều, retry, error log, reconciliation | API trả HTTP 200 nhưng không kiểm tra chứng từ đích |
| Đáp ứng NFR | Load/restore/security test với điều kiện đo và kết quả | Cam kết miệng không có phạm vi SLA |
| Đáp ứng nhiều pháp nhân | Test từng ranh giới và luồng intercompany | Demo một công ty rồi suy rộng toàn tập đoàn |

## 13. Ma trận truy vết kiến trúc

Mỗi yêu cầu kiến trúc trọng yếu phải truy được tới quyết định và test.

| Requirement ID | Yêu cầu | Architecture decision | Bằng chứng | Test/owner |
|---|---|---|---|---|
| AR-ORG-001 | Tách dữ liệu kế toán theo pháp nhân | ADR-001: company scope và sổ riêng theo mô hình duyệt | Demo posting và báo cáo từng pháp nhân | ARC-01, ARC-05 / Chủ tài chính |
| AR-DAT-002 | Dùng chung định danh vật tư, quản lý thuộc tính theo plant | ADR-004: global item + local extension | Data model, duplicate test | ARC-02, ARC-09 / Chủ dữ liệu |
| AR-INT-003 | Đơn bán CRM ghi nhận đúng một lần | ADR-006: API key + idempotency + reconciliation | PoC timeout/retry | ARC-08 / Chủ O2C, IT |
| AR-SEC-004 | Shared service chỉ xử lý theo ủy quyền | ADR-009: delegated role và audit | Positive/negative access test | ARC-06, ARC-07 / Security owner |
| AR-OPS-005 | Khôi phục theo RTO/RPO được duyệt | ADR-011: backup/DR topology | Restore test report | ARC-10 / IT operations |

Các mã là ví dụ. Trong dự án thật, ADR phải ghi phương án đã xem xét, lý do chọn, tác động, giả định, rủi ro còn lại, người phê duyệt và ngày xem xét lại. Nếu test thất bại, cập nhật trạng thái quyết định hoặc mở gap/issue; không giữ nhãn “Validated” chỉ vì ADR đã ký.

## 14. Lộ trình nhiều đơn vị: pilot, wave và điều kiện mở rộng

Một rollout nhiều đơn vị cần cân bằng giữa tốc độ, khả năng học hỏi và rủi ro đồng thời. Các mô hình phổ biến:

| Mô hình | Khi phù hợp | Điều cần kiểm soát |
|---|---|---|
| **Big bang** | Các đơn vị đồng nhất, phụ thuộc lớn và năng lực cutover đủ mạnh | Rehearsal tổng thể, rollback/contingency, hỗ trợ tập trung, rủi ro diện rộng |
| **Pilot rồi wave** | Có đơn vị đại diện để kiểm chứng template và vận hành | Chọn pilot đủ đại diện, xử lý bài học, khóa template trước wave sau |
| **Theo pháp nhân** | Mỗi pháp nhân có ranh giới kế toán/địa phương rõ | Intercompany, dữ liệu, báo cáo và hỗ trợ từng pháp nhân |
| **Theo module/quy trình** | Có thể triển khai từng nhóm chức năng độc lập | Tích hợp tạm giữa module cũ/mới, dữ liệu trùng và trạng thái chuyển tiếp |

### Chọn pilot như thế nào?

Không nhất thiết chọn đơn vị nhỏ nhất hoặc dễ nhất. Pilot nên đại diện cho những điều kiện kiến trúc cần kiểm chứng: quy trình phổ biến, khối lượng đủ lớn, dữ liệu có chất lượng, người dùng chủ chốt sẵn sàng và có một số khác biệt thực tế. Nếu tất cả khác biệt phức tạp đều nằm ngoài pilot, kết quả pilot không chứng minh được khả năng rollout.

### Mẫu wave giả định

| Wave | Phạm vi | Mục tiêu | Điều kiện mở wave tiếp |
|---|---|---|---|
| W0 — Foundation | Template tập đoàn, kiến trúc, môi trường, dữ liệu chủ, interface pattern | Chốt kiến trúc và công cụ dùng chung | ADR trọng yếu được duyệt, môi trường và test nền tảng đạt |
| W1 — Pilot VN01 | Bán hàng, mua hàng, kho tại VN01 | Kiểm chứng P2P/O2C, role, migration và hỗ trợ | UAT/cutover đạt, số liệu đối soát, hypercare ổn định |
| W2 — VN02 | Sản xuất và giao dịch nội bộ với VN01 | Kiểm chứng MES, genealogy, costing và intercompany | Genealogy, tồn kho, giá trị và hai đầu nội bộ đối chiếu |
| W3 — SG01 | Phân phối đa tiền tệ và khác biệt địa phương | Kiểm chứng SGD, báo cáo, tích hợp địa phương | NFR, local requirement và consolidation test đạt |

Đây là lộ trình **minh họa**, không phải khuyến nghị thứ tự bắt buộc. Nếu VN02 là đơn vị vận hành trọng yếu hoặc có thể làm pilot tốt hơn, thứ tự có thể thay đổi sau đánh giá sẵn sàng. Mỗi wave phải có scope, baseline, người chịu trách nhiệm, kế hoạch migration, cutover, support và điều kiện thoát riêng.

## 15. Kiểm soát khác biệt và thay đổi trong quá trình rollout

Sau pilot, nhiều đề xuất có thể xuất hiện: thêm trường địa phương, đổi workflow, tách mã, bổ sung interface hoặc thay báo cáo. Cần phân biệt:

- **Global template change:** ảnh hưởng nhiều đơn vị; cần hội đồng template/kiến trúc đánh giá.
- **Local variation:** chỉ áp dụng một đơn vị; phải có lý do và phạm vi cụ thể.
- **Defect:** hệ thống không đạt thiết kế/yêu cầu đã duyệt; xử lý theo nghĩa vụ hợp đồng.
- **Change request:** yêu cầu mới hoặc thay đổi baseline; đánh giá chi phí/lịch.
- **Temporary workaround:** giải pháp chuyển tiếp có owner, giới hạn và ngày hết hiệu lực.

### Quy trình thay đổi

1. Ghi Change ID, đơn vị đề xuất, yêu cầu/ADR/blueprint liên quan và lý do.
2. Xác định phạm vi: toàn tập đoàn, một pháp nhân, một wave hay một quy trình.
3. Phân tích tác động đến dữ liệu, tích hợp, role, báo cáo, NFR, test, migration, training và vận hành.
4. Đánh giá khả năng tái sử dụng; tránh tạo nhánh template riêng nếu có thể giải quyết bằng cấu hình có kiểm soát.
5. Tính chi phí, ngày công, thời gian nâng cấp và support; phân biệt defect với CR.
6. Đúng cấp phê duyệt: global design authority cho thay đổi template; local owner cho khác biệt trong thẩm quyền; sponsor/CCB cho phạm vi và ngân sách.
7. Cập nhật version, tài liệu, test và kế hoạch rollout; thông báo đơn vị bị ảnh hưởng.

### Theo dõi độ lệch template

| Chỉ số | Cách theo dõi |
|---|---|
| Số local variations | Theo pháp nhân, module, lý do và ngày rà soát |
| Tỷ lệ cấu hình dùng chung | Số đối tượng/quy tắc dùng template trên tổng phạm vi tương ứng |
| Số custom extensions | Theo owner, dependency, version và chi phí bảo trì |
| Regression effort | Thời gian kiểm thử khi nâng cấp template |
| Defect do khác biệt giữa wave | Theo nguyên nhân dữ liệu, cấu hình, tích hợp hoặc đào tạo |
| Workaround quá hạn | Số workaround quá ngày kết thúc hoặc thiếu owner |

Tăng nhanh local variations có thể là dấu hiệu template không phù hợp, quản trị thay đổi yếu hoặc các đơn vị chưa được tham gia đủ khi thiết kế. Cần xem nguyên nhân trước khi yêu cầu tất cả đơn vị phải giống hệt nhau.

## 16. Kiến trúc migration và cutover cho nhiều đơn vị

Migration không chỉ là chuyển bản ghi vào một instance. Cần giữ đúng **quyền sở hữu, trạng thái, số dư, lịch sử và quan hệ liên đơn vị**.

### Các quyết định cần có

- Chuyển dữ liệu theo pháp nhân hay theo đối tượng chung?
- Global master data được hợp nhất ở đâu, ai phê duyệt và cách tránh trùng?
- Số dư mở, công nợ, tồn kho, tài sản và giao dịch liên công ty được chuyển theo mốc nào?
- Hàng đang chuyển, đơn mua/bán mở và lệnh sản xuất dở dang thuộc hệ thống nào tại cutover?
- Mỗi đơn vị có thể đóng băng khác thời điểm không; nếu không, xử lý giao dịch giữa đơn vị đang ở hệ thống cũ và đơn vị đã lên ERP mới ra sao?
- Lịch sử nào phải tra cứu trên ERP mới, lịch sử nào giữ ở kho dữ liệu/hệ thống cũ?
- Ai ký đối soát theo pháp nhân và ai ký báo cáo hợp nhất?

### Bảng đối soát theo pháp nhân

| Đối tượng | VN01 | VN02 | SG01 | Người chấp nhận |
|---|---|---|---|---|
| Master data | Khách hàng/nhà cung cấp, mã hàng, kho | Vật tư, BOM, routing, plant | Khách hàng, sản phẩm, đồng tiền | Data owner từng miền |
| Số dư kế toán | GL, AP, AR, tài sản | GL, WIP, tồn, tài sản | GL, AP, AR, tồn | Controller/kế toán trưởng |
| Giao dịch mở | PO, SO, shipment, hóa đơn | PO, MO, cấp phát, thành phẩm | PO, SO, giao hàng | Chủ quy trình |
| Tồn kho | Kho HN01/HCM01, lot/serial | RM01, WIP, FG | SG-WH01 | Chủ kho/sản xuất |
| Intercompany | Công nợ phải thu/bán nội bộ | Công nợ phải trả/mua nội bộ | Đối tác nội bộ liên quan | Kế toán hai đầu |
| Quyền và audit | User/role/company scope | User/role/plant scope | User/role/company scope | Security owner |

Mỗi đơn vị cần biên bản riêng với số lượng, giá trị, chênh lệch, nguyên nhân, ngoại lệ, người phê duyệt và thời điểm snapshot. Báo cáo tập đoàn chỉ được xác nhận khi các đầu vào theo phạm vi đã chốt và quy tắc hợp nhất được thực hiện.

## 17. Nghiệm thu kiến trúc và readiness gate

Kiến trúc có thể được phê duyệt theo từng phần, nhưng phải nêu rõ phạm vi đã xác nhận và phần còn phụ thuộc.

| Cổng | Điều kiện tối thiểu | Bằng chứng |
|---|---|---|
| Architecture baseline | Mô hình pháp nhân, instance strategy, application/data/integration/security và NFR được duyệt | ADR, diagram, requirement traceability |
| Blueprint ready | Quy trình và local variation được quyết định; gap trọng yếu có phương án | Blueprint, fit-gap register, decision log |
| Build ready | Môi trường, quyền, API, master data và cấu hình nền sẵn sàng | Environment checklist, config baseline, interface spec |
| SIT ready | Các hệ thống và dữ liệu thử đủ cho luồng đầu-cuối | Test data, role, integration endpoints, scenario list |
| UAT accepted | Chủ quy trình từng đơn vị xác nhận nghiệp vụ và ngoại lệ | UAT evidence, defect disposition, sign-off |
| Wave cutover ready | Migration/reconciliation, rehearsal, training, support và contingency đạt | Cutover checklist, biên bản đối soát, roster |
| Operational handover | Runbook, monitoring, SLA, quyền, backup/restore và ticket ownership rõ | Handover pack, access record, support acceptance |

### Tiêu chí nghiệm thu kiến trúc

1. Mỗi yêu cầu kiến trúc trọng yếu có ADR hoặc quyết định thiết kế, owner và bằng chứng.
2. Mỗi pháp nhân có thể thực hiện các giao dịch thuộc phạm vi và báo cáo riêng đúng ranh giới.
3. Luồng liên công ty có thể đối chiếu hai đầu, xử lý lệch và truy vết.
4. Quyền truy cập không vượt phạm vi; SoD và quyền thay mặt được thử.
5. Master data, transaction data và consolidation mapping có owner và quy tắc quản lý.
6. Tích hợp có retry, chống ghi trùng, monitoring, đối soát và support owner.
7. NFR quan trọng được kiểm thử trong điều kiện đã thống nhất.
8. Rollout wave có tiêu chí sẵn sàng, điều kiện dừng và người quyết định go/no-go.
9. Các ngoại lệ còn lại có người chấp nhận, giới hạn, hạn xử lý và phương án vận hành.

Không dùng điểm trung bình để bù cho điều kiện bắt buộc chưa đạt. Một lỗi phân quyền xuyên pháp nhân hoặc không thể đối soát giao dịch liên công ty có thể là blocker cho wave liên quan dù các phần khác hoàn thành.

## 18. Tình huống thực hành: xác nhận kiến trúc cho ba pháp nhân

**Bối cảnh giả định:** Tập đoàn Minh Phát có VN01 (thương mại, VND), VN02 (sản xuất, VND) và SG01 (phân phối, SGD). Tập đoàn muốn dùng chung template ERP, tích hợp CRM, WMS, MES và hệ thống ngân hàng; rollout trong ba wave. Dự án dự kiến dùng một instance chung, nhưng chưa chứng minh được quyền dữ liệu, giao dịch nội bộ và tải khi cả ba đơn vị chạy đồng thời.

Các yêu cầu cần xác nhận:

| ID | Yêu cầu | Rủi ro nếu chưa xác nhận |
|---|---|---|
| AR-01 | Dữ liệu và sổ giao dịch phải tách theo pháp nhân | Lộ dữ liệu hoặc ghi sai sổ |
| AR-02 | VN01 và VN02 xử lý mua/bán nội bộ và đối soát hai đầu | Lệch công nợ, doanh thu/chi phí nội bộ |
| AR-03 | VN02 truy được lô nguyên liệu sang lô thành phẩm | Không xử lý được cảnh báo chất lượng |
| AR-04 | SG01 giao dịch SGD và báo cáo theo cấu trúc tập đoàn | Sai đồng tiền/báo cáo |
| AR-05 | Shared service xử lý chứng từ nhiều pháp nhân theo ủy quyền | Vượt quyền hoặc thiếu audit |
| AR-06 | CRM/WMS/MES gửi thông điệp lặp vẫn không tạo giao dịch trùng | Lệch đơn, tồn kho và sản xuất |
| AR-07 | Một instance chịu được tải đồng thời và có phương án khôi phục | Sự cố ảnh hưởng toàn tập đoàn |

### 18.1. Kế hoạch kiểm chứng

| ID | Demo/PoC cần chạy | Kết quả kỳ vọng |
|---|---|---|
| AR-01 | User VN01 thử đọc/sửa chứng từ VN02 qua UI, report và API | Bị chặn; audit ghi lại; controller chỉ xem theo quyền được duyệt |
| AR-02 | Tạo cặp giao dịch bán nội bộ VN01–mua nội bộ VN02, thử nhận thiếu và hủy một đầu | Hai đầu có tham chiếu; lệch được phát hiện và có owner xử lý |
| AR-03 | Cấp hai lô nguyên liệu cho hai lệnh sản xuất, truy xuôi từ lô và truy ngược từ thành phẩm | Genealogy dựa trên tiêu hao thực tế, không chỉ BOM |
| AR-04 | Nhập giao dịch SG01 bằng SGD, kiểm tra sổ riêng và báo cáo quy đổi giả lập | Giao dịch lưu đúng đồng tiền; tỷ giá và mapping có owner/phiên bản |
| AR-05 | Shared service tạo chứng từ thay VN01/VN02 nhưng thử duyệt ngoài ủy quyền | Thao tác hợp lệ có log pháp nhân thay mặt; thao tác trái quyền bị từ chối |
| AR-06 | Gửi lại thông điệp CRM/WMS/MES sau timeout | Không tạo chứng từ hoặc tiêu hao trùng; có trạng thái và reconciliation |
| AR-07 | Chạy tải đồng thời theo volume dự báo, thử backup/restore | Kết quả NFR được so với ngưỡng đã phê duyệt và có báo cáo |

### 18.2. Đánh giá quyết định một instance

Chỉ nên chọn một instance chung sau khi:

- Company scope và quyền được kiểm thử âm tính trên các kênh truy cập.
- Giao dịch liên công ty có thiết kế, mapping, đối soát và cách xử lý ngoại lệ.
- VN02 có genealogy nguyên liệu–thành phẩm được chứng minh trên dữ liệu thực tế đại diện.
- SG01 có cấu hình địa phương, đồng tiền và báo cáo được chuyên gia nghiệp vụ phê duyệt.
- Shared service có ủy quyền, audit và SoD phù hợp.
- Sizing, khả năng phục hồi, lịch nâng cấp và phạm vi ảnh hưởng của sự cố được xác nhận.

Nếu một trong các điều kiện trọng yếu không đạt, có thể cần sửa kiến trúc, bổ sung tích hợp hoặc xem xét tách môi trường/instance. Không kết luận phải tách chỉ từ một lỗi demo nếu lỗi có thể khắc phục bằng cấu hình chuẩn được kiểm chứng; cũng không cố giữ một instance vì mục tiêu tiết kiệm nếu ranh giới dữ liệu và vận hành không đáp ứng.

### 18.3. Lộ trình wave và điều kiện chuyển

| Wave | Nội dung | Điều kiện chuyển tiếp |
|---|---|---|
| W0 | Hoàn tất ADR, template, company model, interface pattern và role framework | AR-01, AR-05, AR-07 được chứng minh trong phạm vi nền tảng |
| W1 — VN01 | P2P/O2C/kho, CRM và WMS | UAT, số dư, shipment, quyền và hypercare đạt |
| W2 — VN02 | Sản xuất, MES, genealogy, intercompany với VN01 | AR-02/03/06 đạt; tồn, WIP và đối soát nội bộ ký |
| W3 — SG01 | Phân phối, SGD, báo cáo và tích hợp địa phương | AR-04/07 đạt; dữ liệu và báo cáo pháp nhân ký |

Nếu W1 phát hiện lỗi template ảnh hưởng W2/W3, cần đưa thay đổi vào governance chung, chạy regression và cập nhật kế hoạch wave sau. Không nhân bản bản sửa riêng từng đơn vị nếu nguyên nhân thuộc template dùng chung.

## 19. Bài tập tự đối chiếu

1. Tập đoàn có hai kho ở hai tỉnh nhưng cùng một pháp nhân. Có nên tạo hai company code chỉ vì hai địa điểm không? Cần xác minh thông tin nào?
2. VN01 và VN02 dùng chung mã nhà cung cấp nhưng thông tin thanh toán khác nhau. Nên thiết kế dữ liệu ra sao để dùng chung danh tính mà không trộn công nợ?
3. Nhà cung cấp ERP demo một người dùng VN01 không truy được dữ liệu VN02 trên giao diện. Đã đủ xác nhận bảo mật chưa? Còn phải thử những kênh nào?
4. Pilot VN01 đạt nhưng chưa có test intercompany và genealogy cho VN02. Có thể kết luận kiến trúc đã sẵn sàng rollout toàn tập đoàn không?
5. Một local variation được yêu cầu chỉ để giữ thói quen báo cáo của một phòng ban. Cần đánh giá gì trước khi thêm vào template?
6. Một instance chung có tổng điểm chi phí thấp hơn nhưng RTO/RPO chưa được chứng minh. Nên quyết định thế nào?

<details>
<summary>Gợi ý đáp án</summary>

1. Không suy ra company code từ số kho. Xác định pháp nhân, sổ kế toán, đồng tiền, nghĩa vụ báo cáo, quyền sở hữu hàng và yêu cầu quản trị; kho thường là cấu trúc vận hành bên trong pháp nhân nếu không có lý do pháp lý/kế toán khác.
2. Có thể dùng global party ID cho danh tính nhà cung cấp và hồ sơ supplier theo từng pháp nhân cho thông tin thanh toán, điều kiện giao dịch, tài khoản và công nợ; phân quyền và owner rõ, không hợp nhất chỉ dựa trên tên.
3. Chưa đủ. Cần thử báo cáo, export, API, service account, tìm kiếm, drill-down, công cụ quản trị và shared service; thử cả quyền được phép, bị cấm và audit.
4. Chưa. Pilot chứng minh phạm vi VN01; intercompany và genealogy là điều kiện riêng của VN02, phải có PoC/SIT/UAT và owner ký trước wave đó.
5. Đánh giá giá trị nghiệp vụ, báo cáo chuẩn đã đáp ứng chưa, nguồn dữ liệu, ảnh hưởng nâng cấp, chi phí duy trì, khả năng dùng cấu hình chung và người phê duyệt. Nếu chỉ là thói quen không tạo giá trị hoặc kiểm soát, cân nhắc thay đổi quy trình thay vì custom.
6. Không phê duyệt kiến trúc cuối chỉ dựa trên chi phí. Xác định RTO/RPO với owner, kiểm tra năng lực backup/restore/DR, chi phí đạt mục tiêu và ảnh hưởng downtime; nếu là điều kiện bắt buộc chưa chứng minh thì giữ quyết định hoặc phạm vi liên quan.

</details>

## 20. Checklist xác nhận kiến trúc và lộ trình nhiều đơn vị

1. **Mô hình tổ chức chính xác:** pháp nhân, business unit, chi nhánh, kho, nhà máy và shared service có định nghĩa/owner.
2. **Chiến lược instance/tenant có ADR:** đã so sánh dùng chung/tách riêng theo dữ liệu, quy trình, tích hợp, vận hành, rủi ro và TCO.
3. **Global template và local variation có governance:** khác biệt có lý do, owner, phê duyệt, test và kế hoạch nâng cấp.
4. **Quy trình đầu-cuối được thử xuyên đơn vị:** P2P, O2C, R2R, inventory, manufacturing, intercompany và shared services theo phạm vi.
5. **Dữ liệu có ranh giới và chủ sở hữu:** master, transaction, currency, mapping, audit và consolidation được thiết kế.
6. **Tích hợp có nguồn sự kiện và đối soát:** API contract, idempotency, retry, error queue, monitoring, support owner.
7. **Bảo mật được kiểm thử:** role, company scope, SoD, shared-service delegation, admin và audit trên UI/API/report.
8. **NFR được định lượng:** tải, khả dụng, mở rộng, backup/restore, RTO/RPO và bảo trì có bằng chứng.
9. **Migration/cutover theo pháp nhân:** số dư, giao dịch mở, hàng đang chuyển, dữ liệu lịch sử và người ký.
10. **Rollout theo wave có gate:** pilot đại diện, điều kiện mở wave, hypercare, tiêu chí ổn định và phương án dừng.
11. **Traceability đầy đủ:** yêu cầu → ADR/blueprint → cấu hình/tích hợp/migration → test → nghiệm thu.
12. **Rủi ro và ngoại lệ có owner:** mọi điểm chưa đạt có quyết định, giới hạn, ngày xử lý và cấp chấp nhận phù hợp.

Kiến trúc đủ hỗ trợ nhiều đơn vị khi **mỗi pháp nhân thực hiện đúng quy trình và giữ đúng ranh giới dữ liệu, các giao dịch xuyên đơn vị đối soát được, khác biệt địa phương được quản lý, hệ thống chịu được tải và vận hành có người chịu trách nhiệm**. Chỉ sau khi các điều kiện đó được kiểm chứng theo từng phạm vi mới có thể dùng kết quả pilot để mở rộng rollout một cách có căn cứ.
