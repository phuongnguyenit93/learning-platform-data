# Chuyển bài học wave đầu vào template cho các wave sau

## 1. Mục tiêu và bối cảnh giá trị sau triển khai ERP

Trong dịch vụ ERP_IMPLEMENTATION, triển khai theo nhiều wave giúp doanh nghiệp đưa ERP vào vận hành theo từng nhóm pháp nhân, nhà máy, kho, chi nhánh hoặc quy trình. Wave đầu tiên tạo ra bằng chứng thực tế về cách thiết kế, dữ liệu, tích hợp, phân quyền, đào tạo, cutover và hỗ trợ hoạt động trong môi trường vận hành thật. Những kinh nghiệm này chỉ tạo giá trị cho wave sau khi được phân tích, xác minh và chuyển thành cách làm có thể tái sử dụng.

Nếu chỉ tổ chức buổi họp lessons learned rồi lưu biên bản, các wave sau thường lặp lại lỗi cũ: cùng một vấn đề mapping, cùng thiếu người duyệt, cùng đánh giá thấp thời gian đối soát hoặc cùng bỏ sót một nhóm người dùng theo ca. Ngược lại, nếu sao chép nguyên xi mọi quyết định của wave đầu, template có thể áp đặt giả định không phù hợp với pháp nhân, địa điểm, quy định hoặc quy mô khác.

Mục tiêu là biến bài học từ wave đầu thành tài sản triển khai có thể sử dụng và cải tiến:

- Thu thập bài học từ bằng chứng, không chỉ từ ý kiến cuối dự án.
- Phân biệt triệu chứng, nguyên nhân gốc, tác động và hành động.
- Xác định bài học nào áp dụng chung, bài học nào cần điều chỉnh theo wave.
- Chuyển bài học thành câu hỏi, bước kiểm tra, tiêu chí nghiệm thu, checklist hoặc mẫu dữ liệu.
- Gắn mỗi mục trong template với owner, thời điểm áp dụng và bằng chứng hoàn thành.
- Kiểm tra template có thực sự giảm lỗi, thời gian và chi phí ở wave sau hay không.

Kết quả cần đạt là một template triển khai được quản lý phiên bản, có nguồn gốc từ bài học đã xác minh, có hướng dẫn sử dụng và được cập nhật qua từng wave.

## 2. Phân biệt lesson learned, issue, action và standard

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Observation | Điều đã quan sát hoặc ghi nhận. | Kho mất nhiều thời gian xử lý giao dịch nhận hàng lỗi trong ngày đầu. |
| Issue/incident | Sự kiện cụ thể đã gây ảnh hưởng. | ASN từ hệ thống đối tác thiếu đơn vị tính nên WMS từ chối. |
| Root cause | Nguyên nhân đã được xác minh. | Mapping UoM không có quy tắc chuyển đổi cho một nhóm vật tư. |
| Lesson learned | Kết luận có thể áp dụng cho quyết định hoặc cách làm trong tương lai. | Cần kiểm tra UoM theo từng nhóm vật tư và chạy thử với dữ liệu đối tác trước SIT. |
| Action | Công việc cụ thể để xử lý hoặc phòng ngừa. | Bổ sung UoM mapping matrix và test case vào readiness gate. |
| Standard/template item | Yêu cầu hoặc công cụ được phê duyệt để dùng lặp lại. | Checklist kiểm tra UoM có owner, evidence và tiêu chí pass/fail. |

Một issue đã đóng chưa chắc tạo thành lesson learned. Một nhận xét chưa có bằng chứng cũng chưa đủ để trở thành standard bắt buộc. Cần đi từ quan sát tới nguyên nhân, kết luận, hành động và xác nhận hiệu quả.

## 3. Nguyên tắc thu thập bài học từ wave đầu

### 3.1. Thu thập trong suốt wave

Không đợi đến buổi retrospective cuối cùng mới hỏi mọi người nhớ điều gì. Ghi nhận bài học tại các mốc:

- Fit-gap và thiết kế quy trình.
- Cấu hình, migration và tích hợp.
- SIT, UAT và kiểm thử liên phòng ban.
- Đào tạo, đánh giá readiness và cutover rehearsal.
- Go-live và hypercare.
- Đóng kỳ đầu tiên và bàn giao vận hành.
- Đánh giá lợi ích sau một khoảng thời gian đủ để có dữ liệu.

### 3.2. Dùng nhiều nguồn bằng chứng

Nguồn phù hợp gồm:

- Defect/incident log và problem record.
- Change request, decision log và risk register.
- Kết quả SIT/UAT, test evidence và defect retest.
- Migration reconciliation, data quality và cutover report.
- Ticket, queue, interface log và thời gian xử lý.
- Training attendance kết hợp bài thực hành và readiness assessment.
- Close pack, báo cáo tài chính và đối chiếu subledger-to-GL.
- Phản hồi người dùng, phỏng vấn quản lý và quan sát công việc.
- KPI trước/sau triển khai và số liệu vận hành.

Không suy ra nguyên nhân chỉ từ một ticket hoặc một cuộc phỏng vấn. Ghép dữ liệu định lượng với bối cảnh vận hành để hiểu vấn đề.

### 3.3. Ghi cả điều làm tốt

Lessons learned không chỉ là danh sách lỗi. Ghi lại thực hành hiệu quả như mẫu test liên phòng ban, cách tổ chức ca hỗ trợ, quy trình xác nhận dữ liệu hoặc cách truyền thông đã giúp wave đạt mục tiêu. Những thực hành này có thể trở thành mẫu chuẩn nếu có bằng chứng và điều kiện áp dụng rõ.

## 4. Thu thập bài học theo cấu trúc thống nhất

Mỗi bài học cần có tối thiểu:

| Trường | Nội dung |
|---|---|
| Lesson ID | Mã duy nhất. |
| Wave/process/site | Wave, quy trình và địa điểm liên quan. |
| Phase/date | Giai đoạn và thời điểm xảy ra. |
| Observation | Điều gì đã xảy ra, mô tả trung lập. |
| Expected vs actual | Kết quả mong đợi và kết quả thực tế. |
| Impact | Tác động tới thời gian, chi phí, dữ liệu, kiểm soát hoặc người dùng. |
| Evidence | Ticket, log, test, báo cáo hoặc phỏng vấn liên quan. |
| Root cause | Nguyên nhân đã xác minh; ghi rõ nếu còn giả thuyết. |
| Contributing factors | Yếu tố làm vấn đề dễ xảy ra hoặc nặng hơn. |
| Lesson | Điều cần ghi nhớ cho wave sau. |
| Recommendation | Hành động đề xuất. |
| Applicability | Áp dụng chung, có điều kiện hay riêng địa phương. |
| Owner | Người chịu trách nhiệm xử lý và duy trì. |
| Due/trigger | Hạn hoặc mốc dự án phải áp dụng. |
| Status | New, Validating, Approved, Implemented, Retired... |

Mô tả phải đủ cụ thể để người không tham gia wave đầu hiểu bối cảnh. Tránh câu chung như “cần giao tiếp tốt hơn” nếu không nêu rõ ai cần thông tin gì, vào thời điểm nào và bằng kênh nào.

## 5. Phân tích nguyên nhân và xác minh bài học

### 5.1. Đi từ triệu chứng tới nguyên nhân

Một sự cố có thể có nhiều nguyên nhân:

- Thiết kế quy trình chưa bao phủ ngoại lệ.
- Dữ liệu hoặc mapping thiếu quy tắc.
- Cấu hình khác với quyết định đã duyệt.
- Interface thiếu kiểm tra idempotency.
- Test data không đại diện cho thực tế.
- Vai trò hoặc người thay thế chưa được xác định.
- Đào tạo chỉ đo tham dự, không đo năng lực.
- Lịch cutover không tính thời gian đối soát và rollback.

Không dừng ở nguyên nhân bề mặt như “người dùng nhập sai” nếu template có thể giúp ngăn lỗi bằng validation, hướng dẫn, quyền hoặc kiểm soát quy trình.

### 5.2. Xác minh nguyên nhân

Trước khi phê duyệt lesson:

1. Xác định sự kiện và phạm vi.
2. Thu thập evidence gốc và timestamp.
3. So sánh thiết kế/requirement với cấu hình và hành vi thực tế.
4. Kiểm tra các yếu tố phụ thuộc.
5. Phỏng vấn người thực hiện và owner.
6. Xác định nguyên nhân có thể tái diễn ở wave khác hay chỉ là sự kiện riêng.
7. Xác nhận lesson với process owner và nhóm chuyên môn.

Nếu nguyên nhân chưa chắc chắn, ghi trạng thái Validating và tránh đưa khuyến nghị đó thành standard bắt buộc.

### 5.3. Đo tác động

Định lượng khi có thể:

- Số giờ trễ hoặc số ngày ảnh hưởng milestone.
- Số giao dịch, người dùng, địa điểm hoặc pháp nhân bị ảnh hưởng.
- Số defect, incident, ticket và lần retry.
- Giá trị sai lệch, số lượng dữ liệu phải sửa hoặc journal điều chỉnh.
- Giờ làm thêm, chi phí vendor và chi phí khắc phục.
- Tỷ lệ task hoàn thành đúng lần đầu.

Nếu không có số liệu đáng tin cậy, ghi mô tả định tính và mức tin cậy; không tự tạo con số để làm bài học có vẻ thuyết phục.

## 6. Phân loại bài học để quyết định cách chuyển vào template

### 6.1. Nhóm theo chủ đề

- Governance, scope và quyết định.
- Process design và fit-gap.
- Data migration, cleansing và reconciliation.
- Configuration, extension và release.
- Integration và workflow.
- Access control, SoD và security.
- SIT/UAT, cross-functional và non-functional testing.
- Cutover, go-live và rollback.
- Organizational change, training và documentation.
- Hypercare, support và first operating cycle.
- Benefits realization và continuous improvement.

### 6.2. Nhóm theo tính áp dụng

| Nhóm | Cách xử lý |
|---|---|
| Universal control | Đưa vào template chuẩn cho mọi wave. |
| Conditional standard | Đưa vào template kèm điều kiện kích hoạt. |
| Local variation | Đưa vào phần địa phương hóa hoặc phụ lục của wave. |
| Reference/example | Lưu như ví dụ, không biến thành yêu cầu bắt buộc. |
| One-off event | Lưu hồ sơ, không cần đưa vào template chung nếu không có khả năng tái diễn. |
| Unverified | Tiếp tục xác minh, chưa phát hành. |

### 6.3. Câu hỏi quyết định khả năng tái sử dụng

- Vấn đề có thể xảy ra ở wave khác không?
- Nguyên nhân có thuộc cách làm chung của chương trình không?
- Có quy định pháp lý hoặc đặc thù địa phương làm thay đổi kết luận không?
- Biện pháp phòng ngừa có hiệu quả và khả thi không?
- Có thể viết thành câu hỏi kiểm tra hoặc tiêu chí pass/fail không?
- Chi phí áp dụng có tương xứng với rủi ro giảm được không?

## 7. Quyết định chuẩn hóa hay bản địa hóa

Không phải mọi bài học của wave đầu đều áp dụng nguyên xi. Cần tách:

**Phần chuẩn chung**

- Quy tắc quản lý thay đổi và phê duyệt.
- Cách tạo traceability từ requirement tới test và sign-off.
- Nguyên tắc đối chiếu dữ liệu và ngăn duplicate.
- Cách quản lý defect, risk và hard gate.
- Cấu trúc evidence, owner, deadline và escalation.

**Phần cần xác nhận theo wave**

- Company code, plant, warehouse, chart of accounts và currency.
- Lịch làm việc, múi giờ, ngày nghỉ và cut-off ngân hàng.
- Thuế, hóa đơn, quy định lưu trữ và yêu cầu địa phương.
- Quy trình, hạn mức, role và approval matrix của pháp nhân.
- Master data, mapping và interface của hệ thống địa phương.
- Ngôn ngữ, nhóm người dùng và nhu cầu hỗ trợ theo ca.

Template chuẩn nên có trường “áp dụng chung/điều chỉnh/không áp dụng”, lý do, người phê duyệt và bằng chứng. Không cho phép wave tự xóa một control chung mà không có phê duyệt ngoại lệ.

## 8. Chuyển lesson thành một mục template có thể thực thi

Một lesson chỉ hữu ích khi người triển khai biết phải làm gì. Chuyển nó thành một hoặc nhiều dạng:

- Câu hỏi bắt buộc trong workshop.
- Task có owner và deadline.
- Checklist trước một gate.
- Tiêu chí pass/fail trong SIT/UAT.
- Trường bắt buộc trong template dữ liệu.
- Quy tắc validation hoặc đối chiếu.
- Runbook hoặc decision tree.
- Mẫu thông báo, training hoặc handover.
- KPI hoặc dashboard cần theo dõi.

Mỗi template item cần có:

1. Item ID và tiêu đề.
2. Lesson ID nguồn.
3. Mục tiêu/risks được kiểm soát.
4. Điều kiện áp dụng.
5. Thời điểm phải thực hiện.
6. Hướng dẫn và đầu ra yêu cầu.
7. Owner, reviewer và approver.
8. Bằng chứng phải lưu.
9. Tiêu chí pass/fail hoặc điều kiện chấp nhận ngoại lệ.
10. Link tới tài liệu/runbook liên quan.

Không đưa một câu khuyến nghị mơ hồ vào template rồi coi như đã khắc phục bài học.

## 9. Cấu trúc template cho wave tiếp theo

Một bộ template có thể tổ chức theo các phần sau:

| Phần template | Nội dung | Ví dụ đầu ra |
|---|---|---|
| 1. Wave profile | Pháp nhân, site, scope, module, lịch và dependency. | Wave charter/profile. |
| 2. Applicability assessment | Bài học/standard nào áp dụng, điều chỉnh hoặc không áp dụng. | Applicability matrix. |
| 3. Governance | Owner, RACI, decision rights và escalation. | RACI/decision log. |
| 4. Process & design | Quy trình, fit-gap, ngoại lệ và approval. | Process design/sign-off. |
| 5. Data & migration | Source, mapping, cleansing, load, reconciliation. | Data workbook và reconciliation pack. |
| 6. Configuration & integration | Baseline, interface, role và release. | Config/integration register. |
| 7. Test & quality | SIT/UAT, cross-functional, volume và regression. | Test pack/evidence. |
| 8. Change & training | Impact, readiness, tài liệu và năng lực. | Training/readiness matrix. |
| 9. Cutover & go-live | Checklist, rollback, hard gate và quyết định. | Cutover plan/go-live pack. |
| 10. Hypercare & handover | Roster, SLA, queue, runbook và exit criteria. | Support/handover pack. |
| 11. Benefits tracking | Baseline, target, owner và kỳ đo. | Benefits register/dashboard. |
| 12. Lessons feedback | Ghi nhận, xác minh và cập nhật bài học mới. | Lessons register/change request. |

Không phải wave nào cũng cần mọi trường ở cùng mức chi tiết. Có thể đánh dấu Not Applicable với lý do và phê duyệt, nhưng không xóa cấu trúc traceability.

## 10. Applicability matrix cho mỗi wave

Trước khi khởi động, Wave Lead và các owner rà soát danh mục bài học:

| Lesson ID | Bài học | Phân loại | Wave mới áp dụng? | Điều chỉnh | Owner/evidence |
|---|---|---|---|---|---|
| LL-DATA-004 | Đối chiếu theo business key, không chỉ tổng số dư | Universal control | Có | Thêm key địa phương và currency | Data Owner / reconciliation report |
| LL-WH-002 | Có hỗ trợ L2 theo ca kho | Conditional | Có nếu kho nhiều ca | Theo lịch site | Operations / roster |
| LL-PAY-003 | Kiểm tra bank cut-off trước payment run | Local variation | Có | Theo ngân hàng và ngày nghỉ | Treasury / calendar |
| LL-TRN-006 | Đánh giá thực hành theo vai trò | Universal control | Có | Dùng task theo role của wave | Training Lead / assessment |

Mã và nội dung trong bảng là ví dụ. Danh mục thật phải trỏ tới lesson đã được phê duyệt trong repository.

Kết quả applicability assessment cần được ký bởi owner tương ứng. Mục “không áp dụng” phải có lý do, tác động và người phê duyệt; không chấp nhận để trống.

## 11. Gắn template với các gate của dự án

Đưa bài học vào đúng thời điểm để ngăn vấn đề trước khi xảy ra:

| Gate | Template item cần kiểm tra | Điều kiện tối thiểu |
|---|---|---|
| Wave kickoff | Applicability, owner, dependency và local variation | Có owner và kế hoạch áp dụng cho từng lesson bắt buộc. |
| Design sign-off | Process, role, data và interface assumptions | Gap/exception có quyết định và traceability. |
| Migration readiness | Data mapping, key uniqueness và reconciliation | Không có sai lệch trọng yếu chưa giải thích. |
| SIT exit | Interface, retry, negative path và cross-functional flow | Bằng chứng test đạt và defect có quyết định. |
| UAT/readiness | Task thực hành, role coverage và SOP | Vai trò trọng yếu chứng minh năng lực. |
| Cutover rehearsal | Snapshot, late transaction, rollback và handover | Thời gian và phương án khôi phục đã được kiểm chứng. |
| Go-live decision | Hard gate, residual risk và sign-off | Không có hard blocker chưa xử lý. |
| Hypercare exit | Ticket, queue, reconciliation và ownership | Chỉ số ổn định theo tiêu chí đã duyệt. |
| Benefits review | Baseline, actual, target và owner | Có dữ liệu đo và kế hoạch hành động. |

Lesson phải xuất hiện trước gate nơi nó có thể phòng ngừa rủi ro. Đưa bài học cutover vào buổi retrospective sau UAT là quá muộn nếu nó có thể được kiểm tra ở rehearsal.

## 12. Quản lý owner và trách nhiệm duy trì template

| Vai trò | Trách nhiệm |
|---|---|
| Program/PMO Lead | Chủ sở hữu quy trình lessons learned và template cấp chương trình. |
| Wave Lead | Bảo đảm wave mới thực hiện applicability assessment. |
| Lesson Owner | Xác minh nguyên nhân, tác động và đề xuất xử lý. |
| Functional/Data/Technical Owner | Xác nhận nội dung chuyên môn và tiêu chí kiểm tra. |
| Process Owner | Chấp thuận control nghiệp vụ và ngoại lệ. |
| Quality/PMO | Kiểm tra traceability, evidence và việc áp dụng tại gate. |
| Template Custodian | Quản lý phiên bản, phát hành và archive template. |
| Steering Committee | Quyết định thay đổi chuẩn chung hoặc chấp nhận ngoại lệ trọng yếu. |

Mỗi lesson phải có một owner chịu trách nhiệm tới khi hành động được thực hiện và hiệu quả được xác minh. “Cả dự án chịu trách nhiệm” không phải một owner có thể theo dõi.

## 13. Quy trình quản lý phiên bản template

### 13.1. Vòng đời thay đổi

1. Ghi lesson mới hoặc đề xuất thay đổi từ wave.
2. Xác minh evidence, nguyên nhân và khả năng tái diễn.
3. Đánh giá ảnh hưởng tới template, checklist, gate và tài liệu liên quan.
4. Soạn thay đổi và liên kết Lesson ID nguồn.
5. Review bởi owner chuyên môn và Wave Lead đại diện.
6. Phê duyệt theo governance cấp chương trình.
7. Phát hành version mới, ngày hiệu lực và release note.
8. Thông báo cho các wave đang chuẩn bị hoặc đang triển khai.
9. Đánh giá tác động tới wave đang chạy và quyết định áp dụng.
10. Lưu version cũ và lịch sử quyết định.

### 13.2. Quy ước version

Có thể dùng major/minor/patch theo policy:

- Major: thay đổi gate, trách nhiệm, control hoặc cấu trúc template.
- Minor: bổ sung item, câu hỏi, ví dụ hoặc bằng chứng mới.
- Patch: sửa lỗi diễn đạt, link hoặc định dạng không đổi ý nghĩa.

Quy tắc cụ thể phải được thống nhất. Không tự tăng version chỉ vì có người sửa file.

### 13.3. Không thay đổi hồi tố một cách âm thầm

Nếu template đổi khi wave đang chạy, phải xác định:

- Wave nào bắt buộc áp dụng version mới.
- Mục nào cần làm lại hoặc bổ sung evidence.
- Mốc nào đã qua và có cần mở lại gate không.
- Ai phê duyệt chuyển tiếp.

Không yêu cầu wave đang ở cutover thay đổi hàng loạt một cách thiếu kiểm soát; cũng không bỏ qua một control Critical chỉ vì template mới phát hành muộn.

## 14. Đo lường mức độ áp dụng bài học

Không đo thành công bằng số lesson đã nhập vào template. Cần kiểm tra chúng có được sử dụng và tạo kết quả hay không:

| Chỉ số | Cách đo |
|---|---|
| Lesson applicability coverage | Tỷ lệ lesson bắt buộc đã được đánh giá ở mỗi wave. |
| Template adoption | Tỷ lệ item áp dụng có evidence đạt gate. |
| Repeat incident rate | Tỷ lệ sự cố lặp lại cùng nguyên nhân giữa các wave. |
| Defect escape rate | Defect đáng lẽ được phát hiện ở gate trước nhưng lọt sang giai đoạn sau. |
| First-pass test rate | Tỷ lệ test đạt ngay lần đầu theo phạm vi tương đương. |
| Migration reconciliation variance | Số lượng/giá trị chênh lệch chưa giải thích. |
| Cutover overrun | Thời gian vượt kế hoạch cutover. |
| Hypercare ticket volume | Ticket theo người dùng, quy trình và site sau go-live. |
| Time to resolve | Thời gian xử lý các sự cố cùng nhóm. |
| Benefit realization | Actual so với baseline/target đã duyệt. |

So sánh giữa các wave phải chuẩn hóa phạm vi, quy mô và độ phức tạp. Wave có nhiều nhà máy hơn không nên bị đánh giá kém chỉ vì tổng ticket lớn hơn; cần xem tỷ lệ trên giao dịch, người dùng hoặc site tương đương.

## 15. Ví dụ thực hành: chuyển bài học từ Wave 1 sang Wave 2

**Tình huống minh họa:** Wave 1 triển khai ERP cho một trung tâm phân phối và một pháp nhân. Wave 2 sẽ triển khai thêm hai kho, một nhà máy và một pháp nhân khác. Một số bài học sau được xác minh:

### 15.1. Bài học nguồn từ Wave 1

| Lesson ID | Bằng chứng Wave 1 | Nguyên nhân đã xác minh | Bài học |
|---|---|---|---|
| LL-DATA-004 | Tổng AR cân nhưng hai khách hàng bị hoán đổi khoản mở. | Chuẩn hóa business key làm mất phần phân biệt mã khách. | Đối chiếu theo business key và đối tượng, không chỉ tổng số dư. |
| LL-WH-002 | Ticket kho tăng ở ca tối; L2 chỉ có trong giờ hành chính. | Coverage không theo giờ hoạt động thực tế của kho. | Bố trí L2 theo ca hoặc on-call có thời gian phản hồi rõ. |
| LL-INT-003 | Một số request timeout nhưng đích đã tạo chứng từ. | Retry không tra cứu business key và trạng thái commit trước. | Kiểm tra idempotency và trạng thái đích trước retry. |
| LL-TRN-006 | Attendance đào tạo cao nhưng một nhóm approver không làm được task ngoại lệ. | Chỉ đo tham dự, không kiểm tra năng lực theo role. | Bắt buộc practical assessment cho vai trò trọng yếu. |

### 15.2. Chuyển thành template item cho Wave 2

| Template ID | Nội dung bắt buộc | Gate | Evidence |
|---|---|---|---|
| TMP-DATA-014 | Kiểm tra tính duy nhất của business key và reconciliation theo đối tượng. | Migration readiness | Mapping test, duplicate check và subledger reconciliation. |
| TMP-OPS-008 | Lập coverage matrix theo ca của từng kho và xác định backup L2. | Operational readiness | Roster, on-call response drill và escalation matrix. |
| TMP-INT-011 | Test timeout sau commit, retry cùng business key và ngăn duplicate. | SIT exit | Log, target document lookup và kết quả idempotency test. |
| TMP-TRN-006 | Đánh giá thực hành theo vai trò, gồm approver và ngoại lệ. | UAT/readiness | Task result, role coverage và sign-off. |

### 15.3. Điều chỉnh theo đặc thù Wave 2

- Hai kho có giờ hoạt động khác nhau nên TMP-OPS-008 phải có lịch theo từng site.
- Nhà máy có production order, WIP và variance nên TMP-DATA-014 bổ sung đối chiếu theo plant, material và cost object.
- Pháp nhân mới có thể dùng bank và chart of accounts khác; phải thực hiện local applicability assessment.
- Quy trình approval có thể khác hạn mức; TMP-TRN-006 giữ yêu cầu kiểm tra năng lực nhưng dùng task và ngưỡng của Wave 2.

### 15.4. Xác nhận hiệu quả sau Wave 2

Sau go-live, so sánh:

- Có còn lỗi hoán đổi business key hoặc sai đối tượng không?
- Có incident duplicate sau timeout không?
- Ca kho có nhận hỗ trợ đúng SLA không?
- Approver có hoàn thành task ngoại lệ ngay lần đầu không?
- Có phát sinh workaround ngoài template không?

Nếu lỗi lặp lại, xem lại root cause và chất lượng control. Không đánh dấu lesson “đã giải quyết” chỉ vì template có một dòng nhắc tới.

## 16. Quản lý ngoại lệ và bài học mâu thuẫn giữa các wave

Các wave có thể đưa ra kết luận khác nhau vì quy mô, giải pháp, địa phương hoặc quy trình khác nhau. Khi có mâu thuẫn:

1. Kiểm tra hai wave có cùng định nghĩa, scope và cách đo không.
2. Xem xét khác biệt về cấu hình, dữ liệu, volume, site và tổ chức.
3. Phân biệt standard chung với local variation.
4. Thu thập evidence từ cả hai wave.
5. Đánh giá rủi ro của từng lựa chọn.
6. Quyết định giữ standard, bổ sung điều kiện hoặc tạo nhánh riêng.
7. Ghi người phê duyệt, lý do và ngày review lại.

Không chọn kết luận của wave mới nhất chỉ vì nó mới hơn. Cũng không giữ standard cũ nếu bằng chứng mới cho thấy control không còn hiệu quả.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ họp lessons learned ở cuối wave. | Mất chi tiết và bằng chứng của sự cố. | Ghi nhận xuyên suốt các gate. |
| Ghi nhận xét chung chung. | Wave sau không biết cần làm gì. | Dùng observation, root cause, impact và action cụ thể. |
| Đưa mọi issue vào template. | Template quá dài và mất trọng tâm. | Phân loại universal, conditional, local và one-off. |
| Sao chép nguyên xi wave đầu. | Bỏ qua khác biệt pháp nhân/site. | Có applicability assessment và local variation. |
| Không gắn lesson với gate. | Bài học được đọc nhưng không được thực hiện. | Đưa item vào đúng mốc kiểm soát. |
| Không có owner. | Hành động bị bỏ quên. | Chỉ định một owner và deadline. |
| Đo số lesson thay vì kết quả. | Template phình to nhưng lỗi vẫn lặp. | Đo repeat incident, adoption và benefits. |
| Sửa template không quản lý version. | Các wave dùng bản khác nhau. | Version, release note và applicability date. |
| Không kiểm tra hiệu quả wave sau. | Lesson cũ tồn tại dù không còn phù hợp. | Review evidence sau mỗi wave. |

## 18. Checklist chuyển bài học wave đầu thành template

### Thu thập và xác minh

- [ ] Lesson được ghi trong suốt các giai đoạn của Wave 1.
- [ ] Có evidence, expected/actual và phạm vi tác động.
- [ ] Root cause được xác minh hoặc đánh dấu còn giả thuyết.
- [ ] Có cả bài học thành công và bài học từ sự cố.
- [ ] Lesson có owner và trạng thái.

### Phân loại và quyết định

- [ ] Lesson được phân loại theo chủ đề.
- [ ] Đã xác định universal, conditional, local, reference hay one-off.
- [ ] Có lý do cho nội dung không áp dụng.
- [ ] Đã xem xét rủi ro và chi phí khi chuẩn hóa.
- [ ] Process/technical owner xác nhận nội dung.

### Chuyển thành template

- [ ] Mỗi item có Lesson ID nguồn và mục tiêu kiểm soát.
- [ ] Có điều kiện áp dụng, thời điểm, owner và reviewer.
- [ ] Có đầu ra, evidence và tiêu chí pass/fail.
- [ ] Được gắn với gate thích hợp.
- [ ] Có phần địa phương hóa mà không bỏ mất control chung.

### Phát hành và đo hiệu quả

- [ ] Template có version, approver, ngày hiệu lực và release note.
- [ ] Wave mới đã hoàn thành applicability matrix.
- [ ] Ngoại lệ có approval và evidence.
- [ ] Đo repeat incident, template adoption và lợi ích sau wave.
- [ ] Bài học mới được đưa lại vào quy trình cải tiến template.

**Kết quả cần đạt:** bài học wave đầu chỉ trở thành template khi có bằng chứng, nguyên nhân và khuyến nghị được xác minh, có owner và cách kiểm tra. Template phải chỉ rõ nội dung áp dụng chung, điều kiện kích hoạt và phần cần địa phương hóa; từng item được gắn với gate, đầu ra và evidence. Sau wave tiếp theo, chương trình phải đo xem lỗi có giảm, chất lượng có tăng và lợi ích có đạt hay không, rồi cập nhật template theo quy trình quản lý phiên bản.
