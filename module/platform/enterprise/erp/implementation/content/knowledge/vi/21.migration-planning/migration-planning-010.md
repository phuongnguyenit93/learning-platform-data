# Kho lưu trữ hệ cũ, tra cứu chứng từ và thời hạn lưu theo chính sách được xác nhận

> **Chương:** Kế hoạch di chuyển  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kho lưu trữ hệ cũ (legacy archive), backup, data warehouse và hệ thống ERP vận hành.
2. Xác định dữ liệu, chứng từ, lịch sử và bằng chứng cần giữ lại khi ngừng hệ thống cũ.
3. Thiết kế cách tra cứu chứng từ có thể truy vết theo mã, pháp nhân, đối tác, ngày, loại chứng từ và quan hệ giao dịch.
4. Xây dựng ma trận thời hạn lưu theo loại hồ sơ, mục đích, pháp nhân, khu vực pháp lý và chính sách đã được Legal/Compliance xác nhận.
5. Thiết lập quyền truy cập, bảo mật, legal hold, audit trail, tính toàn vẹn và quy trình cung cấp hồ sơ.
6. Lập kế hoạch chuyển dữ liệu vào kho lưu trữ, đối soát, kiểm thử tra cứu, vận hành và decommission hệ cũ.

## 2. Vì sao cần kho lưu trữ hệ cũ khi triển khai ERP?

Khi doanh nghiệp thay ERP, hệ thống cũ có thể ngừng tạo giao dịch nhưng hồ sơ của nó vẫn cần được tra cứu. Các nhu cầu thường gặp:

- Kế toán cần xem lại invoice, payment, journal và đối soát của kỳ đã đóng.
- Mua hàng cần tra cứu PO, hợp đồng, GR và lịch sử nhà cung cấp.
- Bán hàng cần kiểm tra sales order, shipment, invoice, return và công nợ.
- Kho cần truy xuất lô, serial, điều chuyển và lịch sử kiểm kê.
- Kiểm toán, Legal hoặc cơ quan có thẩm quyền cần bằng chứng theo yêu cầu hợp lệ.
- Bộ phận chăm sóc khách hàng cần tra cứu giao dịch cũ để xử lý tranh chấp.
- IT cần giữ thông tin cấu trúc, phiên bản và nguồn dữ liệu để giải thích kết quả.

Nếu giữ nguyên toàn bộ hệ thống cũ chỉ để tra cứu, doanh nghiệp có thể tiếp tục chịu chi phí license, hạ tầng, backup, bảo mật, vận hành và phụ thuộc nhân sự hiểu hệ thống. Nếu tắt hệ cũ quá sớm, tổ chức có thể mất khả năng truy cập hồ sơ hoặc bằng chứng cần thiết.

**Kho lưu trữ hệ cũ (legacy archive)** là giải pháp lưu giữ dữ liệu và tài liệu đã được chọn, chuẩn hóa metadata, bảo vệ và cung cấp khả năng tra cứu theo quyền. Nó giúp hệ thống cũ có thể được ngừng vận hành sau khi đã xác nhận dữ liệu cần giữ, tính toàn vẹn và khả năng truy xuất.

## 3. Phân biệt archive, backup và các kho dữ liệu khác

| Thành phần | Mục đích | Có phù hợp làm nơi tra cứu hồ sơ dài hạn không? |
|---|---|---|
| **Legacy archive** | Lưu dữ liệu/chứng từ lịch sử có chỉ mục, quyền và retention | Có, nếu đáp ứng chính sách, tính toàn vẹn và truy xuất |
| **Backup** | Khôi phục hệ thống sau mất dữ liệu hoặc sự cố | Không nên dùng làm giao diện tra cứu nghiệp vụ thường ngày |
| **Disaster recovery replica** | Dự phòng hạ tầng/dịch vụ để phục hồi | Không thay thế archive và lịch lưu hồ sơ |
| **Data warehouse/lake** | Phân tích, tổng hợp, báo cáo và khai thác dữ liệu | Có thể hỗ trợ phân tích nhưng không mặc nhiên là bản hồ sơ có giá trị chứng cứ |
| **Document management system** | Quản lý tài liệu, phiên bản, metadata và quy trình tài liệu | Có thể là thành phần kho archive nếu hỗ trợ yêu cầu lưu trữ |
| **ERP mới** | Xử lý giao dịch và quy trình hiện hành | Lưu giao dịch mới và dữ liệu cần thiết được migration |

Backup thường tối ưu cho khôi phục ở cấp hệ thống hoặc dữ liệu. Muốn đọc một invoice từ backup, có thể phải khôi phục database hoặc ứng dụng tương ứng, tốn thời gian và có rủi ro thay đổi môi trường. Archive nên hỗ trợ tìm một hồ sơ cụ thể mà không cần khôi phục toàn bộ hệ thống cũ.

Một bản trích xuất CSV hoặc PDF đặt trên thư mục chia sẻ chưa tự động trở thành archive. Cần metadata, chỉ mục, quyền truy cập, tính toàn vẹn, retention, legal hold và quy trình vận hành.

## 4. Xác định phạm vi hồ sơ cần lưu

### 4.1. Lập inventory hệ thống và dữ liệu

Trước khi thiết kế kho, lập danh mục:

- Hệ thống nguồn, phiên bản ERP/ứng dụng và database.
- Pháp nhân, đơn vị, quốc gia và khoảng thời gian dữ liệu.
- Phân hệ và quy trình: P2P, O2C, Inventory, AP, AR, GL, Fixed Assets, HR, Projects.
- Bảng/đối tượng nghiệp vụ, tài liệu đính kèm, audit log và lịch sử workflow.
- Quan hệ giữa chứng từ đầu-cuối và ID liên hệ.
- Định dạng dữ liệu, khối lượng, chất lượng, mã hóa và phụ thuộc.
- Chủ sở hữu nghiệp vụ, Data Owner, Legal/Compliance và IT custodian.
- Nhu cầu tra cứu, báo cáo, kiểm toán, tranh chấp và thời gian phản hồi.

Không chỉ kiểm kê các bảng giao dịch chính. Tài liệu đính kèm, scan hóa đơn, log phê duyệt, lịch sử thay đổi master data, bảng mapping và thông tin giải thích mã có thể cần thiết để hiểu đầy đủ một giao dịch cũ.

### 4.2. Phân loại theo đối tượng ERP

| Nhóm | Hồ sơ có thể cần lưu | Quan hệ cần giữ |
|---|---|---|
| **Procurement/P2P** | PR, RFQ, quotation, PO, change order, GR, return, invoice match | PR–PO–GR–AP invoice–payment |
| **Sales/O2C** | Quotation, sales order, delivery, shipment, invoice, return, credit memo | SO–delivery–AR invoice–receipt |
| **Inventory** | On-hand snapshot, lot/serial, movement, transfer, count, adjustment | Item–warehouse–lot/serial–transaction |
| **AP/AR** | Supplier/customer invoice, debit/credit memo, payment, receipt, dispute | Subledger–GL–bank reference |
| **GL/Finance** | Journal, ledger balance, close evidence, reconciliation, tax support | Journal–source transaction–period–account |
| **Fixed Assets** | Asset register, acquisition, transfer, depreciation, disposal | Asset–invoice–ledger–physical location |
| **Master data** | Supplier/customer/item/organization versions and change history | Global/local ID, effective date, source |
| **Workflow/Audit** | Approval history, user/role at time, change log, exception decision | Transaction–actor–timestamp–decision |
| **Contracts/Documents** | Contract, annex, acceptance, delivery proof, correspondence | Party–contract–transaction–document |

### 4.3. Chọn mức lưu trữ

Không phải mọi dữ liệu phải được lưu theo cùng một cách. Có thể chia:

- **Record-level archive:** lưu từng chứng từ và metadata để tra cứu chi tiết.
- **Document archive:** lưu bản gốc hoặc bản thể hiện tài liệu cùng chỉ mục.
- **Historical reference dataset:** lưu master/reference snapshot và quan hệ để giải nghĩa chứng từ.
- **Summary archive:** lưu số dư, báo cáo hoặc snapshot đã được phê duyệt khi không cần giữ toàn bộ chi tiết theo chính sách.
- **Retain in legacy read-only:** giữ một phần ứng dụng/hệ thống cũ trong thời gian chuyển tiếp nếu archive chưa thay thế đủ khả năng.

Quyết định phải dựa trên nhu cầu tra cứu, nghĩa vụ lưu trữ, khả năng export, rủi ro và chi phí. Không loại bỏ dữ liệu chi tiết chỉ vì báo cáo tổng hợp đã có nếu người dùng cần truy ngược chứng từ.

## 5. Xác định yêu cầu tra cứu chứng từ

### 5.1. Xây dựng các kịch bản người dùng

Hỏi từng nhóm:

- Ai cần tra cứu: Finance, Procurement, Sales, Warehouse, Legal, Audit, Customer Service?
- Họ tìm theo mã chứng từ, đối tác, pháp nhân, ngày, kỳ, mặt hàng hay số tiền?
- Họ cần xem một bản ghi, cả chuỗi giao dịch hay bộ hồ sơ gồm tài liệu đính kèm?
- Họ cần xem nội dung, tải bản sao, in, xác nhận tính toàn vẹn hay xuất báo cáo?
- Thời gian phản hồi mục tiêu là bao lâu?
- Họ được xem toàn bộ hay chỉ dữ liệu trong phạm vi pháp nhân/role?
- Có nhu cầu tìm kiếm khi không biết ID chính xác không?
- Có cần tra cứu trên thiết bị di động hoặc phục vụ yêu cầu kiểm toán chính thức không?

### 5.2. Bộ khóa tra cứu phổ biến

| Nhóm khóa | Ví dụ |
|---|---|
| Định danh chứng từ | Legacy document ID, PO number, invoice number, journal ID |
| Đối tượng | Supplier ID, customer ID, item ID, employee/asset ID theo quyền |
| Tổ chức | Legal entity, business unit, cost center, warehouse |
| Thời gian | Document date, posting date, fiscal period, effective date |
| Giá trị | Currency, amount range, quantity |
| Trạng thái | Approved, posted, paid, closed, returned, cancelled |
| Quan hệ | Source document, reference invoice, shipment, payment, journal |
| Tài liệu | Document type, filename, attachment ID, contract ID |

Không dùng tên hiển thị hoặc số chứng từ đơn lẻ làm khóa duy nhất nếu nó có thể lặp giữa pháp nhân hoặc hệ thống nguồn. Nên kết hợp Source System + Legacy ID + Legal Entity hoặc một archive record ID duy nhất.

### 5.3. Tìm kiếm chính xác và tìm kiếm gần đúng

- Exact search phù hợp với ID, số chứng từ và mã đã chuẩn hóa.
- Filter search phù hợp với pháp nhân, ngày, kỳ, trạng thái và đối tác.
- Fuzzy search phù hợp với tên hoặc mô tả khi người dùng không nhớ chính xác.
- Full-text search có thể hỗ trợ nội dung tài liệu nếu được phép trích xuất và lập chỉ mục.

Kết quả fuzzy/full-text phải hiển thị nguồn và mức phù hợp, tránh khiến người dùng nhầm một tài liệu tương tự với chứng từ đúng. Với hồ sơ pháp lý/tài chính, cần xác nhận ID và metadata trước khi dùng làm bằng chứng.

## 6. Thiết kế metadata và chỉ mục archive

### 6.1. Metadata tối thiểu

Mỗi archive record nên có:

- Archive Record ID.
- Source System ID và Legacy Record ID.
- Record/document type.
- Legal Entity và organizational scope.
- Document number, date, posting date và fiscal period nếu áp dụng.
- Supplier/customer/item/asset ID liên quan.
- Currency, amount hoặc quantity khi cần tìm kiếm.
- Status tại thời điểm lưu.
- Related record IDs và parent/child relationship.
- Attachment IDs, file format, page count hoặc rendition.
- Source extraction batch, extraction timestamp và archive timestamp.
- Content hash/checksum, signature/validation result nếu áp dụng.
- Retention class, retention start/event, expiry/review date.
- Legal hold status và access classification.
- Migration/validation status và source evidence.

Chỉ thu thập metadata cần cho tra cứu, kiểm soát và nghĩa vụ lưu trữ. Không đưa trường nhạy cảm vào chỉ mục tìm kiếm rộng nếu người dùng không có nhu cầu và quyền phù hợp.

### 6.2. Mô hình record và tài liệu

Một chứng từ ERP có thể gồm header, lines, distributions, tax details, approval history và nhiều attachment. Archive nên giữ được cấu trúc hoặc tạo package có quan hệ rõ:

~~~text
Archive Case: AP-INV-C01-2024-000184
  Source: Legacy ERP-A / Invoice ID 781245
  Header
    Supplier: SUP-0042
    Legal entity: C01
    Invoice number: INV-2024-0184
    Posting date: 2024-08-12
  Lines and distributions
  PO / GR references
  Approval history
  Tax and accounting details
  Attachments
    Original invoice PDF
    Goods receipt evidence
    Approval document
  Integrity manifest
~~~

Đây là cấu trúc minh họa. Cần xác định cách archive lưu dữ liệu quan hệ: bảng đã chuẩn hóa, package JSON/XML, PDF rendition kèm metadata hay mô hình kết hợp. Nếu chỉ lưu PDF, có thể mất khả năng tìm theo line, account, lot hoặc quan hệ giao dịch.

### 6.3. Giữ ngữ nghĩa lịch sử

Khi xem chứng từ cũ, cần biết:

- Tên và mã đối tác tại thời điểm giao dịch.
- Cơ cấu pháp nhân/đơn vị có hiệu lực khi đó.
- Currency, UoM, tax code và chart of accounts version.
- User/role và cấp phê duyệt tại thời điểm xử lý.
- Trạng thái chứng từ, kỳ kế toán và thời điểm ghi sổ.
- Mã trạng thái và mã lỗi theo phiên bản hệ thống cũ.

Nếu master data thay đổi sau này, không để màn hình archive tự động thay tên/mã hiện tại vào lịch sử mà không phân biệt snapshot. Có thể hiển thị cả giá trị tại thời điểm giao dịch và thông tin hiện tại, ghi rõ nguồn và thời điểm.

## 7. Ma trận thời hạn lưu theo chính sách được xác nhận

### 7.1. Không tự đặt thời hạn lưu

Thời hạn lưu hồ sơ phụ thuộc loại hồ sơ, mục đích xử lý, pháp nhân, quốc gia, ngành nghề, hợp đồng và quy định áp dụng. Không có một con số duy nhất đúng cho mọi loại dữ liệu ERP.

**Legal/Compliance và chủ sở hữu hồ sơ phải xác nhận retention schedule trước khi di chuyển hoặc xóa dữ liệu.** Nhóm dự án có thể đề xuất phân loại và thu thập yêu cầu, nhưng không tự kết luận thời hạn pháp lý hoặc thay thế ý kiến chuyên môn.

Với mỗi loại hồ sơ, phải ghi:

- Record class và mô tả phạm vi.
- Pháp nhân/quốc gia/đơn vị áp dụng.
- Mục đích lưu và nguồn chính sách/quy định đã xác nhận.
- Sự kiện bắt đầu tính thời hạn (retention trigger).
- Thời hạn hoặc ngày xem xét/hết hạn đã được duyệt.
- Người chịu trách nhiệm và người phê duyệt.
- Legal hold/exception có thể áp dụng không.
- Hành động khi hết hạn: review, archive extension, anonymize hoặc secure disposal.
- Bằng chứng phê duyệt và version của retention schedule.

### 7.2. Ví dụ cấu trúc retention schedule

| Record class | Ví dụ hồ sơ | Trigger cần xác nhận | Retention rule | Owner xác nhận |
|---|---|---|---|---|
| GL/financial books | Journal, ledger, reconciliation | Kết thúc kỳ/năm tài chính hoặc sự kiện khác theo chính sách | Chờ Legal/Finance xác nhận theo pháp nhân | Controller + Legal |
| AP/AR documents | Invoice, payment, receipt, credit memo | Ngày chứng từ, thanh toán cuối hoặc kết thúc quan hệ | Chờ xác nhận theo loại hồ sơ và nghĩa vụ liên quan | Finance/Tax + Legal |
| Procurement | PO, RFQ, quotation, contract, GR | Hoàn tất hợp đồng/giao dịch hoặc sự kiện quy định | Chờ xác nhận theo chính sách mua sắm/hợp đồng | Procurement + Legal |
| Sales | SO, delivery, invoice, returns | Hoàn tất giao hàng/thanh toán hoặc sự kiện quy định | Chờ xác nhận theo hồ sơ thương mại và thuế | Sales/Finance + Legal |
| Inventory | Lot/serial, movement, count, adjustment | Ngày giao dịch, ngày hết hạn hoặc sự kiện sản phẩm | Chờ xác nhận theo sản phẩm/ngành | Supply Chain + Legal |
| Tax/e-invoice | Tax filing, invoice payload, acknowledgement | Kỳ kê khai/ngày phát hành hoặc trigger pháp lý | Chờ Tax/Legal xác nhận theo jurisdiction | Tax Owner + Legal |
| HR/personnel | Hồ sơ nhân sự và truy cập | Sự kiện nhân sự hoặc mục đích xử lý kết thúc | Chờ HR/Legal xác nhận; hạn chế dữ liệu cá nhân | HR Data Owner + Legal |
| Audit/security | Access log, approval trail, security incident | Ngày log/sự kiện điều tra | Chờ Security/Compliance xác nhận | Security + Compliance |
| Contract/legal case | Hợp đồng, tranh chấp, legal correspondence | Kết thúc hợp đồng/vụ việc hoặc trigger pháp lý | Chờ Legal xác nhận | Legal Owner |

Các ô “chờ xác nhận” là trạng thái cần xử lý trong dự án, không phải giá trị retention mặc định. Không triển khai job xóa tự động cho record class chưa có rule được phê duyệt.

### 7.3. Retention trigger quan trọng hơn ngày tạo file

Không phải mọi thời hạn đều bắt đầu từ ngày record được tạo. Trigger có thể là:

- Ngày phát hành hoặc ngày ghi sổ.
- Ngày kết thúc kỳ kế toán.
- Ngày thanh toán cuối cùng.
- Ngày hoàn tất hợp đồng hoặc giao hàng.
- Ngày nhân sự chấm dứt quan hệ.
- Ngày kết thúc tranh chấp/kiểm toán.
- Ngày kết thúc mục đích xử lý dữ liệu.

Trigger phải được định nghĩa rõ trong retention schedule. Nếu có nhiều trigger áp dụng, Legal/Compliance phải xác nhận cách tính, chẳng hạn chọn mốc muộn hơn hoặc có quy tắc riêng cho từng loại hồ sơ.

### 7.4. Retention class và policy version

Mỗi record archive nên tham chiếu:

- Retention class ID.
- Policy/schedule version.
- Jurisdiction/legal entity.
- Retention trigger type và trigger date.
- Review/expiry date được tính theo rule đã duyệt.
- Legal hold flag/status.
- Disposal eligibility và approval status.

Nếu policy thay đổi, không ghi đè lịch sử khiến không thể biết record đã được phân loại theo phiên bản nào. Cần đánh giá tác động, chuyển version theo quyết định có thẩm quyền và lưu audit.

## 8. Legal hold và yêu cầu bảo toàn hồ sơ

### 8.1. Legal hold là gì?

Legal hold là chỉ thị tạm dừng việc xóa, tiêu hủy hoặc thay đổi một số hồ sơ vì có tranh chấp, điều tra, kiểm toán hoặc yêu cầu hợp lệ cần bảo toàn chứng cứ. Phạm vi hold phải do Legal/Compliance hoặc người có thẩm quyền xác định.

Một hồ sơ đủ điều kiện hết hạn theo retention schedule vẫn có thể phải tiếp tục lưu nếu đang chịu legal hold. Vì vậy, disposal engine phải kiểm tra hold trước khi đưa hồ sơ vào quy trình tiêu hủy.

### 8.2. Thông tin cần quản lý

| Trường | Nội dung |
|---|---|
| Hold ID | Mã legal hold |
| Authority/request | Người/cơ quan có thẩm quyền hoặc hồ sơ yêu cầu |
| Matter/case reference | Mã vụ việc/kiểm toán/tranh chấp |
| Scope | Pháp nhân, đối tác, loại hồ sơ, thời gian, hệ thống |
| Custodian/owner | Người quản lý và người thực hiện |
| Hold start/end | Ngày bắt đầu và ngày giải phóng hold |
| Preservation action | Cách bảo toàn bản ghi, tài liệu và log |
| Acknowledgement | Xác nhận các hệ thống/kho đã áp dụng hold |
| Release approval | Người duyệt gỡ hold và bằng chứng |

### 8.3. Kiểm soát hold

- Áp dụng hold tới archive, ERP cũ còn hoạt động, backup liên quan và consumer systems theo phạm vi.
- Chặn disposal job cho các record thuộc hold.
- Bảo toàn bản gốc và metadata; hạn chế sửa nội dung.
- Ghi nhận ai đã xem, xuất, sao chép hoặc thay đổi trạng thái hold.
- Có báo cáo record đang hold, owner và ngày rà soát.
- Chỉ gỡ hold khi có quyết định chính thức và cập nhật audit.

Không tự suy luận một yêu cầu tra cứu thông thường là legal hold. Cần có mã vụ việc, phạm vi và thẩm quyền rõ.

## 9. Kiến trúc kho lưu trữ hệ cũ

### 9.1. Các thành phần logic

Một kiến trúc archive có thể gồm:

~~~text
Legacy ERP / DMS / File Share / External Applications
                  |
                  v
          Extraction and Profiling
                  |
                  v
       Transformation / Normalization
                  |
                  v
        Validation and Reconciliation
                  |
                  v
        Archive Ingestion Gateway
           /             \
          v               v
  Record/Data Store   Document/Object Store
          \               /
           v             v
        Metadata Index / Search
                  |
                  v
       Access Portal / Retrieval API
                  |
          Audit / Monitoring
                  |
       Retention / Legal Hold
                  |
       Review / Secure Disposal
~~~

Đây là kiến trúc logic, không phải yêu cầu phải mua một sản phẩm cụ thể. Một nền tảng có thể tích hợp nhiều dịch vụ, nhưng trách nhiệm của từng thành phần phải rõ.

### 9.2. Lựa chọn cách lưu dữ liệu

| Cách lưu | Ưu điểm | Hạn chế/câu hỏi |
|---|---|---|
| **Structured archive** | Tìm theo trường, lọc và nối quan hệ tốt | Cần schema, mapping và quản lý version |
| **Document archive** | Dễ giữ bản PDF/scan/file gốc và metadata | Không thay thế toàn bộ quan hệ giao dịch |
| **Read-only legacy application** | Có thể giữ giao diện và logic tra cứu quen thuộc | Chi phí license/hạ tầng, bảo mật và phụ thuộc runtime |
| **Hybrid archive** | Kết hợp dữ liệu có cấu trúc, tài liệu và một phần ứng dụng cũ | Cần thiết kế source of truth và liên kết nhất quán |

Một giải pháp phổ biến là hybrid: lưu header/line/metadata có cấu trúc để tìm kiếm, giữ bản tài liệu gốc trong document store và lưu liên kết tới snapshot/report hoặc ứng dụng chỉ đọc trong giai đoạn chuyển tiếp.

### 9.3. Định dạng và khả năng đọc lâu dài

Định dạng archive nên được lựa chọn theo khả năng mở, tính toàn vẹn, khả năng render và yêu cầu chứng cứ:

- Dữ liệu có cấu trúc: định dạng trao đổi được mô tả schema/version, kèm encoding và data dictionary.
- Tài liệu: giữ file gốc và, khi cần, tạo rendition để xem/in; ghi rõ bản gốc hay bản thể hiện.
- Báo cáo: lưu tiêu chí lọc, thời điểm chạy, nguồn dữ liệu và version định nghĩa.
- Log/audit: giữ timestamp, timezone, actor, action, source và correlation ID.
- File nhị phân chuyên dụng: giữ thông tin phần mềm/phiên bản cần để đọc hoặc tạo bản thể hiện.

Không chỉ giữ file mà không giữ phần mềm/metadata giải nghĩa. Một file có thể còn nguyên nhưng không còn ứng dụng để mở hoặc không biết đơn vị tiền, mã trạng thái và cách diễn giải trường.

### 9.4. Tách archive data và access layer

Người dùng nên truy cập qua portal hoặc API có xác thực, phân quyền và audit. Không cấp quyền truy cập trực tiếp database/object store cho người dùng nghiệp vụ nếu không có nhu cầu kỹ thuật được phê duyệt.

Access layer chịu trách nhiệm:

- Xác thực người dùng và role.
- Kiểm tra phạm vi pháp nhân, record class và legal hold.
- Áp dụng filter/row-level access nếu cần.
- Trả kết quả có nguồn, thời điểm và trạng thái integrity.
- Ghi log truy vấn, xem, download và export.
- Giới hạn số lượng/tốc độ truy vấn và cảnh báo hành vi bất thường.

## 10. Tính toàn vẹn, xác thực và chuỗi lưu giữ

### 10.1. Bảo toàn nội dung

Đối với hồ sơ có giá trị tài chính, pháp lý hoặc kiểm toán, cần chứng minh dữ liệu/tài liệu không bị thay đổi ngoài quy trình được phép.

Biện pháp có thể gồm:

- Checksum/hash cho file hoặc package.
- Manifest liệt kê record, attachment, source ID và thời điểm trích xuất.
- Read-only/immutable storage hoặc object lock nếu phù hợp.
- Digital signature hoặc timestamp service khi policy yêu cầu.
- Audit log append-only hoặc được bảo vệ khỏi sửa/xóa trái phép.
- Quyền tách biệt giữa người nạp dữ liệu, người quản trị và người truy xuất.
- Kiểm tra định kỳ tính toàn vẹn và khả năng đọc file.

Checksum giúp phát hiện thay đổi nội dung so với hash đã ghi nhận; nó không tự chứng minh nguồn dữ liệu ban đầu đúng hoặc người tạo có thẩm quyền. Cần kết hợp extraction log, approval, manifest và reconciliation.

### 10.2. Manifest archive

Một manifest minh họa:

~~~yaml
archive_batch_id: ARC-LEGACY-2027-001
source_system: LEGACY-ERP-A
source_version: 8.4
legal_entity_scope:
  - C01
record_class: AP_INVOICE
extraction_period:
  from: 2020-01-01
  to: 2024-12-31
extracted_at: 2027-01-10T02:00:00Z
record_count: 125000
attachment_count: 119500
schema_version: AP-ARCHIVE-2
validation_status: PENDING_RECONCILIATION
integrity_manifest: ARC-LEGACY-2027-001.sha256
retention_schedule_version: RET-2027-01
legal_hold_check: COMPLETED
~~~

Đây là ví dụ cấu trúc, không phải số liệu thực. Manifest thật phải phản ánh đúng nguồn, thời điểm, timezone, số lượng, schema, checksum, phạm vi và kết quả kiểm tra. Không tự ghi trạng thái PASS trước khi đối soát.

### 10.3. Chain of custody

Khi hồ sơ được trích xuất, chuyển, nạp, truy cập hoặc cung cấp cho bên có thẩm quyền, cần giữ chuỗi bằng chứng:

1. Ai yêu cầu và ai phê duyệt extraction/export?
2. Nguồn, phạm vi, truy vấn và thời điểm trích xuất là gì?
3. File/package được tạo bởi công cụ nào, version nào, checksum nào?
4. Ai nhận, chuyển và nạp; có xác nhận số lượng/hash không?
5. Record được lưu ở vị trí nào, với retention class và access policy nào?
6. Ai truy cập/xuất, mục đích, thời điểm và phạm vi nào?
7. Bản sao cung cấp ra ngoài được tạo từ record nào, có redaction nào?

Không gửi file qua kênh không được phê duyệt hoặc không ghi nhận người nhận khi hồ sơ nhạy cảm.

## 11. Bảo mật và phân quyền tra cứu

### 11.1. Phân loại truy cập

| Nhóm dữ liệu | Người có thể được cấp quyền | Kiểm soát |
|---|---|---|
| Tài chính/kế toán | Finance, Controller, Internal Audit theo scope | Legal entity, period, record class |
| Mua hàng/nhà cung cấp | Procurement, AP, Legal theo nhu cầu | Supplier/site scope, bank data masking |
| Bán hàng/khách hàng | Sales, AR, Customer Service theo scope | Customer/region, personal data masking |
| Kho/lô/serial | Warehouse, Quality, Supply Chain | Site/warehouse, product scope |
| Nhân sự | HR và người có thẩm quyền | Hạn chế dữ liệu cá nhân, purpose limitation |
| Legal hold/case | Legal/Compliance và custodians được chỉ định | Matter-level access và audit |
| Audit/security log | Security, Compliance, Internal Audit | Quyền đọc riêng, log truy cập |

Đây là mô hình tham khảo; tổ chức cần xác định role và phạm vi cụ thể. Không cấp quyền toàn bộ archive cho một nhóm chỉ vì họ có quyền tra cứu một phân hệ trong ERP mới.

### 11.2. Kiểm soát bảo mật

- SSO/MFA hoặc cơ chế xác thực được tổ chức phê duyệt.
- Role-based và, khi cần, attribute/row-level access.
- Mask thông tin ngân hàng, định danh cá nhân và trường nhạy cảm.
- Mã hóa dữ liệu khi truyền và lưu theo tiêu chuẩn tổ chức.
- Quản lý khóa mã hóa và quyền administrator riêng biệt.
- Audit cho search, view, download, print, export và thay đổi quyền.
- Giới hạn bulk export, watermark hoặc approval với bộ hồ sơ nhạy cảm.
- Review quyền định kỳ và thu hồi khi người dùng đổi vai trò/nghỉ việc.
- Theo dõi truy cập bất thường và có quy trình xử lý incident.

### 11.3. Tìm kiếm cũng là một hoạt động truy cập dữ liệu

Không chỉ trang chi tiết mới cần kiểm soát. Kết quả tìm kiếm có thể tiết lộ tên khách hàng, số tiền, số tài khoản, nhân sự hoặc nội dung tranh chấp. Search index phải áp dụng cùng phạm vi quyền; snippet và autocomplete cũng không được tiết lộ dữ liệu ngoài quyền.

### 11.4. Cung cấp bản sao hồ sơ

Quy trình export nên ghi:

- Người yêu cầu, mục đích và căn cứ.
- Record/document IDs, pháp nhân và khoảng thời gian.
- Người phê duyệt nếu yêu cầu thuộc diện cần duyệt.
- Redaction/masking đã áp dụng.
- File name, checksum, thời điểm tạo và người nhận.
- Kênh truyền, thời hạn link và xác nhận nhận.

Không mặc định mọi người dùng được tải hàng loạt tài liệu chỉ vì họ xem được từng chứng từ.

## 12. Thực hiện retention review và tiêu hủy an toàn

### 12.1. Retention không đồng nghĩa tự động xóa

Khi tới ngày review/expiry, record cần đi qua quy trình đánh giá:

1. Xác định retention class và policy version đang áp dụng.
2. Tính trigger/expiry theo rule đã được Legal/Compliance xác nhận.
3. Kiểm tra legal hold, audit, tranh chấp, điều tra và yêu cầu bảo toàn khác.
4. Kiểm tra giao dịch, hợp đồng hoặc nghĩa vụ liên quan còn mở không.
5. Lấy phê duyệt của record owner và người có thẩm quyền.
6. Thực hiện hành động được duyệt: tiếp tục lưu, chuyển lớp lưu trữ, anonymize hoặc tiêu hủy an toàn.
7. Ghi nhận số lượng, phương pháp, người thực hiện, người duyệt và bằng chứng.

Không tạo job tự động xóa chỉ dựa vào ngày tạo record. Job phải dùng retention class, trigger, policy version, legal hold và trạng thái approval.

### 12.2. Các hành động khi tới hạn

| Hành động | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| **Retain** | Tiếp tục lưu theo rule hoặc quyết định mới | Nghĩa vụ còn tồn tại hoặc owner xác nhận cần thiết |
| **Move to lower-cost tier** | Chuyển sang lớp lưu trữ chi phí thấp hơn | Tần suất tra cứu thấp nhưng vẫn cần giữ |
| **Review/extend** | Rà soát và gia hạn theo căn cứ được duyệt | Có thay đổi policy, tranh chấp hoặc nhu cầu |
| **Anonymize** | Loại bỏ khả năng nhận diện cá nhân khi phù hợp | Mục đích thống kê/nghiên cứu còn tồn tại và được phép |
| **Secure disposal** | Xóa/tiêu hủy theo quy trình được phê duyệt | Đã hết mục đích và nghĩa vụ lưu, không có hold |

Anonymization phải được đánh giá để bảo đảm không thể tái nhận diện một cách không phù hợp. Pseudonymization hoặc masking không tự động đồng nghĩa dữ liệu đã được ẩn danh hoàn toàn.

### 12.3. Tiêu hủy an toàn

Quy trình tiêu hủy cần xác định:

- Phạm vi record, attachment, bản sao, index và replica.
- Cách xử lý backup và bản sao trong hệ thống tiêu thụ theo chính sách.
- Phương pháp xóa logic, crypto-erasure hoặc tiêu hủy vật lý theo nền tảng.
- Người thực hiện và người phê duyệt độc lập.
- Kiểm tra legal hold trước và ngay tại thời điểm xử lý.
- Kết quả, timestamp, số lượng, lỗi và bằng chứng.
- Cách giữ disposal certificate/record mà không giữ lại nội dung đã phải tiêu hủy.

Không hứa xóa ngay khỏi mọi backup nếu công nghệ lưu backup theo chu kỳ. Phải mô tả rõ thời điểm hết hạn bản sao, cơ chế crypto-erasure nếu có và cách ngăn dữ liệu được phục hồi trở lại archive đang hoạt động.

### 12.4. Disposal register

| Trường | Nội dung |
|---|---|
| Disposal batch ID | Mã đợt xử lý |
| Record class/scope | Loại hồ sơ, pháp nhân và khoảng thời gian |
| Policy/version | Retention rule đã áp dụng |
| Candidate count | Số record đủ điều kiện review |
| Hold check | Kết quả kiểm tra legal hold |
| Open obligation check | Kết quả kiểm tra giao dịch/nghĩa vụ còn mở |
| Owner/approver | Người xác nhận và phê duyệt |
| Action | Retain, extend, anonymize, dispose |
| Execution result | Thành công, lỗi, số lượng |
| Evidence/certificate | Biên bản và bằng chứng |

## 13. Kế hoạch trích xuất và nạp archive

### 13.1. Các bước migration

1. **Inventory:** xác định hệ thống, đối tượng, tài liệu, pháp nhân và khoảng thời gian.
2. **Policy mapping:** gán record class, retention schedule version, hold scope và owner.
3. **Profiling:** kiểm tra schema, completeness, encoding, quan hệ, duplicate và chất lượng.
4. **Scope freeze:** chốt dữ liệu phải archive, dữ liệu chuyển sang ERP mới và dữ liệu không cần giữ theo quyết định được duyệt.
5. **Extraction design:** xác định truy vấn, batch, watermark, snapshot và cách lấy attachment/audit.
6. **Transformation:** chuẩn hóa format, metadata, ID, timezone và mapping; giữ nguyên giá trị nguồn cần thiết.
7. **Ingestion:** nạp dữ liệu và tài liệu vào archive, ghi batch/record status.
8. **Validation:** kiểm tra hash, schema, record count, relationships và khả năng mở tài liệu.
9. **Reconciliation:** so sánh nguồn/đích theo record class, pháp nhân, kỳ, số tiền và trạng thái.
10. **Search/UAT:** người dùng tra cứu theo kịch bản thực tế và xác nhận nội dung.
11. **Sign-off:** Data Owner, Finance, Legal/Compliance, IT và business owner chấp nhận phạm vi.
12. **Cutover:** chuyển người dùng sang archive, khóa quyền ghi ở hệ cũ theo kế hoạch.
13. **Decommission:** chỉ ngừng hệ thống cũ khi các điều kiện đã đạt và có quyết định chính thức.

### 13.2. Chiến lược trích xuất

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| **Full historical extract** | Trích toàn bộ dữ liệu trong scope một lần hoặc theo nhiều batch | Dữ liệu ổn định, khối lượng có thể xử lý |
| **Partition by period/entity** | Chia theo năm, kỳ, pháp nhân hoặc module | Dữ liệu lớn, cần đối soát từng phần |
| **Incremental/delta** | Trích thay đổi sau snapshot ban đầu | Hệ cũ còn phát sinh giao dịch trong giai đoạn chuyển tiếp |
| **Document-first** | Nạp tài liệu gốc và metadata trước | Tài liệu có giá trị tra cứu cao, dữ liệu cấu trúc cần bổ sung |
| **Hybrid** | Kết hợp record, document, snapshot và delta | Nhiều loại dữ liệu và nhu cầu tra cứu khác nhau |

Nếu hệ cũ tiếp tục ghi giao dịch trong thời gian migration, cần watermark/CDC hoặc delta extract để tránh bỏ sót. Chốt rõ thời điểm đóng giao dịch, batch cuối và cách xử lý record phát sinh sau snapshot.

### 13.3. Đối soát nguồn và archive

Không chỉ so tổng số record. Đối soát theo:

- Số record theo loại, pháp nhân, kỳ, trạng thái và batch.
- Số attachment, dung lượng, định dạng và file không mở được.
- Tổng tiền theo currency, kỳ, tài khoản và loại giao dịch khi phù hợp.
- Quan hệ header/line, PO–GR–invoice–payment, SO–shipment–invoice–receipt.
- Số record duplicate, rejected, skipped và exception.
- Checksum/hash và manifest.
- Khả năng tìm kiếm, mở và tải bản đúng quyền.

Sai lệch phải có reconciliation item, owner, nguyên nhân, quyết định xử lý và trạng thái. Không ký PASS chỉ vì số lượng tổng gần bằng nhau.

### 13.4. Giữ nguyên bản gốc và bản chuyển đổi

Khi chuyển dữ liệu:

- Giữ file gốc hoặc snapshot nguồn theo chính sách.
- Lưu mapping từ source ID sang archive ID.
- Ghi transform rule/version và batch ID.
- Không sửa giá trị nguồn để làm sạch mà không giữ dấu vết.
- Nếu tạo rendition PDF hoặc bản chuẩn hóa, liên kết với file gốc và ghi rõ loại bản.
- Lưu timezone, encoding và định nghĩa mã trạng thái.

## 14. Decommission hệ thống cũ

### 14.1. Điều kiện trước khi tắt

Chỉ decommission khi đã xác nhận:

- Inventory và scope dữ liệu đã được duyệt.
- Archive đã nạp đủ dữ liệu và tài liệu trong scope.
- Reconciliation và integrity check đạt hoặc ngoại lệ đã được phê duyệt.
- Legal/Compliance xác nhận retention schedule và legal hold.
- Người dùng hoàn thành UAT tra cứu theo kịch bản.
- Quyền truy cập, audit, export và support đã hoạt động.
- Consumer/integration không còn phụ thuộc hệ cũ hoặc đã có phương án chuyển.
- Backup cuối, cấu hình, license và tài liệu kỹ thuật được xử lý theo kế hoạch.
- Có owner vận hành archive, SLA, chi phí và vendor support.
- Có quyết định chính thức cho phép shutdown/decommission.

### 14.2. Những gì cần giữ ngoài dữ liệu

- Phiên bản ứng dụng, database schema và data dictionary.
- Mã hóa, collation, timezone, code page và định nghĩa mã trạng thái.
- Tài liệu tích hợp, API contract, mapping và batch schedule.
- Cách tính báo cáo, posting logic và chart/account mapping tại thời điểm đó.
- Runbook extraction, restore nếu còn cần, archive retrieval và incident.
- License/third-party dependency cần thiết để đọc dữ liệu hoặc tái tạo bản thể hiện.
- Bằng chứng sign-off, test và reconciliation.

Không nhất thiết giữ toàn bộ source code hoặc runtime mãi mãi. Quyết định dựa trên khả năng đọc dữ liệu, nghĩa vụ, quyền sử dụng và chi phí; cần ghi rõ những thành phần nào phải giữ để archive còn giải nghĩa được hồ sơ.

### 14.3. Ngừng quyền ghi và đóng hệ thống theo giai đoạn

Một cách tiếp cận an toàn:

1. Freeze thay đổi master/config ở hệ cũ.
2. Chuyển giao dịch mới sang ERP mới theo cutover.
3. Giữ hệ cũ read-only trong thời gian chuyển tiếp nếu cần.
4. Chạy final delta extract và đối soát.
5. Chuyển người dùng sang archive portal/API.
6. Theo dõi truy vấn thực tế và xử lý gap.
7. Tắt các dịch vụ ghi, job và integration không còn dùng.
8. Decommission hạ tầng theo phê duyệt.

Không để read-only system tiếp tục có batch hoặc interface ghi ngầm. Phải xác nhận các tài khoản service, scheduler, integration endpoint và quyền admin.

## 15. Vận hành kho lưu trữ và hỗ trợ tra cứu

### 15.1. Mô hình vận hành

| Vai trò | Trách nhiệm |
|---|---|
| **Archive Service Owner** | Chịu trách nhiệm dịch vụ, SLA, chi phí và lộ trình |
| **Records/Retention Owner** | Quản lý record class, retention schedule, hold và disposal |
| **Business Data Owner** | Xác nhận nội dung, metadata và nhu cầu tra cứu |
| **Archive Administrator** | Quản lý nền tảng, index, storage, backup và cấu hình |
| **Security/Identity Owner** | Quản lý xác thực, role, quyền và access review |
| **Service Desk** | Tiếp nhận yêu cầu tra cứu, lỗi truy cập và hướng dẫn |
| **Legal/Compliance** | Xác nhận yêu cầu lưu, legal hold và cung cấp hồ sơ theo thẩm quyền |

### 15.2. Service level cần thống nhất

Định nghĩa các mục tiêu:

- Thời gian phản hồi search và mở hồ sơ theo kích thước/phạm vi.
- Availability của portal/API và cửa sổ bảo trì.
- Thời gian hoàn thành yêu cầu export hoặc bộ hồ sơ đặc biệt.
- Thời gian khôi phục archive service và mục tiêu mất dữ liệu nếu có thay đổi metadata.
- Thời gian xử lý lỗi đồng bộ, file không đọc được hoặc index thiếu.
- Thời gian phản hồi yêu cầu Legal/Audit theo mức ưu tiên.

Không đưa SLA số cụ thể nếu chưa có tải, kiến trúc và cam kết nhà cung cấp. Hãy đo trên tập dữ liệu đại diện và thống nhất với business owner.

### 15.3. Giám sát vận hành

Theo dõi:

- Dung lượng object store/database/index và tốc độ tăng.
- Tỷ lệ ingest thành công, lỗi validation, batch trễ và retry.
- Số record không có metadata bắt buộc hoặc thiếu attachment.
- Search latency, open/download success và lỗi phân quyền.
- Checksum mismatch, file corruption và kết quả integrity scan.
- Legal hold chưa được áp dụng tới consumer hoặc record liên quan.
- Retention review quá hạn và disposal job bị chặn.
- Access bất thường, bulk export và quyền admin.
- Backup/restore của metadata, index và cấu hình archive.

### 15.4. Quy trình yêu cầu tra cứu

1. Người dùng đăng nhập và chọn mục đích tra cứu.
2. Tìm theo ID hoặc filter phù hợp.
3. Hệ thống kiểm tra quyền trên từng record và attachment.
4. Người dùng xem metadata, trạng thái integrity và quan hệ chứng từ.
5. Nếu cần bản sao, gửi yêu cầu export theo chính sách.
6. Người có thẩm quyền phê duyệt nếu thuộc diện hạn chế.
7. Archive tạo package, hash và audit event.
8. Người nhận được xác thực; link/file có thời hạn và kênh truyền phù hợp.
9. Hệ thống lưu log truy vấn, xem, tải và xác nhận.

Nếu không tìm thấy hồ sơ, service desk cần ghi tiêu chí tìm, source system, phạm vi, khoảng thời gian và kết quả kiểm tra. Không kết luận dữ liệu không tồn tại chỉ vì một lần tìm theo tên không có kết quả.

## 16. Tình huống thực hành: tra cứu bộ hồ sơ AP cũ

> **Tình huống giả định:** Công ty An Phú đã chuyển sang ERP mới. Một invoice của nhà cung cấp được ghi nhận trong ERP cũ vào kỳ năm 2023. Internal Audit yêu cầu tra cứu bộ hồ sơ để kiểm tra chênh lệch PO–GR–invoice và bằng chứng duyệt. Các mã và dữ kiện dưới đây chỉ dùng để học tập.

### 16.1. Yêu cầu tra cứu

| Trường | Dữ kiện |
|---|---|
| Request ID | ARC-REQ-0231 |
| Requester | Internal Audit |
| Legal entity | C01 |
| Legacy invoice number | AP-INV-2023-00871 |
| Supplier legacy ID | SUP-0042 |
| Fiscal period | 2023-09 |
| Document type | AP invoice |
| Purpose | Kiểm tra đối chiếu ba bên và phê duyệt |
| Required records | Invoice header/lines, PO, GR, approval history, GL posting, attachments |
| Access scope | C01 và quyền Audit được phê duyệt |

### 16.2. Kết quả archive cần trả về

Archive tìm theo Source System + Legacy Invoice ID + Legal Entity, sau đó hiển thị:

- Invoice header, dòng hàng, currency, tax và posting status.
- PO liên quan và phiên bản PO tại thời điểm phát hành.
- Goods receipt và các lần nhận từng phần.
- Kết quả match, tolerance và exception nếu có.
- Approval history gồm người duyệt/role tại thời điểm giao dịch.
- GL journal, account mapping và fiscal period.
- File invoice gốc, chứng từ nhận hàng và tài liệu phê duyệt.
- Manifest, checksum và archive batch.

Không chỉ trả PDF invoice. Yêu cầu kiểm tra chênh lệch cần cả quan hệ chứng từ, rule và bằng chứng phê duyệt.

### 16.3. Quy trình cung cấp hồ sơ

1. Xác thực requester và kiểm tra quyền Audit trên C01.
2. Kiểm tra record class, retention status và legal hold.
3. Xác nhận archive record khớp đúng invoice ID, supplier và kỳ.
4. Kiểm tra attachment mở được và checksum khớp manifest.
5. Kiểm tra đủ PO, GR, approval, posting và quan hệ.
6. Nếu export, tạo package có danh mục file, hash và timestamp.
7. Ghi người phê duyệt, người tạo export và người nhận.
8. Lưu kết quả yêu cầu và xác nhận Internal Audit nhận được bộ hồ sơ.

### 16.4. Nếu thiếu một chứng từ

Nếu archive có invoice và PO nhưng thiếu GR:

- Ghi exception ARC-EX-017 với source ID, batch và record class.
- Kiểm tra extraction log, nguồn legacy và attachment repository.
- Xác định GR chưa được trích, bị lỗi transform hay không tồn tại trong hệ cũ.
- Giao owner kho/IT xử lý và ghi bằng chứng.
- Không tự tạo một GR mới trong archive để lấp chỗ trống.
- Thông báo giới hạn cho requester và cung cấp phần hồ sơ đã xác minh nếu được phép.
- Chỉ đóng exception khi có kết quả điều tra và quyết định rõ.

## 17. Kiểm thử archive và tra cứu

### 17.1. Bộ kiểm thử chức năng

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ARC-F-01 | Tìm invoice bằng legacy ID + pháp nhân | Trả đúng một hồ sơ hoặc giải thích nếu nhiều kết quả |
| ARC-F-02 | Tìm theo supplier, kỳ và loại chứng từ | Trả đúng phạm vi và filter |
| ARC-F-03 | Mở invoice có nhiều line và attachment | Header, line, file và quan hệ đầy đủ |
| ARC-F-04 | Truy vết PO–GR–invoice–payment | Mở được chuỗi liên quan và trạng thái lịch sử |
| ARC-F-05 | Tìm theo mã cũ đã được alias sau merge | Điều hướng tới survivor nhưng vẫn giữ old ID |
| ARC-F-06 | Search fuzzy theo tên gần giống | Hiển thị nhiều candidate, không tự khẳng định record đúng |

### 17.2. Bộ kiểm thử bảo mật và retention

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ARC-S-01 | User C01 tìm hồ sơ C02 không thuộc quyền | Không lộ record hoặc snippet |
| ARC-S-02 | User không có quyền xem bank details | Trường nhạy cảm được mask/chặn |
| ARC-S-03 | Bulk export ngoài quyền | Bị chặn hoặc yêu cầu phê duyệt |
| ARC-R-01 | Record đến hạn nhưng đang legal hold | Không được đưa vào disposal |
| ARC-R-02 | Record chưa có retention policy được duyệt | Không chạy disposal tự động |
| ARC-R-03 | Gỡ hold thiếu approval | Không giải phóng hold |
| ARC-R-04 | Disposal đã được duyệt | Có disposal record/certificate và audit |

### 17.3. Bộ kiểm thử integrity và migration

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ARC-I-01 | Hash file khớp manifest | PASS |
| ARC-I-02 | File bị thay đổi sau ingest | Phát hiện mismatch và cảnh báo |
| ARC-I-03 | Record count theo batch/pháp nhân | Khớp nguồn hoặc có reconciliation exception |
| ARC-I-04 | Attachment không mở được | Vào error queue, không đánh dấu complete |
| ARC-I-05 | Batch gửi lại sau timeout | Idempotent, không tạo record trùng |
| ARC-I-06 | Quan hệ header/line bị thiếu | Validation fail và có owner xử lý |
| ARC-I-07 | Final delta sau freeze | Không bỏ sót record phát sinh trong giai đoạn chuyển tiếp |

### 17.4. Kiểm thử hiệu năng và khôi phục

- Search theo ID và filter trong khối lượng dữ liệu đại diện.
- Mở bộ hồ sơ nhiều attachment.
- Bulk export theo giới hạn được duyệt.
- Tải đồng thời từ nhiều pháp nhân.
- Khôi phục metadata/index/configuration từ backup.
- Kiểm tra lại search và integrity sau restore.
- Đo thời gian phục hồi và xác nhận SLA với Service Owner.

## 18. Bài tập thực hành

### Đề bài

Một dự án ERP chuẩn bị tắt hệ thống cũ. Finance cần lưu journal, AP/AR invoice và reconciliation; Procurement cần PO, hợp đồng và GR; Legal thông báo có một vụ tranh chấp liên quan tới một số supplier. Nhóm dự án đề xuất export toàn bộ database thành file backup rồi xóa hệ cũ ngay sau cutover.

1. Vì sao backup toàn database chưa đủ để đáp ứng nhu cầu archive tra cứu?
2. Nêu các nhóm dữ liệu và quan hệ chứng từ cần inventory cho Finance và Procurement.
3. Mỗi record class cần những thông tin nào để xác định retention schedule?
4. Legal hold ảnh hưởng thế nào tới retention/disposal?
5. Đề xuất tối thiểu sáu metadata field giúp tra cứu invoice cũ.
6. Nêu các điều kiện cần đạt trước khi decommission hệ cũ.
7. Nếu archive thiếu GR của một invoice, nhóm dự án cần xử lý ra sao?

### Gợi ý tự đối chiếu

1. Backup phục vụ khôi phục, không tự cung cấp chỉ mục, metadata, search portal, phân quyền record-level, retention và quy trình export chứng cứ.
2. Finance: journal, ledger, period, AP/AR invoice, payment/receipt, reconciliation, tax support và liên kết subledger–GL. Procurement: PR/RFQ/quotation, PO/change order, supplier/site, GR/return, contract, acceptance và liên kết PO–GR–invoice.
3. Record class, scope/jurisdiction, purpose, source policy, retention trigger, thời hạn đã xác nhận, owner/approver, legal hold và action khi hết hạn.
4. Hold chặn disposal trong phạm vi được chỉ định dù record đã tới expiry; chỉ gỡ khi có quyết định chính thức và audit.
5. Archive ID, source system, legacy invoice ID, legal entity, supplier ID, invoice number/date, posting date/period, amount/currency, status và related PO/GR IDs.
6. Inventory/sign-off, archive ingest, integrity/reconciliation, retention/hold, UAT tra cứu, access/audit, consumer migration, backup cuối, owner/SLA và quyết định decommission.
7. Ghi exception, kiểm tra extraction log và nguồn legacy, xác định lỗi trích xuất/transform hay nguồn không có, giao owner xử lý, không tự tạo chứng từ thay thế và thông báo giới hạn cho requester.

## 19. Sai lầm thường gặp khi xây dựng legacy archive

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng backup thay archive | Không tra cứu nhanh theo chứng từ và quyền | Xây metadata, index và retrieval layer |
| Chỉ lưu PDF, bỏ quan hệ dữ liệu | Không truy vết PO–GR–invoice–payment hoặc line/account | Lưu structured data và related IDs |
| Không lưu master snapshot | Tên/mã hiện tại làm sai ngữ nghĩa lịch sử | Lưu giá trị tại thời điểm giao dịch và version |
| Tự đặt retention period | Rủi ro lưu thiếu hoặc lưu quá mức | Legal/Compliance xác nhận theo record class/jurisdiction |
| Xóa tự động khi tới ngày expiry | Bỏ qua legal hold hoặc nghĩa vụ còn mở | Retention review, hold check và approval |
| Không lưu file gốc/hash | Khó chứng minh tính toàn vẹn | Original file, manifest, checksum và audit |
| Search index không áp dụng quyền | Rò rỉ metadata qua kết quả tìm kiếm | Row-level/attribute access cho cả snippet |
| Không xử lý message/delta đến muộn | Bỏ sót record cuối hoặc tạo trùng | Watermark, idempotency và final reconciliation |
| Tắt hệ cũ ngay sau cutover | Người dùng không tra cứu được hồ sơ thiếu | UAT archive và decommission gate |
| Không lưu schema/data dictionary | Dữ liệu còn nhưng không giải nghĩa được | Lưu schema version, code list và mapping |
| Không có owner vận hành archive | Lỗi tìm kiếm, integrity hoặc quyền không ai xử lý | Service Owner, SLA, monitoring và support |
| Không thử restore archive | Metadata/index có thể mất dù file còn | Backup/restore rehearsal và kiểm tra sau restore |

## 20. Checklist nghiệm thu kho lưu trữ và decommission

- [ ] Inventory nguồn, module, pháp nhân, khoảng thời gian và tài liệu đính kèm đã được xác nhận.
- [ ] Scope archive phân biệt rõ dữ liệu lưu, dữ liệu chuyển sang ERP mới và dữ liệu không lưu theo quyết định được duyệt.
- [ ] Mỗi record class có owner, purpose, jurisdiction và retention schedule version.
- [ ] Trigger và thời hạn lưu đã được Legal/Compliance/Finance/HR xác nhận theo phạm vi.
- [ ] Legal hold được quản lý, đồng bộ và kiểm tra trước disposal.
- [ ] Metadata hỗ trợ tra cứu theo legacy ID, pháp nhân, đối tác, ngày, kỳ và loại chứng từ.
- [ ] Quan hệ header/line, PO–GR–invoice–payment và các chứng từ liên quan được bảo toàn.
- [ ] Master/reference snapshot đủ để giải nghĩa dữ liệu lịch sử.
- [ ] File gốc, rendition, manifest và checksum được quản lý đúng.
- [ ] Access portal/API áp dụng xác thực, phân quyền, masking và audit.
- [ ] Search result, snippet, download và bulk export đều tuân thủ quyền.
- [ ] Migration batch có source ID, transform version, extraction timestamp và reconciliation.
- [ ] Record count, totals, attachment, relationship và integrity đã được đối soát.
- [ ] Lỗi/ngoại lệ có owner, bằng chứng và quyết định xử lý.
- [ ] UAT tra cứu bao gồm case đúng, không tìm thấy, quyền bị chặn và hồ sơ nhiều chứng từ.
- [ ] Retention review, legal hold, secure disposal và disposal register đã được kiểm thử.
- [ ] Archive backup/restore, monitoring, SLA và support owner đã được xác nhận.
- [ ] Final delta và consumer dependencies đã được xử lý.
- [ ] Người dùng đã chuyển sang archive; quyền ghi, scheduler và integration cũ được kiểm soát.
- [ ] Data Owner, Business Owner, Finance, Legal/Compliance, Security và IT ký đúng phạm vi.
- [ ] Có quyết định chính thức cho phép decommission và hồ sơ bàn giao vận hành.

**Điểm cốt lõi:** Kho lưu trữ hệ cũ phải giữ được **nội dung, ngữ nghĩa, quan hệ, tính toàn vẹn và quyền tra cứu** của hồ sơ lịch sử. Thời hạn lưu không được tự suy đoán; từng record class cần retention trigger và chính sách được Legal/Compliance xác nhận, đồng thời phải kiểm tra legal hold trước khi xử lý hết hạn. Chỉ decommission hệ cũ sau khi archive đã được đối soát, kiểm thử tra cứu, nghiệm thu và có owner vận hành rõ ràng.
