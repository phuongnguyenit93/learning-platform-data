# Trung tâm chi phí, trung tâm lợi nhuận và cấu trúc phân bổ

## 1. Mục tiêu và bối cảnh trong triển khai ERP

Một doanh nghiệp có thể ghi nhận mọi hóa đơn và giao dịch vào sổ cái chính xác nhưng vẫn không trả lời được những câu hỏi quản trị quan trọng: phòng ban nào đang sử dụng ngân sách vượt mức, sản phẩm nào tạo biên lợi nhuận tốt, chi nhánh nào đang gánh chi phí phục vụ chung, và khoản chi phí nào có thể quy trách nhiệm cho người quản lý. Để trả lời, ERP cần mô hình trách nhiệm quản trị cùng cấu trúc phân bổ chi phí phù hợp.

**Trung tâm chi phí (cost center)** là đơn vị trách nhiệm được dùng để tập hợp, kiểm soát và phân tích chi phí theo một phạm vi hoạt động hoặc người quản lý. **Trung tâm lợi nhuận (profit center)** là đơn vị trách nhiệm được dùng để theo dõi kết quả kinh doanh, thường gồm doanh thu và chi phí có thể quy thuộc hoặc phân bổ hợp lý. **Cấu trúc phân bổ (allocation structure)** xác định chi phí được tập hợp ở đâu, chuyển đến đối tượng nào, dựa trên tiêu thức nào, theo kỳ nào và được kiểm soát ra sao.

Bài học thuộc chương **Cấu trúc tổ chức** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, thiết kế cost center, profit center và allocation phải gắn với mô hình tổ chức, hệ thống tài khoản, chiều phân tích, phân quyền, báo cáo, chuyển đổi dữ liệu và quy trình đóng kỳ.

Sau bài học, người học có thể:

- Phân biệt cost center, profit center, pháp nhân, đơn vị kinh doanh, đối tượng tập hợp chi phí và các chiều phân tích.
- Thiết kế cấu trúc trung tâm phù hợp với trách nhiệm quản lý và khả năng báo cáo.
- Xây dựng cost pool, allocation base/driver, tỷ lệ phân bổ và chu kỳ phân bổ có thể kiểm chứng.
- Phân biệt truy nguyên trực tiếp, phân bổ gián tiếp, phân bổ tuần tự, phân bổ tương hỗ và tính giá thành theo hoạt động.
- Tính một ví dụ phân bổ, đối chiếu tổng chi phí trước/sau phân bổ và đọc kết quả profit center.
- Chuyển thiết kế thành cấu hình ERP, mapping dữ liệu, quyền, test case và checklist đóng kỳ.

**Lưu ý:** tên gọi và cách cấu hình các đối tượng có thể khác nhau giữa sản phẩm ERP. Bài học trình bày nguyên tắc quản trị kế toán; cấu trúc thực tế phải được bộ phận tài chính/kế toán, kiểm soát nội bộ và chủ quy trình xác nhận theo chính sách doanh nghiệp và quy định áp dụng.

## 2. Kế toán trách nhiệm và mục đích của các trung tâm

**Kế toán trách nhiệm (responsibility accounting)** tổ chức thông tin theo đơn vị và người quản lý có trách nhiệm với kết quả. Mục tiêu là làm rõ ai kiểm soát nguồn lực nào, chỉ tiêu nào thuộc phạm vi quản lý và quyết định nào có thể thực hiện.

Một cấu trúc quản trị thường có các loại đơn vị trách nhiệm:

| Loại đơn vị | Trọng tâm theo dõi | Ví dụ |
|---|---|---|
| **Cost center** | Chi phí và mức sử dụng nguồn lực | Nhân sự, IT, bảo trì, kho, marketing |
| **Revenue center** | Doanh thu và hoạt động tạo doanh thu | Đội bán hàng, kênh bán, trung tâm đặt hàng |
| **Profit center** | Doanh thu, chi phí và kết quả/biên đóng góp | Ngành hàng, vùng kinh doanh, đơn vị dịch vụ |
| **Investment center** | Kết quả và vốn/tài sản sử dụng | Đơn vị kinh doanh có quyền quyết định đầu tư |
| **Project/cost object** | Chi phí gắn với công việc/sản phẩm/đơn hàng cụ thể | Dự án triển khai, hợp đồng dịch vụ, lệnh sản xuất |

Không phải doanh nghiệp nào cũng cần đủ các loại trên. Chọn cấu trúc theo câu hỏi quản trị, quy mô, cách giao quyền và khả năng cung cấp dữ liệu.

### 2.1. Cost center trả lời câu hỏi nào?

- Bộ phận đã sử dụng bao nhiêu nguồn lực trong kỳ?
- Chi phí nào thuộc trách nhiệm quản lý của bộ phận?
- Chi phí thực tế so với ngân sách và định mức ra sao?
- Chi phí tăng do khối lượng, đơn giá, năng suất hay thay đổi phạm vi?
- Dịch vụ nội bộ đang phục vụ đơn vị nào và mức sử dụng bao nhiêu?

Cost center không nhất thiết tự tạo doanh thu. Ví dụ, bộ phận IT nội bộ tập hợp chi phí nhân sự, bản quyền và hạ tầng; sau đó chi phí dịch vụ IT có thể được phân bổ cho các đơn vị sử dụng.

### 2.2. Profit center trả lời câu hỏi nào?

- Đơn vị tạo ra doanh thu bao nhiêu?
- Chi phí trực tiếp và chi phí chung phân bổ là bao nhiêu?
- Biên đóng góp hoặc kết quả quản trị của đơn vị ra sao?
- Kết quả thay đổi do giá bán, sản lượng, cơ cấu sản phẩm hay chi phí?
- Đơn vị có quyền quyết định giá, danh mục, nhân sự hoặc ngân sách đến mức nào?

Profit center hữu ích khi tổ chức muốn đánh giá một đơn vị như một hoạt động kinh doanh. Tuy nhiên, không phải chi phí nào phân bổ vào profit center cũng nằm trong khả năng kiểm soát của người quản lý profit center. Báo cáo cần phân biệt chi phí kiểm soát được và chi phí được phân bổ theo chính sách tập đoàn.

## 3. Phân biệt pháp nhân, đơn vị kinh doanh, cost center và profit center

Các khái niệm này thường cùng xuất hiện trên một dòng bút toán nhưng không thể dùng thay thế cho nhau.

| Đối tượng | Bản chất | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| **Legal entity / pháp nhân** | Đơn vị pháp lý có sổ kế toán, nghĩa vụ và báo cáo theo phạm vi luật định | Giao dịch thuộc pháp nhân nào? | Công ty TNHH A |
| **Business unit** | Nhóm hoạt động theo sản phẩm, thị trường hoặc mô hình kinh doanh | Doanh nghiệp đang tổ chức hoạt động nào? | Khối phân phối, khối dịch vụ |
| **Cost center** | Đơn vị tập hợp chi phí và trách nhiệm sử dụng ngân sách | Chi phí thuộc bộ phận nào? | Phòng IT, kho miền Bắc |
| **Profit center** | Đơn vị đánh giá doanh thu, chi phí và kết quả quản trị | Đơn vị kinh doanh nào tạo kết quả? | Kinh doanh miền Bắc |
| **Cost object** | Đối tượng cuối cùng cần tập hợp/đo chi phí | Chi phí phát sinh cho sản phẩm/dự án nào? | Dự án ERP, mã sản phẩm |
| **Dimension** | Chiều phân tích gắn với giao dịch | Muốn cắt số liệu theo thuộc tính nào? | Kênh, địa điểm, khách hàng |

Một pháp nhân có thể có nhiều profit center và nhiều cost center. Một profit center có thể nhận chi phí từ nhiều cost center. Một cost center có thể phục vụ nhiều profit center. Quan hệ cha–con cụ thể phụ thuộc mô hình tổ chức và năng lực ERP; không mặc định cost center luôn là con trực tiếp của profit center.

**Ví dụ:** Công ty A là một pháp nhân; có profit center Kinh doanh miền Bắc và Kinh doanh miền Nam; có cost center HR, IT và Facilities dùng chung. Chi phí HR/IT/Facilities được tập hợp tại các cost center hỗ trợ rồi phân bổ theo tiêu thức đã phê duyệt đến hai profit center. Đây vẫn là một pháp nhân; việc phân bổ nội bộ không tự tạo ra giao dịch giữa hai công ty.

## 4. Nguyên tắc thiết kế cấu trúc trung tâm

Một cấu trúc tốt cần trả lời được cả yêu cầu kế toán, quản trị và vận hành ERP.

1. **Gắn với trách nhiệm thực:** mỗi trung tâm có người quản lý, phạm vi, mục tiêu và quyền quyết định rõ.
2. **Tách biệt pháp nhân và đơn vị quản trị:** không dùng cost center để thay thế company code/legal entity hoặc đơn vị pháp lý.
3. **Đủ chi tiết cho quyết định:** tạo trung tâm khi có khác biệt về ngân sách, chủ sở hữu, hoạt động hoặc nhu cầu phân tích thực sự.
4. **Không phân mảnh quá mức:** quá nhiều trung tâm làm tăng công nhập liệu, duy trì master data, phân quyền và đối soát.
5. **Có hiệu lực theo thời gian:** ngày bắt đầu/kết thúc, lịch sử đổi tên, sáp nhập và chuyển giao trách nhiệm phải được quản lý.
6. **Có thể mở rộng:** thêm site, sản phẩm hoặc vùng mới mà không phải thiết kế lại toàn bộ cấu trúc.
7. **Nhất quán với báo cáo:** tổng hợp được từ chi tiết lên bộ phận, profit center, business unit và tập đoàn.
8. **Kiểm soát được:** các tổ hợp pháp nhân–tài khoản–cost center–profit center phải hợp lệ và có quy tắc mặc định rõ.
9. **Phân biệt chi phí kiểm soát được:** báo cáo phải chỉ ra khoản nào thuộc quyền quản lý và khoản nào được phân bổ từ cấp khác.
10. **Có owner dữ liệu:** thay đổi cấu trúc phải được phê duyệt, kiểm thử và ghi dấu vết.

### 4.1. Các câu hỏi trước khi tạo một cost center mới

- Có người quản lý và ngân sách riêng không?
- Hoạt động có ổn định, đủ lâu để cần theo dõi độc lập không?
- Có cần báo cáo so sánh hoặc giao trách nhiệm riêng không?
- Chi phí có thể gắn trực tiếp bằng chứng từ hay cần phân bổ?
- Có trùng chức năng với trung tâm hiện hữu không?
- Nếu gộp vào trung tâm cha, thông tin quản trị nào sẽ bị mất?
- Trung tâm mới ảnh hưởng đến quyền, workflow, báo cáo, tích hợp và dữ liệu lịch sử ra sao?

Nếu chỉ cần một nhãn báo cáo, có thể dùng dimension hoặc thuộc tính thay vì tạo thêm cost center. Nếu cần quản lý ngân sách, chủ sở hữu và trách nhiệm độc lập, cost center có thể phù hợp hơn.

## 5. Thiết kế hệ phân cấp tổ chức và chiều phân tích

### 5.1. Một mô hình minh họa

~~~text
Tập đoàn
├── Pháp nhân A
│   ├── Profit center Kinh doanh Bắc
│   │   ├── Cost center Bán hàng Bắc
│   │   └── Cost center Vận hành Bắc
│   ├── Profit center Kinh doanh Nam
│   │   ├── Cost center Bán hàng Nam
│   │   └── Cost center Vận hành Nam
│   └── Cost center hỗ trợ dùng chung
│       ├── HR
│       ├── IT
│       └── Facilities
└── Pháp nhân B
    ├── Profit center Sản xuất
    ├── Profit center Dịch vụ
    └── Cost center hỗ trợ
~~~

Sơ đồ chỉ minh họa cách nhóm đối tượng. ERP có thể quản lý hierarchy profit center và cost center riêng, cùng một cost center có thể phục vụ nhiều profit center thông qua allocation cycle. Cần xác định quan hệ tổ chức theo sản phẩm được chọn thay vì ép sơ đồ vào một cấu trúc kỹ thuật duy nhất.

### 5.2. Phân biệt hierarchy và dimension

**Hierarchy** cho biết quan hệ tổng hợp hoặc tổ chức, ví dụ cost center thuộc nhóm bộ phận nào. **Dimension** cho biết một giao dịch được phân tích theo thuộc tính nào, ví dụ profit center, sản phẩm, dự án, kênh hoặc địa điểm.

Một dòng chi phí có thể mang:
- Legal entity: pháp nhân ghi sổ.
- GL account: bản chất tài khoản chi phí.
- Cost center: bộ phận chịu trách nhiệm nguồn lực.
- Profit center: đơn vị kinh doanh nhận kết quả hoặc chi phí.
- Project/cost object: dự án hoặc đối tượng tập hợp chi phí.
- Product/channel/location: chiều phân tích bổ sung nếu cần.

Không phải mọi dòng đều cần điền tất cả chiều. Thiết kế phải quy định chiều nào bắt buộc theo loại tài khoản/giao dịch, chiều nào được suy ra, chiều nào không áp dụng. Tránh tạo tổ hợp chiều mâu thuẫn như cost center thuộc pháp nhân A nhưng gắn profit center không được phép ở pháp nhân B.

### 5.3. Ma trận hợp lệ của các tổ hợp

| Pháp nhân | Tài khoản | Cost center | Profit center | Kết quả |
|---|---|---|---|---|
| A | Chi phí IT | IT-A | Bắc-A | Hợp lệ nếu IT-A phục vụ Bắc-A và rule cho phép |
| A | Chi phí bán hàng | Sales-North-A | Bắc-A | Hợp lệ |
| A | Doanh thu | Không bắt buộc | Bắc-A | Hợp lệ theo rule doanh thu |
| A | Chi phí sản xuất | HR-A | Sản xuất-B | Không hợp lệ nếu không có quan hệ liên pháp nhân/assignment được duyệt |
| B | Doanh thu dịch vụ | Không bắt buộc | Dịch vụ-B | Hợp lệ |

Ví dụ “không hợp lệ” cần được cấu hình thành validation hoặc xử lý ngoại lệ có phê duyệt, không chỉ dựa vào việc người nhập liệu nhớ quy tắc.

## 6. Thiết kế cost center

### 6.1. Phạm vi và cấu trúc mã

Cost center có thể đại diện cho:
- Phòng ban/chức năng: HR, IT, Finance, Procurement.
- Địa điểm: kho, nhà máy, văn phòng.
- Hoạt động hỗ trợ: bảo trì, QA, logistics.
- Nhóm trách nhiệm ngân sách: marketing theo vùng, vận hành theo kênh.

Mã nên ổn định, dễ nhận biết nhưng không nhúng quá nhiều thông tin dễ thay đổi như tên quản lý, tên phòng ban dài hoặc năm ngân sách. Ví dụ mã **CC-IT-001** có thể giữ ổn định khi trưởng bộ phận thay đổi; mô tả và owner được cập nhật theo hiệu lực.

### 6.2. Thuộc tính cần quản lý

| Thuộc tính | Mục đích |
|---|---|
| Cost center ID/name | Nhận diện duy nhất và mô tả |
| Legal entity/controlling scope | Phạm vi sổ và quản trị |
| Parent/group | Tổng hợp lên cấp quản lý |
| Owner/manager | Người chịu trách nhiệm |
| Department/function/site | Phân loại hoạt động |
| Profit center assignment | Liên kết với đơn vị kết quả nếu mô hình yêu cầu |
| Valid-from/valid-to | Quản lý hiệu lực và lịch sử |
| Budget owner/cost category | Lập và theo dõi ngân sách |
| Allowed account range | Hạn chế tài khoản được ghi nhận |
| Allocation eligibility | Có phải sender/receiver trong chu kỳ phân bổ nào |
| Status | Draft, active, blocked, retired |
| Evidence/change ID | Căn cứ tạo/sửa/khóa |

Không phải mọi ERP có sẵn mọi trường; các thuộc tính có thể được thể hiện bằng master data, hierarchy hoặc dimension liên quan.

### 6.3. Trách nhiệm của cost center owner

Owner cần:
- Lập và giải trình ngân sách theo phạm vi được giao.
- Xem xét chi phí thực tế, cam kết và sai lệch.
- Xác nhận phân loại chi phí, chứng từ và mục đích sử dụng.
- Phối hợp xác định driver phân bổ khi cung cấp dịch vụ nội bộ.
- Đề xuất điều chỉnh hoặc ngừng trung tâm khi cơ cấu thay đổi.
- Không tự phê duyệt khoản chi trái với ma trận quyền hoặc tự thay rule phân bổ.

**Trách nhiệm không đồng nghĩa toàn quyền kiểm soát.** Chi phí thuê văn phòng hoặc phân bổ hạ tầng tập đoàn có thể nằm ngoài khả năng quyết định của trưởng bộ phận. Báo cáo nên phân biệt chi phí controllable và non-controllable.

### 6.4. Khi nào nên gộp hoặc tách cost center?

Nên cân nhắc tách nếu khác biệt đáng kể về owner, ngân sách, chức năng, địa điểm, chính sách hoặc cần kiểm soát độc lập. Có thể gộp nếu không có người chịu trách nhiệm riêng, hoạt động tương đồng và không cần phân tích độc lập. Mọi quyết định cần đánh giá tác động tới lịch sử, ngân sách, quyền, allocation cycle và báo cáo.

## 7. Thiết kế profit center

### 7.1. Mục tiêu và phạm vi kết quả

Profit center thường đại diện cho đơn vị có thể đánh giá doanh thu, chi phí và biên đóng góp. Có thể thiết kế theo:
- Vùng/địa bàn kinh doanh.
- Nhóm sản phẩm/ngành hàng.
- Kênh phân phối.
- Dịch vụ hoặc đơn vị kinh doanh.
- Khách hàng/nhóm khách hàng khi có mô hình trách nhiệm phù hợp.

Profit center không nhất thiết là một pháp nhân hoặc đơn vị có tư cách pháp lý. Một pháp nhân có thể có nhiều profit center; một profit center có thể cần báo cáo tổng hợp từ nhiều cost center và giao dịch bán hàng.

### 7.2. Thuộc tính profit center

| Thuộc tính | Ý nghĩa |
|---|---|
| Profit center ID/name | Mã và mô tả |
| Legal entity/scope | Phạm vi ghi nhận hoặc tổng hợp |
| Hierarchy/segment | Nhóm quản trị |
| Owner/responsibility manager | Người chịu trách nhiệm kết quả |
| Business line/product/region | Định nghĩa phạm vi kinh doanh |
| Revenue assignment rule | Quy tắc gán doanh thu |
| Cost assignment rule | Quy tắc gán chi phí trực tiếp và phân bổ |
| Validity/status | Hiệu lực và trạng thái |
| Reporting currency/measure | Quy tắc trình bày nếu có |
| Intercompany/transfer policy | Nguyên tắc giao dịch giữa đơn vị nếu áp dụng |

### 7.3. Chỉ tiêu đánh giá

Profit center có thể được đánh giá qua:
- Doanh thu thuần.
- Giá vốn.
- Lãi gộp.
- Chi phí bán hàng/quản lý trực tiếp.
- Chi phí hỗ trợ được phân bổ.
- Biên đóng góp.
- EBITDA hoặc chỉ tiêu khác nếu định nghĩa và phạm vi phân bổ phù hợp.
- Tài sản/vốn sử dụng nếu đơn vị được giao trách nhiệm đầu tư.

Cần định nghĩa rõ “lợi nhuận” đang nói đến mức nào. Một báo cáo contribution margin sau chi phí trực tiếp và hỗ trợ phân bổ không đồng nghĩa lợi nhuận ròng sau lãi vay, thuế và các khoản tập đoàn.

### 7.4. Quyền kiểm soát và đánh giá công bằng

Nếu profit center manager không quyết định được tỷ giá, chi phí trụ sở hoặc phí hệ thống, cần trình bày các khoản này riêng hoặc giải thích cách phân bổ. Không dùng một con số lợi nhuận sau phân bổ thiếu minh bạch để đánh giá cá nhân.

## 8. Mối quan hệ giữa cost center và profit center

Cost center tập hợp nơi phát sinh/kiểm soát chi phí; profit center nhận doanh thu và chi phí để đánh giá kết quả. Một cost center hỗ trợ có thể phục vụ nhiều profit center, nên quan hệ thường là nhiều-nhiều về mặt phân bổ.

Ví dụ:
- HR phục vụ toàn doanh nghiệp, driver có thể là số nhân viên.
- IT phục vụ theo số người dùng, thiết bị hoặc ticket.
- Facilities phục vụ theo diện tích sử dụng.
- Procurement hỗ trợ theo số đơn mua hoặc số dòng PO.
- Warehouse hỗ trợ theo số dòng pick, pallet, khối lượng hoặc thời gian xử lý.

Không nên mặc định cùng một driver cho tất cả dịch vụ. Tiêu thức phải phản ánh quan hệ nhân quả hoặc mức sử dụng hợp lý.

### 8.1. Ma trận sender–receiver

| Cost center nguồn (sender) | Đối tượng nhận (receiver) | Tiêu thức minh họa |
|---|---|---|
| HR | Các cost center/pháp nhân trong phạm vi | Số nhân viên hoặc FTE |
| IT | Các đơn vị sử dụng | Người dùng hoạt động, thiết bị, ticket hoặc mức tiêu thụ |
| Facilities | Văn phòng/đơn vị sử dụng | Diện tích hoặc chỗ ngồi |
| Maintenance | Dây chuyền/nhà máy | Giờ máy bảo trì, số lệnh bảo trì |
| Warehouse | Profit center/sản phẩm/đơn hàng | Dòng pick, pallet, khối lượng hoặc thời gian |
| Finance shared service | Pháp nhân/đơn vị | Số giao dịch, hóa đơn hoặc độ phức tạp xử lý |

Bảng là ví dụ. Trước khi phân bổ phải xác định dịch vụ nào thực sự được cung cấp, đối tượng nào hưởng lợi và tiêu thức có dữ liệu đáng tin cậy không.

## 9. Cấu trúc phân bổ: cost pool, driver và cycle

### 9.1. Các thành phần cơ bản

| Thành phần | Định nghĩa |
|---|---|
| **Cost pool** | Nhóm chi phí cùng bản chất hoặc cùng hoạt động cần phân bổ |
| **Sender** | Trung tâm/tài khoản phát sinh chi phí được chuyển đi |
| **Receiver** | Trung tâm, profit center, sản phẩm, dự án hoặc đối tượng nhận chi phí |
| **Allocation base/driver** | Tiêu thức đo mức sử dụng hoặc nguyên nhân tạo chi phí |
| **Driver quantity** | Số lượng tiêu thức tại sender/receiver trong kỳ |
| **Allocation rate** | Chi phí pool chia cho tổng driver đủ điều kiện |
| **Allocation cycle** | Quy tắc và thứ tự chạy phân bổ trong kỳ |
| **Offset/credit rule** | Cách thể hiện chi phí chuyển khỏi sender theo sản phẩm ERP |
| **Validity/version** | Thời gian và phiên bản quy tắc phân bổ |

Một quy tắc phải trả lời: **chi phí nào, từ đâu, đến đâu, theo dữ liệu nào, thời điểm nào, ai duyệt, nếu thiếu driver thì xử lý thế nào?**

### 9.2. Phân biệt truy nguyên trực tiếp và phân bổ

- **Direct tracing:** chi phí có thể gắn trực tiếp với cost center/profit center/cost object bằng chứng từ hoặc dữ liệu giao dịch. Ví dụ lương nhân viên thuộc phòng IT được ghi trực tiếp vào CC-IT.
- **Allocation:** chi phí chung không thể hoặc không hiệu quả để gắn trực tiếp được chuyển đến đối tượng hưởng lợi theo driver. Ví dụ phí văn phòng chung phân bổ theo diện tích.
- **Apportionment:** phân chia chi phí chung theo tỷ lệ/tiêu thức phù hợp, thường là một dạng phân bổ gián tiếp.
- **Settlement:** chuyển/ghi nhận chi phí từ một đối tượng tập hợp như dự án hoặc lệnh sản xuất sang đối tượng nhận cuối theo quy tắc của doanh nghiệp/ERP. Cần phân biệt với allocation tổng quát.

Ưu tiên truy nguyên trực tiếp khi có dữ liệu đáng tin cậy. Phân bổ quá nhiều làm báo cáo phụ thuộc vào giả định; phân bổ quá ít khiến đơn vị nhận chi phí không phản ánh đủ nguồn lực đã sử dụng.

### 9.3. Các bước xây allocation cycle

1. Xác định pool và tài khoản/loại chi phí đủ điều kiện.
2. Chọn sender và receiver theo mô hình trách nhiệm.
3. Chọn driver, nguồn dữ liệu, thời điểm chốt và người xác nhận.
4. Tính tổng driver và tỷ lệ cho kỳ.
5. Xác định thứ tự chạy, vòng lặp và cách xử lý sender phục vụ sender khác.
6. Quy định trường hợp không có driver, receiver không hoạt động hoặc dữ liệu thiếu.
7. Chốt rule về kỳ, tiền tệ, làm tròn, cap/floor và số dư chưa phân bổ.
8. Kiểm thử số liệu trước/sau, quyền và khả năng chạy lại.
9. Phê duyệt, phát hành version và lưu bằng chứng.
10. Đối soát sau mỗi lần chạy, xử lý ngoại lệ và ký xác nhận kỳ.

## 10. Chọn tiêu thức phân bổ (allocation driver)

### 10.1. Tiêu thức tốt phản ánh mức sử dụng hoặc nguyên nhân tạo chi phí

| Cost pool | Driver có thể cân nhắc | Điều cần xác minh |
|---|---|---|
| HR | Headcount/FTE, số nhân viên được phục vụ, số yêu cầu HR | Nhân viên toàn thời gian/bán thời gian và phạm vi dịch vụ |
| IT support | Active users, thiết bị, ticket, giờ hỗ trợ | Mức sử dụng thực, độ phức tạp và chi phí dịch vụ |
| Facilities | Diện tích, chỗ ngồi, số ngày sử dụng | Diện tích dùng chung và khu vực không phục vụ |
| Warehouse | Dòng pick, pallet, trọng lượng, thời gian xử lý | Đơn vị tính, loại hàng và độ khó thao tác |
| Maintenance | Machine hours, work orders, giờ bảo trì | Máy móc nào sử dụng nguồn lực và thời gian dừng |
| Procurement | Số PO, dòng PO, số nhà cung cấp hoặc số giao dịch | Đơn giản và phức tạp có tạo cùng mức công việc không |
| Finance shared service | Số hóa đơn, số journal, số payment hoặc giờ xử lý | Tự động hóa, ngoại lệ và độ phức tạp |
| Logistics | Khối lượng, khoảng cách, chuyến giao, pallet-km | Tuyến đường và dịch vụ thực tế |
| Marketing chung | Số chiến dịch, phạm vi tiếp cận, doanh thu theo chiến dịch | Không dùng doanh thu chỉ vì dễ lấy nếu không phản ánh lợi ích |

**Doanh thu** có thể dùng làm driver khi có quan hệ hợp lý với dịch vụ hoặc khi chính sách quản trị chấp nhận đó là tiêu thức phân chia. Không nên dùng doanh thu cho mọi pool chỉ vì số liệu sẵn có. Ví dụ chi phí hỗ trợ IT thường có thể liên hệ tốt hơn với số người dùng, thiết bị hoặc mức tiêu thụ.

### 10.2. Công thức tỷ lệ phân bổ

Với một pool \(C\), receiver \(i\) có driver quantity \(d_i\):

\[
\text{Allocation rate}=\frac{C}{\sum_i d_i}
\]

\[
\text{Chi phí phân bổ cho receiver }i=\text{Allocation rate}\times d_i
\]

Nếu pool HR là 30 triệu đồng, tổng FTE đủ điều kiện là 100 và đơn vị A có 60 FTE, đơn vị B có 40 FTE:
- Rate = 30/100 = 0,3 triệu/FTE.
- A nhận 60 × 0,3 = 18 triệu.
- B nhận 40 × 0,3 = 12 triệu.

### 10.3. Chất lượng driver

Driver phải:
- Có nguồn dữ liệu và người chịu trách nhiệm.
- Được đo theo cùng kỳ và phạm vi với pool.
- Có đơn vị tính rõ, không trộn người dùng với thiết bị hoặc giao dịch.
- Được cập nhật khi cơ cấu/hoạt động thay đổi.
- Có thể truy lại để giải thích kết quả.
- Không tạo động lực hành vi sai, ví dụ đơn vị cố giảm khai báo số nhân viên để giảm phí.
- Được phê duyệt khi thay đổi và có ngày hiệu lực.

Nếu driver thiếu hoặc không đáng tin cậy, không tự điền ước lượng không có căn cứ để hoàn tất kỳ. Đánh dấu ngoại lệ, xác định phương án tạm thời có thẩm quyền và kế hoạch khắc phục dữ liệu.

## 11. Phương pháp phân bổ và cách lựa chọn

### 11.1. Phân bổ trực tiếp (direct method)

Chi phí của cost center hỗ trợ được phân bổ thẳng đến các cost center hoạt động hoặc profit center nhận dịch vụ. Phương pháp đơn giản, dễ vận hành, nhưng bỏ qua dịch vụ hỗ trợ giữa các cost center.

Ví dụ HR và IT chỉ phân bổ đến các profit center kinh doanh, không phân bổ chi phí HR cho IT hoặc ngược lại. Phù hợp khi tương tác hỗ trợ lẫn nhau không trọng yếu hoặc chính sách cho phép bỏ qua.

### 11.2. Phân bổ tuần tự (step-down/sequential method)

Các cost center hỗ trợ được phân bổ theo thứ tự. Khi một cost center đã phân bổ hết, nó không nhận chi phí phân bổ từ các trung tâm xử lý sau. Kết quả phụ thuộc thứ tự được chọn.

Ví dụ Facilities phân bổ trước cho HR và IT; sau đó HR và IT phân bổ chi phí đã nhận đến các đơn vị hoạt động. Phải ghi rõ thứ tự và lý do; nếu đổi thứ tự, kết quả có thể thay đổi.

### 11.3. Phân bổ tương hỗ (reciprocal method)

Khi các trung tâm hỗ trợ cung cấp dịch vụ đáng kể cho nhau, phương pháp tương hỗ ghi nhận các dịch vụ qua lại đồng thời. Có thể cần giải hệ phương trình hoặc dùng cơ chế reciprocal allocation của ERP. Phương pháp phản ánh đầy đủ hơn nhưng đòi hỏi dữ liệu và cấu hình phức tạp hơn.

### 11.4. Activity-based costing (ABC)

ABC tập hợp chi phí theo hoạt động rồi phân bổ theo cost driver phản ánh việc sử dụng hoạt động. Ví dụ chi phí xử lý đơn mua có thể phân bổ theo số dòng PO, số lần xử lý ngoại lệ hoặc thời gian xử lý thay vì doanh thu.

ABC phù hợp khi:
- Chi phí gián tiếp lớn.
- Sản phẩm/dịch vụ sử dụng nguồn lực rất khác nhau.
- Doanh nghiệp cần hiểu cost-to-serve hoặc profitability theo sản phẩm/khách hàng.
- Có dữ liệu hoạt động đủ tin cậy và lợi ích quản trị vượt chi phí duy trì mô hình.

Không nên triển khai ABC chỉ vì muốn báo cáo chi tiết hơn. Đo quá nhiều activity làm tăng công thu thập dữ liệu và khó giải thích.

### 11.5. Chọn phương pháp theo mức độ cần thiết

| Điều kiện | Phương pháp có thể phù hợp |
|---|---|
| Ít tương tác giữa các cost center hỗ trợ | Direct |
| Có hỗ trợ qua lại nhưng mức độ và thứ tự tương đối rõ | Step-down |
| Dịch vụ hỗ trợ lẫn nhau đáng kể, cần phản ánh đầy đủ | Reciprocal |
| Chi phí gián tiếp lớn và sản phẩm tiêu thụ hoạt động khác nhau | ABC hoặc mô hình kết hợp |

Phương pháp và mức chi tiết phải được kế toán quản trị/finance owner phê duyệt. Không dùng phân bổ quản trị để thay đổi số liệu sổ pháp định nếu chưa có cơ sở và quy trình hạch toán được chấp thuận.

## 12. Ví dụ định lượng: phân bổ chi phí hỗ trợ cho hai profit center

### 12.1. Giả định

Công ty A là **một pháp nhân**, có hai profit center kinh doanh Bắc và Nam. Ba cost center hỗ trợ tập hợp chi phí trong tháng như sau:

| Cost center hỗ trợ | Chi phí thực tế (triệu đồng) | Driver | Bắc | Nam | Tổng driver |
|---|---:|---|---:|---:|---:|
| HR | 30 | Số FTE | 60 | 40 | 100 |
| IT | 45 | Số người dùng hoạt động | 70 | 30 | 100 |
| Facilities | 45 | Diện tích sử dụng (đơn vị quy ước) | 80 | 20 | 100 |
| **Tổng** | **120** | | | | |

Giả định:
- Cả ba pool đều được phép phân bổ hết cho hai profit center trong kỳ.
- Các driver đã được xác nhận, cùng phạm vi và cùng kỳ.
- Không có chi phí hỗ trợ qua lại giữa HR, IT và Facilities trong ví dụ; dùng **direct allocation**.
- Không có phần chi phí nhàn rỗi hoặc chi phí bị loại trừ.
- Đơn vị tính tất cả số tiền là triệu đồng.

### 12.2. Tính phân bổ từng pool

**HR:** rate = 30/100 = 0,3 triệu/FTE.
- Bắc: 60 × 0,3 = **18**.
- Nam: 40 × 0,3 = **12**.

**IT:** rate = 45/100 = 0,45 triệu/người dùng.
- Bắc: 70 × 0,45 = **31,5**.
- Nam: 30 × 0,45 = **13,5**.

**Facilities:** rate = 45/100 = 0,45 triệu/đơn vị diện tích.
- Bắc: 80 × 0,45 = **36**.
- Nam: 20 × 0,45 = **9**.

### 12.3. Bảng kết quả phân bổ

| Pool | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| HR | 18 | 12 | 30 |
| IT | 31,5 | 13,5 | 45 |
| Facilities | 36 | 9 | 45 |
| **Tổng phân bổ** | **85,5** | **34,5** | **120** |

Đối chiếu: 85,5 + 34,5 = **120**, bằng tổng chi phí nguồn. Nếu ERP làm tròn theo từng dòng, cần quy định xử lý phần dư làm tròn để tổng receiver vẫn bằng tổng sender.

### 12.4. Đánh giá kết quả profit center

Giả định thêm doanh thu và chi phí trực tiếp của hai profit center:

| Chỉ tiêu (triệu đồng) | Bắc | Nam | Tổng |
|---|---:|---:|---:|
| Doanh thu thuần | 800 | 500 | 1.300 |
| Chi phí trực tiếp | (500) | (300) | (800) |
| Chi phí hỗ trợ phân bổ | (85,5) | (34,5) | (120) |
| **Biên đóng góp sau phân bổ trong ví dụ** | **214,5** | **165,5** | **380** |

Kiểm tra:
- Bắc: 800 − 500 − 85,5 = **214,5**.
- Nam: 500 − 300 − 34,5 = **165,5**.
- Tổng: 1.300 − 800 − 120 = **380**.

Đây là **biên đóng góp quản trị sau phân bổ** theo các giả định, không tự động là lợi nhuận ròng. Ví dụ chưa có lãi vay, thuế, khấu hao hoặc các chi phí tập đoàn chưa phân bổ.

### 12.5. Kiểm tra ngân sách cost center

Giả định ngân sách và thực tế của ba cost center hỗ trợ:

| Cost center | Ngân sách | Thực tế | Chênh lệch thực tế – ngân sách |
|---|---:|---:|---:|
| HR | 28 | 30 | **+2** |
| IT | 48 | 45 | **−3** |
| Facilities | 42 | 45 | **+3** |
| **Tổng** | **118** | **120** | **+2** |

Chênh lệch dương thể hiện thực tế cao hơn ngân sách trong bảng này. Khi báo cáo thực tế, phải định nghĩa rõ dấu (+/−), favorable/unfavorable và phân biệt chênh lệch do khối lượng, đơn giá hay phạm vi dịch vụ.

### 12.6. Vì sao không được phân bổ tùy tiện?

Nếu HR phân bổ theo doanh thu thay vì FTE, Bắc sẽ nhận 800/1.300 × 30 ≈ 18,46 triệu và Nam ≈ 11,54 triệu. Con số vẫn cộng đúng 30 triệu nhưng chưa chắc phản ánh mức dịch vụ HR cung cấp. **Tổng phân bổ cân bằng không chứng minh driver hợp lý.** Phải kiểm tra quan hệ nhân quả, lợi ích nhận được và dữ liệu driver.

## 13. Chi phí nhàn rỗi, công suất và phân bổ hợp lý

Không nên mặc định mọi chi phí thực tế của cost center phải đẩy hết cho receiver. Nếu một nhà máy chỉ sử dụng 70% công suất vì thiếu đơn hàng, phân bổ toàn bộ chi phí cố định cho sản phẩm có thể làm giá thành đơn vị tăng bất thường và che giấu chi phí công suất nhàn rỗi.

Cần xác định:
- Công suất thực tế, công suất bình thường hoặc mức công suất được phê duyệt.
- Phần chi phí biến đổi theo mức sử dụng và phần chi phí cố định.
- Chi phí nhàn rỗi/unused capacity có được báo cáo riêng không.
- Cách xử lý chênh lệch giữa rate kế hoạch và chi phí thực tế.
- Người phê duyệt khi thay đổi driver hoặc công suất chuẩn.

Ví dụ đơn giản: chi phí cố định của một bộ phận là 100 triệu/tháng, công suất bình thường 1.000 giờ dịch vụ. Rate theo công suất bình thường là 0,1 triệu/giờ. Nếu chỉ sử dụng 700 giờ, có thể phân bổ 70 triệu theo mức sử dụng và báo cáo 30 triệu chi phí công suất nhàn rỗi riêng, tùy chính sách. Cách này giúp người quản lý thấy cả chi phí dịch vụ đã dùng và phần nguồn lực chưa được sử dụng. Quy tắc kế toán giá thành chính thức phải theo chính sách/chuẩn mực áp dụng, không mặc định dùng công thức quản trị này cho mọi báo cáo pháp định.

## 14. Phân bổ nội bộ và giao dịch liên công ty

Một khác biệt quan trọng: **phân bổ nội bộ trong cùng phạm vi kế toán** không đồng nghĩa giao dịch giữa hai pháp nhân.

- Nếu HR cost center và profit center nằm trong cùng một pháp nhân, phân bổ có thể là bút toán quản trị/secondary allocation theo cơ chế ERP.
- Nếu trung tâm cung cấp dịch vụ cho một pháp nhân khác, có thể phát sinh chargeback/intercompany service, hợp đồng, hóa đơn, thuế, ngoại tệ và chính sách giá giao dịch liên kết.
- Khi hợp nhất, giao dịch nội bộ giữa pháp nhân có thể cần đối chiếu và loại trừ theo chính sách hợp nhất.

Trước khi cấu hình, cần xác định:
1. Sender và receiver có cùng legal entity không?
2. Có chuyển quyền sở hữu hàng hóa/dịch vụ hoặc phát sinh nghĩa vụ thanh toán không?
3. Có hợp đồng dịch vụ nội bộ, căn cứ tính phí và quy tắc transfer pricing không?
4. Cần hóa đơn, thuế, tỷ giá hoặc đối soát liên công ty không?
5. Bút toán được ghi ở sổ pháp nhân nào và xử lý khi hợp nhất ra sao?

Không sử dụng allocation cycle nội bộ để thay thế nghĩa vụ hóa đơn/thuế hoặc hồ sơ giao dịch liên kết giữa các pháp nhân. Cần có kế toán và chuyên gia thuế xác nhận.

## 15. Cấu hình cost center, profit center và allocation trong ERP

### 15.1. Các đối tượng cần thiết kế

| Nhóm cấu hình/dữ liệu | Nội dung |
|---|---|
| Organization/controlling scope | Pháp nhân, phạm vi quản trị, đơn vị và hierarchy |
| Cost center master | Mã, owner, bộ phận, hiệu lực, nhóm và trạng thái |
| Profit center master | Mã, owner, segment, hierarchy và quy tắc gán |
| Chart of accounts | Tài khoản chi phí/doanh thu và quy tắc bắt buộc chiều |
| Dimensions | Cost center, profit center, project, product, channel, location |
| Statistical driver data | FTE, active users, diện tích, giờ máy, số ticket, volume |
| Allocation rule/cycle | Pool, sender, receiver, driver, rate, kỳ, thứ tự và version |
| Budget/plan | Ngân sách, rate kế hoạch, công suất và baseline |
| Security/approval | Ai tạo/sửa master, ai duyệt rule, ai chạy cycle và ai xem kết quả |
| Reports | Budget vs actual, sender/receiver, profit center P&L, allocation audit |

### 15.2. Quy tắc gán chiều khi ghi nhận

ERP có thể gán cost center/profit center:
- Do người dùng chọn trên chứng từ.
- Kế thừa từ master data, ví dụ nhân viên, tài sản, kho hoặc mã hàng.
- Suy ra từ tài khoản, loại chi phí hoặc tổ hợp chiều.
- Nhận từ hệ thống tích hợp theo mapping.
- Sinh qua allocation cycle ở cuối kỳ.

Cần ưu tiên gán từ nguồn nghiệp vụ có ý nghĩa và kiểm soát validation. Quy tắc mặc định không được làm người dùng khó nhận biết giao dịch đang được gán cho đơn vị nào.

### 15.3. Kiểm soát allocation cycle

Một cycle cần cấu hình:
- Kỳ và thời điểm chạy.
- Cost pool/sender và tài khoản nguồn.
- Receiver đủ điều kiện.
- Driver source và ngày chốt.
- Công thức rate và xử lý làm tròn.
- Thứ tự cycle nếu có nhiều bước.
- Quy tắc chi phí chưa phân bổ hoặc receiver không hoạt động.
- Quyền chạy, duyệt, đảo và chạy lại.
- Log, output và report đối soát.

Nếu chạy lại cycle sau khi dữ liệu driver thay đổi, hệ thống phải có cách đảo/reverse hoặc tính lại có kiểm soát để không cộng phân bổ hai lần. Không cho phép người dùng chạy lặp một allocation batch mà không kiểm tra trạng thái.

## 16. Phân quyền và quản trị thay đổi cấu trúc

### 16.1. Vai trò điển hình

| Vai trò | Trách nhiệm |
|---|---|
| Finance/controller | Sở hữu chính sách, cấu trúc trung tâm, allocation methodology và báo cáo quản trị |
| Cost center owner | Xác nhận ngân sách, chi phí và driver thuộc bộ phận |
| Profit center manager | Xác nhận kết quả kinh doanh và chi phí nhận |
| Data steward | Quản lý master data, mã, hierarchy, hiệu lực và chất lượng |
| ERP functional admin | Cấu hình và triển khai theo yêu cầu đã duyệt |
| Integration/data owner | Mapping dữ liệu từ hệ thống nguồn và đối soát |
| Internal control/security | Rà quyền, SoD, audit và phê duyệt đặc biệt |
| PMO/change authority | Điều phối thay đổi ảnh hưởng nhiều đơn vị hoặc wave |

### 16.2. Phân tách nhiệm vụ

Các quyền cần cân nhắc tách biệt:
- Tạo/sửa cost center và profit center.
- Thay đổi hierarchy/assignment.
- Sửa driver hoặc allocation formula.
- Chạy allocation cycle.
- Duyệt/đảo kết quả phân bổ.
- Xem báo cáo toàn tập đoàn hoặc dữ liệu pháp nhân khác.

Người sửa allocation rule không nên tự phê duyệt thay đổi của mình nếu chính sách yêu cầu phê duyệt độc lập. Quyền admin kỹ thuật cũng không đồng nghĩa quyền quyết định chính sách kế toán quản trị.

### 16.3. Thay đổi cơ cấu và hiệu lực

Khi sáp nhập, tách hoặc đổi tên bộ phận:
1. Xác định ngày hiệu lực và phạm vi giao dịch.
2. Quyết định tạo mã mới, đổi mô tả hay retire mã cũ.
3. Mapping cost center/profit center cũ sang mới.
4. Xác định cách xử lý ngân sách, giao dịch đang mở và lịch sử báo cáo.
5. Cập nhật quyền, owner, allocation cycle và report hierarchy.
6. Kiểm thử dữ liệu trước/sau và phê duyệt.
7. Lưu lịch sử, không tái sử dụng mã đã retired nếu làm mất khả năng truy vết.

Không sửa ngược lịch sử để tất cả năm trước hiện theo cơ cấu mới nếu báo cáo so sánh cần giữ cơ cấu tại thời điểm phát sinh. Nếu cần báo cáo theo cơ cấu mới, có thể cần một mapping/reporting view riêng.

## 17. Di chuyển dữ liệu khi triển khai ERP mới

### 17.1. Phạm vi dữ liệu cần chuẩn bị

| Nhóm dữ liệu | Nội dung | Kiểm tra |
|---|---|---|
| Cost center master | Mã, mô tả, owner, hierarchy, hiệu lực và trạng thái | Không trùng, đúng phạm vi và có owner |
| Profit center master | Mã, segment, hierarchy, assignment | Doanh thu/chi phí có thể gán đúng |
| Mapping tổ chức cũ–mới | Phòng ban, đơn vị, mã chi phí và mã quản trị | Mapping một-một/nhiều-một/một-nhiều có căn cứ |
| GL balances/actuals | Số dư và phát sinh theo chiều cũ | Tổng số và chiều báo cáo đối chiếu |
| Budget/plan | Ngân sách theo cost center/profit center | Tổng ngân sách theo cấp khớp nguồn |
| Driver history | FTE, users, diện tích, giờ máy và volume | Cùng kỳ, đơn vị tính, nguồn và owner |
| Allocation cycles | Sender, receiver, driver, rate và thứ tự | Rule được duyệt và có test expected result |
| Open commitments | PO, hợp đồng, dự án hoặc chi phí dở dang | Gán đúng đơn vị mới, không mất cam kết |
| Report hierarchy | Cây báo cáo và mapping lên tập đoàn | Tổng hợp và drill-down đúng |

### 17.2. Mapping một-nhiều và nhiều-một

Ví dụ cost center cũ **CC-OPS** bao gồm cả kho Bắc và kho Nam. Hệ thống mới cần tách thành **CC-WH-N** và **CC-WH-S**. Không thể chia toàn bộ số dư theo tỷ lệ tùy ý nếu có chứng từ, tài sản hoặc hợp đồng xác định được nơi phát sinh. Ưu tiên:
- Gắn giao dịch chi tiết theo kho/địa điểm nếu có.
- Phân loại tài sản và hợp đồng theo owner.
- Dùng tỷ lệ có căn cứ cho phần thực sự dùng chung.
- Ghi lại phần không xác định, người phê duyệt và cách xử lý.

Ngược lại, nếu nhiều cost center cũ được gộp vào một trung tâm mới, cần giữ mapping lịch sử để giải thích chênh lệch và báo cáo so sánh.

### 17.3. Đối soát trước và sau migration

- Tổng số cost center/profit center active theo pháp nhân.
- Số lượng và giá trị phát sinh theo tài khoản và chiều.
- Ngân sách theo trung tâm và hierarchy.
- Driver quantity theo kỳ.
- Tổng cost pool trước phân bổ.
- Tổng receiver sau phân bổ.
- Số dư và tổng chi phí không bị nhân đôi hoặc bỏ sót.
- Giao dịch mở và cam kết được gán đúng.
- Báo cáo profit center và budget-vs-actual được tái lập từ nguồn.

## 18. Kiểm thử SIT/UAT cho cấu trúc và phân bổ

### 18.1. Bộ test case tối thiểu

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ORG-CC-01 | Tạo cost center mới với owner và hiệu lực hợp lệ | Tạo được mã duy nhất, đúng hierarchy và quyền |
| ORG-CC-02 | Ghi chi phí vào cost center đã hết hiệu lực | Bị chặn hoặc định tuyến ngoại lệ theo policy |
| ORG-PC-03 | Ghi doanh thu cho profit center hợp lệ | Báo cáo nhận đúng revenue/dimension |
| ORG-DIM-04 | Gán cost center pháp nhân A với profit center không hợp lệ | Validation từ chối theo matrix |
| ORG-ALLOC-05 | Chạy phân bổ HR theo FTE | Receiver nhận đúng tỷ lệ, sender/receiver reconcile |
| ORG-ALLOC-06 | Driver thiếu hoặc tổng driver bằng 0 | Cycle dừng/đưa exception, không tự phân bổ sai |
| ORG-ALLOC-07 | Chạy lại cùng batch | Không tạo phân bổ trùng; reversal/re-run có kiểm soát |
| ORG-ALLOC-08 | Thay đổi driver giữa kỳ | Có version/approval và tính toán theo policy |
| ORG-ALLOC-09 | Tổng receiver không bằng sender do làm tròn | Chênh lệch được xử lý theo rule và giải thích |
| ORG-SEC-10 | User không có quyền sửa allocation rule | Bị chặn và có audit |
| ORG-SEC-11 | Người tạo rule tự duyệt | Bị chặn nếu SoD yêu cầu tách biệt |
| ORG-REP-12 | Chạy P&L theo profit center và cost center | Tổng nhóm khớp GL/management view và drill-down được |

### 18.2. Đối chiếu expected result

Với ví dụ tại mục 12, test phải chứng minh:
- Tổng cost pool nguồn = 120 triệu.
- HR phân bổ 18/12; IT 31,5/13,5; Facilities 36/9.
- Profit center Bắc nhận 85,5; Nam nhận 34,5.
- Tổng chi phí nhận = 120, không thiếu/không trùng.
- Driver snapshot, rule version, batch ID và người chạy có thể truy vết.

Nếu số liệu thực tế không khớp, phải xác định nguyên nhân là driver, mapping, rounding, kỳ, trạng thái cycle hay dữ liệu nguồn; không chỉnh tay receiver để làm cho tổng cân.

## 19. Đóng kỳ và báo cáo quản trị

### 19.1. Trình tự cuối kỳ minh họa

1. Khóa hoặc chốt dữ liệu driver theo kỳ: FTE, users, diện tích, giờ máy, số giao dịch.
2. Đối soát chi phí trực tiếp đã gán đúng cost center/profit center.
3. Kiểm tra các cost center chưa gán, tài khoản thiếu dimension và giao dịch sai tổ hợp.
4. Xác nhận cost pool, chi phí bị loại trừ và phần chưa phân bổ.
5. Chạy allocation cycle theo thứ tự đã duyệt.
6. Đối chiếu sender–receiver, tổng chi phí trước/sau và số dư còn lại.
7. Rà soát budget vs actual và giải thích biến động.
8. Lập profit center report, kiểm tra revenue, direct cost, allocated cost và margin.
9. Finance/controller review; người có thẩm quyền ký xác nhận.
10. Khóa kỳ và lưu snapshot, version, batch log và evidence.

### 19.2. Báo cáo cần có

| Báo cáo | Câu hỏi quản trị |
|---|---|
| Cost center actual vs budget | Bộ phận đang vượt hay tiết kiệm ngân sách? |
| Cost pool/sender report | Chi phí hỗ trợ hình thành từ tài khoản nào, bao nhiêu? |
| Allocation driver report | Driver nào được dùng, nguồn và số lượng ra sao? |
| Allocation result | Mỗi receiver nhận bao nhiêu từ từng pool? |
| Unallocated cost report | Còn chi phí nào chưa phân bổ và vì sao? |
| Profit center P&L | Doanh thu, direct cost, allocated cost và contribution là bao nhiêu? |
| Controllable vs non-controllable | Khoản nào thuộc quyền quản lý của người phụ trách? |
| Cost-to-serve/product profitability | Sản phẩm/khách hàng/kênh tiêu thụ nguồn lực thế nào? |
| Hierarchy comparison | Có thể tổng hợp và so sánh giữa các đơn vị/đơn vị mẹ không? |

### 19.3. Những dấu hiệu cần điều tra

- Cost center không có phát sinh nhưng driver vẫn lớn hoặc ngược lại.
- Một profit center nhận tỷ lệ chi phí hỗ trợ tăng đột biến mà không đổi mức sử dụng.
- Chi phí chưa phân bổ tích lũy qua nhiều kỳ.
- Allocation cycle chạy hai lần hoặc bị đảo không đầy đủ.
- Cost center hết hiệu lực vẫn nhận chi phí.
- Chi phí trực tiếp bị phân bổ thêm lần nữa.
- Profit center có doanh thu nhưng thiếu cost assignment hoặc ngược lại.
- Tổng báo cáo quản trị không đối chiếu được với GL theo phạm vi đã định.

## 20. Bài tập thực hành và hướng dẫn tự đối chiếu

### 20.1. Đề bài

Một doanh nghiệp có một pháp nhân và hai profit center **P-Bắc** và **P-Nam**. Trong tháng, các cost center hỗ trợ tập hợp:

| Cost center | Chi phí (triệu đồng) | Driver | P-Bắc | P-Nam |
|---|---:|---|---:|---:|
| HR | 24 | FTE | 30 | 70 |
| IT | 36 | Active users | 40 | 60 |
| Facilities | 20 | Diện tích | 75 | 25 |

Doanh thu và chi phí trực tiếp:
- P-Bắc: doanh thu 600 triệu, chi phí trực tiếp 350 triệu.
- P-Nam: doanh thu 900 triệu, chi phí trực tiếp 500 triệu.

Giả định:
- Các driver có cùng đơn vị tổng 100 cho từng pool.
- Toàn bộ cost pool được phân bổ trong kỳ.
- Không có hỗ trợ tương hỗ giữa các cost center.
- Không có khoản chi phí khác trong phép tính.

**Yêu cầu:**
1. Tính allocation rate của HR, IT và Facilities.
2. Tính chi phí từng pool phân bổ cho P-Bắc và P-Nam.
3. Tính tổng chi phí hỗ trợ mỗi profit center.
4. Tính contribution sau phân bổ của hai profit center và kiểm tra tổng.
5. Nêu ít nhất ba kiểm soát trước khi chốt allocation cycle.

### 20.2. Gợi ý đáp án

**Rate:**
- HR = 24/100 = **0,24 triệu/FTE**.
- IT = 36/100 = **0,36 triệu/user**.
- Facilities = 20/100 = **0,20 triệu/đơn vị diện tích**.

**Phân bổ:**

| Pool | P-Bắc | P-Nam | Tổng |
|---|---:|---:|---:|
| HR | 30 × 0,24 = **7,2** | 70 × 0,24 = **16,8** | 24 |
| IT | 40 × 0,36 = **14,4** | 60 × 0,36 = **21,6** | 36 |
| Facilities | 75 × 0,20 = **15** | 25 × 0,20 = **5** | 20 |
| **Tổng** | **36,6** | **43,4** | **80** |

**Contribution:**
- P-Bắc = 600 − 350 − 36,6 = **213,4 triệu đồng**.
- P-Nam = 900 − 500 − 43,4 = **356,6 triệu đồng**.
- Tổng = 213,4 + 356,6 = **570 triệu đồng**.

Kiểm tra tổng: doanh thu 1.500 − chi phí trực tiếp 850 − chi phí hỗ trợ 80 = **570 triệu đồng**. Phân bổ không làm tăng hoặc giảm tổng chi phí của doanh nghiệp; nó chỉ chuyển chi phí từ cost pool nguồn sang receiver trong báo cáo quản trị.

**Kiểm soát cần có:** (i) xác nhận driver và nguồn dữ liệu cùng kỳ; (ii) kiểm tra tổng sender/receiver bằng nhau, kể cả rounding; (iii) kiểm tra cost center/profit center hợp lệ và còn hiệu lực; (iv) kiểm tra quyền chạy/duyệt và chống chạy trùng; (v) lưu batch log, rule version và báo cáo ngoại lệ.

## 21. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Dùng cost center thay cho pháp nhân | Sai ranh giới sổ kế toán và nghĩa vụ pháp lý | Thiết kế legal entity riêng, liên kết dimension đúng |
| Tạo quá nhiều cost center | Tăng gánh nặng nhập liệu, quyền và báo cáo | Chỉ tách khi có owner, ngân sách hoặc nhu cầu quản trị rõ |
| Dùng profit center như một nhãn doanh thu | Không thấy đủ chi phí và kết quả | Định nghĩa cả direct cost, allocation và phạm vi contribution |
| Phân bổ mọi chi phí theo doanh thu | Không phản ánh mức sử dụng dịch vụ, làm méo lợi nhuận | Chọn driver theo nguyên nhân/benefit, phê duyệt và rà soát |
| Phân bổ hết chi phí nhàn rỗi vào sản phẩm | Giá thành và hiệu quả bị bóp méo | Xem xét công suất bình thường và báo cáo unused capacity |
| Không có owner cho driver | Tỷ lệ phân bổ thiếu căn cứ, không thể giải thích | Data owner xác nhận nguồn, kỳ và chất lượng |
| Chạy cycle nhiều lần | Chi phí bị nhân đôi | Batch ID, trạng thái, reversal/re-run và idempotency |
| Không kiểm tra giao dịch trực tiếp | Chi phí đã gán đúng vẫn bị phân bổ thêm | Loại trừ pool và kiểm tra direct tracing |
| Phân bổ qua pháp nhân mà bỏ qua liên công ty | Thiếu hợp đồng, hóa đơn, thuế hoặc đối soát | Tách internal allocation khỏi intercompany charge |
| Đổi cơ cấu nhưng sửa lịch sử tùy tiện | Mất khả năng so sánh và truy vết | Hiệu lực theo ngày, mapping lịch sử và báo cáo song song |
| Chỉ kiểm tra tổng phân bổ cân bằng | Driver có thể sai nhưng tổng vẫn đúng | Kiểm tra căn cứ driver, receiver và kết quả quản trị |
| Gắn mọi chiều vào mọi giao dịch | Tăng độ phức tạp và lỗi nhập liệu | Quy định dimension bắt buộc theo loại giao dịch |

## 22. Checklist nghiệm thu cấu trúc trung tâm và phân bổ

- [ ] Phân biệt rõ legal entity, business unit, cost center, profit center và cost object.
- [ ] Mỗi cost center/profit center có mã, mô tả, owner, phạm vi, hierarchy và hiệu lực.
- [ ] Quan hệ giữa cost center, profit center và pháp nhân được xác định; không tạo tổ hợp chiều sai.
- [ ] Quy tắc gán doanh thu, chi phí trực tiếp và chi phí hỗ trợ được phê duyệt.
- [ ] Cost pool có danh mục tài khoản, phạm vi, sender và cách xử lý khoản loại trừ.
- [ ] Allocation driver có định nghĩa, đơn vị, nguồn, owner, kỳ và bằng chứng.
- [ ] Allocation cycle có rate, receiver, thứ tự, rounding, zero driver và ngoại lệ.
- [ ] Phân biệt direct tracing, allocation, settlement và intercompany charge.
- [ ] Chi phí công suất nhàn rỗi/unused capacity được xem xét theo chính sách.
- [ ] Quyền tạo/sửa master, thay driver, chạy/duyệt cycle và xem báo cáo được phân tách.
- [ ] Mapping dữ liệu cũ–mới, budget, driver history và giao dịch mở đã được kiểm tra.
- [ ] SIT/UAT gồm tổ hợp chiều hợp lệ/không hợp lệ, phân bổ, chạy lại, rounding và report.
- [ ] Tổng sender/receiver và tổng chi phí trước/sau phân bổ đối chiếu được.
- [ ] Báo cáo phân biệt chi phí controllable/non-controllable và mức contribution.
- [ ] Đóng kỳ có owner, checklist, log, ngoại lệ, phê duyệt và snapshot.
- [ ] Tài liệu, SOP, hướng dẫn người dùng và runbook được bàn giao.

**Ghi nhớ:** Cost center cho biết **chi phí phát sinh và ai quản lý nguồn lực**; profit center cho biết **đơn vị kinh doanh tạo ra doanh thu và kết quả nào**; allocation structure giải thích **chi phí chung được chuyển đến đâu và vì sao**. Khi các đối tượng, driver, quyền, dữ liệu và quy trình đóng kỳ được thiết kế rõ ràng, ERP có thể cung cấp báo cáo trách nhiệm đáng tin cậy mà vẫn đối chiếu được với sổ kế toán và hoạt động thực tế.
