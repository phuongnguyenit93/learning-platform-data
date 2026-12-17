# Ngưỡng chấp nhận, danh sách ngoại lệ và người chịu trách nhiệm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tiêu chí đối soát, ngưỡng chấp nhận, sai lệch được phép và ngoại lệ cần xử lý.
2. Xây dựng ngưỡng theo từng loại dữ liệu và rủi ro, thay vì dùng một tỷ lệ khớp tổng thể để kết luận migration thành công.
3. Đối soát dữ liệu theo khóa, đối tượng, chứng từ, số lượng, giá trị, trạng thái, quan hệ và tài khoản sổ cái.
4. Phân loại sai lệch theo mức độ nghiêm trọng, xác định nguyên nhân, phạm vi ảnh hưởng và điều kiện đóng.
5. Lập danh sách ngoại lệ có mã, dữ kiện, owner, người xử lý, người phê duyệt, hạn xử lý và bằng chứng.
6. Phân biệt ngoại lệ có thể được chấp nhận có điều kiện với sai lệch không được phép chấp nhận.
7. Phân công trách nhiệm giữa data owner, chủ quy trình, tài chính, kho, IT, đội migration, vận hành và ban chỉ đạo.
8. Ra quyết định GO/NO-GO dựa trên ngưỡng, ngoại lệ, chữ ký nghiệp vụ và cửa sổ khôi phục.
9. Áp dụng các nguyên tắc trên vào diễn tập CD-09, bao gồm lỗi hoán đổi đối tác R1, sửa và chạy R2, nhánh kiểm tra BP-B thiếu trường, giao dịch thử và đơn ngoại tuyến OFF-09.

Bài thuộc chương **Đối soát dữ liệu** của **ERP_IMPLEMENTATION**. Triển khai ERP phải chứng minh dữ liệu sau chuyển đổi đúng với nguồn, đúng ý nghĩa nghiệp vụ và đủ điều kiện để người dùng vận hành. Đối soát không kết thúc ở việc tổng số tiền cân hoặc job báo thành công. Mỗi sai lệch cần có ngưỡng đánh giá, người chịu trách nhiệm và quyết định được ghi lại. Đây là cơ sở để nghiệm thu migration, bảo vệ cutover và bàn giao cho đơn vị vận hành.

## 1. Tiêu chí đối soát, ngưỡng chấp nhận và ngoại lệ

Ba khái niệm này cần được định nghĩa riêng trước khi chạy migration.

- **Tiêu chí đối soát (Reconciliation criterion):** điều kiện cần kiểm tra. Ví dụ mỗi khoản AR phải gắn đúng Business Partner, đúng số chứng từ, đúng số tiền còn mở và đúng ngày đến hạn.
- **Ngưỡng chấp nhận (Acceptance threshold):** mức sai lệch tối đa cho phép đối với tiêu chí. Ví dụ số lượng trên từng khoản mở phải khớp tuyệt đối; một số trường mô tả không trọng yếu có thể cho phép chuẩn hóa theo quy tắc đã duyệt.
- **Ngoại lệ (Exception):** trường hợp không đáp ứng tiêu chí hoặc thiếu dữ liệu để kết luận. Ngoại lệ phải được ghi nhận, phân loại, giao người xử lý và theo dõi tới khi đóng hoặc được chấp nhận đúng thẩm quyền.

Một tiêu chí có thể có ngưỡng bằng 0. Điều đó có nghĩa không cho phép sai lệch ở trường hoặc nghiệp vụ đó. Một ngoại lệ không tự động trở thành sai lệch được chấp nhận chỉ vì đã được ghi vào danh sách.

### 1.1. Vì sao không dùng một tỷ lệ khớp chung?

Giả sử 99,9% trong 10.000 dòng đã khớp, nhưng 10 dòng còn lại gồm một khoản phải thu bị gán nhầm khách hàng, một số lượng tồn kho sai và một khoản thanh toán bị trùng. Tỷ lệ khớp tổng thể cao vẫn có thể che giấu rủi ro lớn.

Tương tự, tổng AR có thể khớp 130 triệu nhưng hai khoản 80 và 50 triệu bị hoán đổi giữa hai khách hàng. Tổng số không đổi, bảng cân đối có thể vẫn cân, nhưng tuổi nợ và người chịu trách nhiệm thu hồi đã sai.

Do đó, cần đặt ngưỡng theo từng chiều:

- Định danh và quan hệ đối tượng.
- Số chứng từ và khóa nguồn.
- Số lượng và đơn vị tính.
- Giá trị tiền và tiền tệ.
- Ngày chứng từ, ngày ghi sổ, ngày đến hạn.
- Trạng thái và điều kiện nghiệp vụ.
- Tài khoản đối chiếu và số dư GL.
- Quyền truy cập và phạm vi tổ chức.
- Tính đầy đủ của bằng chứng và audit.

### 1.2. Ngưỡng phải được phê duyệt trước khi xem kết quả

Nếu chỉ đặt ngưỡng sau khi phát hiện sai lệch, đội dự án có thể vô tình nới ngưỡng để biến một kết quả không đạt thành đạt. Vì vậy:

1. Chủ dữ liệu và chủ quy trình xác định tiêu chí.
2. Tài chính/kho xác nhận các ngưỡng số lượng, tiền và đơn vị.
3. IT/đội migration xác nhận cách đo và nguồn bằng chứng.
4. Người có thẩm quyền phê duyệt ngưỡng và ngoại lệ được phép.
5. Ghi phiên bản, ngày hiệu lực và phạm vi áp dụng.
6. Giữ ngưỡng cố định trong một lượt kiểm thử; nếu thay đổi, phải ghi lý do, tăng version và chạy lại các kiểm tra liên quan.

Không thay ngưỡng chỉ để làm báo cáo đạt. Thay đổi ngưỡng là một quyết định nghiệp vụ và phải có người chịu trách nhiệm.

## 2. Phân cấp ngưỡng theo rủi ro dữ liệu

Một khung thực hành có thể chia thành ba nhóm.

### 2.1. Ngưỡng bằng không

Dùng cho sai lệch có thể làm mất định danh, sai nghĩa vụ tài chính, sai số lượng hoặc tạo tác động không thể chấp nhận.

Ví dụ:

- Một khoản mở phải ánh xạ đúng một đối tác.
- Không được mất, nhân đôi hoặc hoán đổi khóa nguồn.
- Số tiền còn mở trên từng chứng từ phải khớp.
- Số lượng trên từng dòng tồn kho phải khớp theo UOM và vị trí.
- Không được ghi nhận một khoản thanh toán hoặc giao dịch kho hai lần.
- Không được nạp sai pháp nhân, tài khoản đối chiếu hoặc currency.
- Không được tự gán ngày đến hạn khi nguồn chưa có cơ sở.
- Không được có khoản mở chưa giải thích nhưng vẫn báo batch đã hoàn tất.

Với CD-09, yêu cầu được nêu rõ: **không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử**. Do đó, các trường này có ngưỡng sai lệch bằng 0 cho từng khoản, không chỉ cho tổng.

### 2.2. Ngưỡng có kiểm soát

Một số trường có thể có sai khác kỹ thuật hoặc quy tắc chuẩn hóa, nhưng chỉ khi đã xác định trước.

Ví dụ:

- Khoảng trắng hoặc cách viết hoa/thường được chuẩn hóa theo quy tắc.
- Chuỗi mô tả có thể được cắt theo giới hạn trường nếu không làm mất thông tin bắt buộc và owner chấp nhận.
- Giá trị làm tròn có thể có sai số theo độ chính xác tiền tệ được ERP và chính sách kế toán xác nhận.
- Ngày giờ có thể được chuyển timezone theo quy tắc đã thống nhất, miễn ngày nghiệp vụ không bị lệch.
- Trường không bắt buộc có thể để trống nếu đích cho phép và quy trình không cần trường đó.

Mỗi ngưỡng có kiểm soát phải nêu đơn vị, cách tính, chiều so sánh, phạm vi và người phê duyệt. Không áp dụng dung sai tiền tệ hoặc số lượng chung cho mọi entity.

### 2.3. Không đủ dữ liệu để kết luận

Thiếu dữ liệu không phải là khớp và cũng không phải là sai lệch bằng 0.

Ví dụ:
- AP-01 còn phải trả 70 triệu nhưng chưa có ngày đến hạn.
- Một mã đối tác nguồn không có crosswalk đã được xác nhận.
- Trạng thái nguồn chưa có định nghĩa.
- Một batch thiếu bằng chứng snapshot hoặc checksum.
- Hệ thống đích timeout nên chưa biết giao dịch đã commit hay chưa.

Những trường hợp này cần trạng thái chưa xác định, blocked hoặc pending owner review. Không tự suy diễn giá trị để lấp chỗ trống.

## 3. Xây dựng ma trận tiêu chí và ngưỡng chấp nhận

Một ma trận ngưỡng phải nêu rõ đối tượng, cách so sánh, mức chấp nhận và người xác nhận.

| Nhóm kiểm soát | Tiêu chí | Ngưỡng tham khảo | Người xác nhận |
|---|---|---|---|
| Định danh đối tác | Source key → Business Partner | Chính xác 100%, không hoán đổi/gộp nhầm | Data Owner, AR/AP Lead |
| Khoản mở | Số lượng record theo source key | Không thiếu, không trùng, không thừa ngoài quy tắc | Migration Lead, Process Owner |
| Giá trị khoản mở | Original/open amount theo từng chứng từ | Sai lệch bằng 0 trong CD-09 | Finance Controller |
| Ngày đến hạn | Due date và bucket tuổi nợ | Khớp nguồn; thiếu ngày phải ghi chưa xác định | AR/AP Lead |
| Tồn kho | Số lượng theo item × kho × vị trí × UOM | Sai lệch bằng 0 trong bài thử | Warehouse Lead |
| Giá trị tồn | Giá trị theo phương pháp định giá được duyệt | Khớp theo chính sách và độ chính xác đã duyệt | Inventory Accountant |
| Tài sản | Nguyên giá, hao mòn, giá trị còn lại | Các cấu phần khớp; không ghi trùng giá trị còn lại | Fixed Asset Accountant |
| Tiền gửi | Số dư theo tài khoản và sao kê | Khớp số đã đối chiếu | Treasury/Bank Reconciliation Owner |
| Sổ cái | Tổng Nợ/Có và tài khoản đối chiếu | Nợ = Có; subledger khớp GL | Finance Controller |
| Trạng thái | Open/closed/blocked/disputed | Đúng ý nghĩa nghiệp vụ, không tự đổi trạng thái | Process Owner |
| Quyền truy cập | Pháp nhân, vai trò và dữ liệu nhạy cảm | Không có truy cập vượt phạm vi đã duyệt | Security/IT, Data Owner |
| Bằng chứng | Run, batch, mapping version, sign-off | Đầy đủ, truy vết được, không thiếu owner | Migration Lead, PMO |

Ngưỡng trong bảng là khung để đặc tả. Với dữ liệu CD-09, các ngưỡng số tiền, số lượng và khóa của khoản mở được xác định bằng 0 sai lệch. Với trường không có dữ kiện, phải giữ trạng thái chưa xác định và xin xác nhận, không tự đặt ngưỡng.

### 3.1. Xác định phạm vi đo

Mỗi ngưỡng phải nói rõ đo ở đâu:

- Theo từng record hay tổng hợp?
- Theo từng đối tác hay toàn pháp nhân?
- Theo từng chứng từ hay từng tài khoản?
- Theo từng kho hay tổng toàn doanh nghiệp?
- Theo currency giao dịch hay currency hạch toán?
- Theo ngày chốt hay ngày chạy batch?
- Trước hay sau khi ghi nhận các giao dịch phát sinh sau cut-off?

Ví dụ, kiểm tra tổng AR 130 triệu là cần thiết nhưng chưa đủ. Cần kiểm tra AR-01 80 triệu ở BP-A và AR-02 50 triệu ở BP-B. Tương tự, tổng tồn kho có thể khớp 60 triệu nhưng số lượng phải đúng tại đúng mã hàng và vị trí PL1/K01/M01/L01.

### 3.2. Ngưỡng cho từng khoản mở trong CD-09

Đối với AR/AP trong bộ dữ liệu này:

- Source key phải duy nhất và giữ nguyên tiền tố.
- Target BP phải đúng theo crosswalk.
- Số chứng từ phải truy vết được.
- Giá trị từng khoản phải khớp tuyệt đối.
- Ngày đến hạn phải giữ đúng nếu nguồn có.
- Trạng thái thanh toán phải đúng.
- Không tạo duplicate khi chạy lại.
- Không bù trừ AR với AP tùy tiện.
- Không nạp số dư tổng lần thứ hai nếu open items đã tạo số dư tài khoản đối chiếu.

Một khoản có số tiền đúng nhưng gắn sai BP là FAIL. Một khoản có BP đúng nhưng amount sai là FAIL. Không dùng việc tổng AR hoặc GL cân để bù cho lỗi từng record.

## 4. Đối soát nhiều cấp và phép tính chênh lệch

Cần đối soát theo thứ tự từ khóa và bản ghi đến tổng nghiệp vụ.

### 4.1. Các cấp đối soát

1. **Record level:** từng source key có đúng một target record?
2. **Partner level:** tổng khoản mở theo từng BP có khớp?
3. **Document level:** số chứng từ, ngày, trạng thái và số còn mở đúng?
4. **Subledger level:** tổng AR/AP theo pháp nhân, currency và tài khoản đối chiếu đúng?
5. **General Ledger level:** tài khoản đối chiếu và bảng cân đối thử đúng?
6. **Cross-process level:** dữ liệu công nợ liên kết đúng với đơn mua/bán, hóa đơn, thanh toán, kho?
7. **Operational level:** người dùng đúng vai trò có thể truy cập và xử lý giao dịch?

### 4.2. Công thức chênh lệch

Quy ước trong bài:

\[
Variance=Target-Source
\]

Ví dụ:
- Source AR của BP-A: 80 triệu.
- Target AR của BP-A: 50 triệu.
- Variance: 50 − 80 = -30 triệu.

Với BP-B:
- Source: 50 triệu.
- Target: 80 triệu.
- Variance: 80 − 50 = +30 triệu.

Tổng variance bằng 0 nhưng từng đối tác vẫn sai. Do đó, phải xem cả dấu và giá trị theo từng khóa.

### 4.3. Đối soát count và trạng thái

Một công thức tổng hợp có thể dùng:

\[
N_{source}=N_{matched}+N_{rejected}+N_{skipped}+N_{unresolved}
\]

Các nhóm phải loại trừ lẫn nhau theo định nghĩa báo cáo. Không đếm một record vừa rejected vừa skipped. Chỉ được xem batch hoàn tất khi mọi record có trạng thái cuối hợp lệ hoặc ngoại lệ được phê duyệt rõ.

Đối với khoản mở CD-09, không cho phép record unresolved ở bước ký đối soát. AP-01 có thiếu due date cần được thể hiện là ngoại lệ về tuổi nợ; việc chấp nhận open amount 70 triệu và việc chấp nhận báo cáo aging là hai quyết định khác nhau.

## 5. Phân loại sai lệch và mức độ nghiêm trọng

Mức độ phải dựa trên tác động, không chỉ dựa vào số lượng record.

| Severity | Mô tả | Ví dụ | Ảnh hưởng tới GO |
|---|---|---|---|
| **Critical** | Sai định danh, tiền, số lượng, pháp nhân, duplicate hoặc mất khả năng khôi phục; có thể gây thiệt hại lớn | Hoán đổi BP-A/BP-B; sai số dư; ghi tồn hai lần | NO-GO cho phạm vi bị ảnh hưởng |
| **High** | Sai trạng thái, due date, quan hệ hoặc quyền có thể làm sai xử lý nghiệp vụ | Khoản quá hạn gắn sai khách hàng; AP thiếu due date khi payment workflow cần trường này | Thường NO-GO cho quy trình liên quan cho tới khi xử lý/duyệt ngoại lệ |
| **Medium** | Sai dữ liệu có thể khoanh vùng, chưa gây tác động trọng yếu nhưng cần sửa trước khi sử dụng phạm vi liên quan | Mô tả không chuẩn, metadata sai | Có thể chấp nhận có điều kiện nếu owner phê duyệt và không ảnh hưởng kiểm soát |
| **Low** | Sai khác trình bày không làm thay đổi ý nghĩa hoặc xử lý | Cách viết hoa/thường được phép chuẩn hóa | Có thể chấp nhận theo rule đã duyệt |

### 5.1. Phân loại theo nguyên nhân

- Mapping/crosswalk sai.
- Chuẩn hóa làm mất thông tin định danh.
- Dữ liệu nguồn thiếu hoặc sai.
- Reference/master data chưa tồn tại.
- Quy tắc tính ngày, UOM hoặc currency sai.
- Dependency chưa nạp.
- Lỗi kỹ thuật, timeout hoặc trạng thái commit chưa rõ.
- Quyền truy cập hoặc phạm vi pháp nhân sai.
- Lỗi đối soát do thiếu chiều hoặc tổng hợp sai.
- Lỗi vận hành: chạy sai snapshot, sai version hoặc nhầm môi trường.

Phân loại nguyên nhân giúp giao đúng owner. Lỗi crosswalk khách hàng cần data steward và AR owner; lỗi tài khoản đối chiếu cần finance; lỗi kho/UOM cần inventory owner; lỗi run/checkpoint cần migration/IT.

## 6. Danh sách ngoại lệ (Exception Register)

Exception Register là hồ sơ quản lý mọi sai lệch, thiếu dữ liệu, quyết định ngoại lệ và công việc khắc phục. Đây là nguồn kiểm soát để không có lỗi bị bỏ quên trong email, chat hoặc file cá nhân.

### 6.1. Trường thông tin tối thiểu

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất |
| Run/Batch/Attempt ID | Lượt chạy và batch phát sinh |
| Source key/Target key | Khóa nguồn và khóa đích liên quan |
| Entity/process | AR, AP, inventory, fixed asset, bank, GL… |
| Cut-off/snapshot | Thời điểm dữ liệu được chốt |
| Criterion ID | Tiêu chí không đạt |
| Threshold | Ngưỡng đã phê duyệt |
| Expected value | Giá trị mong đợi |
| Actual value | Giá trị thực tế |
| Variance | Chênh lệch theo quy ước |
| Severity | Critical/High/Medium/Low |
| Status | New, Assigned, In Progress, Retest, Accepted Exception, Closed… |
| Root cause | Nguyên nhân gốc hoặc trạng thái đang điều tra |
| Business impact | Quy trình, số dư hoặc người dùng bị ảnh hưởng |
| Owner | Người chịu trách nhiệm cuối cùng về việc đóng |
| Assignee | Người trực tiếp xử lý |
| Approver | Người có quyền chấp nhận ngoại lệ hoặc thay đổi |
| Action/mitigation | Việc cần làm và biện pháp tạm thời |
| Due date | Hạn xử lý |
| Evidence | Log, báo cáo, mapping, ảnh hoặc sign-off được bảo vệ |
| Retest result | Kết quả kiểm thử lại |
| Closure decision | Đóng, chấp nhận có điều kiện, hoặc chuyển NO-GO |
| Closed by/at | Người và thời điểm đóng |

Owner, assignee và approver có thể là ba người khác nhau. Không giao một ngoại lệ nhạy cảm cho cùng người gây ra lỗi để tự xác nhận đã khắc phục mà không có review độc lập.

### 6.2. Trạng thái ngoại lệ

Một vòng đời tham khảo:

- **NEW:** vừa phát hiện, chưa phân loại.
- **TRIAGED:** đã xác định loại lỗi, severity và phạm vi.
- **ASSIGNED:** có owner và assignee.
- **IN_PROGRESS:** đang điều tra hoặc sửa.
- **READY_FOR_RETEST:** đã sửa, chờ chạy lại.
- **RETEST_FAILED:** kiểm tra lại vẫn không đạt.
- **RETEST_PASSED:** bằng chứng cho thấy tiêu chí đã đạt.
- **ACCEPTED_EXCEPTION:** được người có thẩm quyền chấp nhận có điều kiện, có thời hạn và kiểm soát bù trừ.
- **CLOSED:** đã xử lý và xác minh đầy đủ.
- **REJECTED:** đề xuất chấp nhận ngoại lệ bị từ chối; tiếp tục sửa hoặc NO-GO.

Không đánh dấu CLOSED chỉ vì đã có người nhận việc. Cũng không đánh dấu ACCEPTED_EXCEPTION chỉ vì người quản lý đã trả lời đồng ý trong chat; phải có phạm vi, lý do, rủi ro, hạn và bằng chứng phê duyệt.

### 6.3. Ví dụ Exception Register CD-09

| ID | Vấn đề | Severity | Owner chính | Trạng thái/điều kiện đóng |
|---|---|---|---|---|
| EX-09-01 | R1 hoán đổi AR-01 và AR-02 giữa BP-A/BP-B; BP-A -30, BP-B +30 | Critical | Data Steward + AR Lead | Không chấp nhận; sửa crosswalk, reset/đảo R1 hợp lệ, chạy R2 và đối soát từng BP |
| EX-09-02 | AP-01 còn 70 triệu nhưng thiếu due date | High hoặc theo phân loại rủi ro đã duyệt | AP Lead | Xác minh nguồn/điều khoản; nếu chưa có, giữ aging là chưa xác định và không kết luận quá hạn |
| EX-09-03 | Nhánh thử riêng BP-B thiếu trường bắt buộc | High trong nhánh kiểm thử | BP Data Owner | BP-B bị từ chối đúng; AR-02 không gán sang BP khác; sau bổ sung chỉ retry phần đủ điều kiện |
| EX-09-04 | Giao dịch thu thử 20 triệu cho AR-01 sau R2 | Thử nghiệm, không phải lỗi nguồn | AR Lead + Test Lead | Giữ trong bản sao sau R2; không đưa vào snapshot 20:00 |
| EX-09-05 | OFF-09 phát sinh lúc 21:55 trong cửa sổ freeze | Operational exception cần kiểm soát | Process Owner + Cutover Lead | Có offline register; nhập đúng một lần sau mở hệ thống và đối soát |

Severity của EX-09-02 phụ thuộc việc ngày đến hạn có bắt buộc để vận hành thanh toán hoặc báo cáo tại thời điểm go-live hay không. Dù phân loại severity nào, không được tự tạo ngày đến hạn. Nếu nghiệp vụ cần due date để thanh toán đúng, phải NO-GO phần quy trình bị ảnh hưởng cho tới khi xác minh hoặc có kiểm soát được phê duyệt.

## 7. Quy trình xử lý ngoại lệ

Một ngoại lệ cần đi qua các bước có thể kiểm tra lại:

1. **Phát hiện:** ghi nhận sai lệch cùng snapshot, source key, target key và tiêu chí.
2. **Khoanh vùng:** xác định các batch, đối tác, chứng từ, tài khoản và quy trình bị ảnh hưởng.
3. **Phân loại:** severity, nguyên nhân sơ bộ và điều kiện ngăn tiếp diễn.
4. **Giao trách nhiệm:** chỉ định owner, assignee, approver và hạn xử lý.
5. **Điều tra:** đối chiếu nguồn, mapping version, log, trạng thái đích và dependency.
6. **Quyết định:** sửa dữ liệu nguồn, sửa crosswalk, đổi mapping, rerun, reset/rollback hoặc chấp nhận ngoại lệ có điều kiện.
7. **Thực hiện:** dùng change/attempt có định danh; giữ nguyên bằng chứng trước sửa.
8. **Kiểm tra lại:** chạy test liên quan và đối soát độc lập.
9. **Phê duyệt:** owner xác nhận nghiệp vụ, người có thẩm quyền chấp nhận rủi ro nếu còn ngoại lệ.
10. **Đóng:** ghi kết quả, người đóng, thời điểm và bằng chứng; cập nhật dashboard và báo cáo go/no-go.

### 7.1. Không sửa dữ liệu đích bằng thao tác không truy vết

Khi phát hiện BP sai, không sửa tay bản ghi đích rồi xóa dấu vết R1. Cần giữ nguyên nhật ký, ghi rõ mapping sai, cách reset/đảo hợp lệ và kết quả R2. Nếu dữ liệu đã phát sinh giao dịch nghiệp vụ, đánh giá tác động và dùng chứng từ điều chỉnh/đảo phù hợp thay vì xóa.

### 7.2. Xác định phạm vi ảnh hưởng

Một mapping sai có thể ảnh hưởng nhiều entity. Ví dụ chuẩn hóa mã khách hàng làm mất tiền tố có thể tác động:
- Hồ sơ BP.
- Khoản mở AR.
- Đơn bán còn mở.
- Hóa đơn và thanh toán chưa phân bổ.
- Báo cáo tuổi nợ và phân quyền theo khách hàng.

Không chỉ sửa hai dòng đã phát hiện nếu cùng rule đã áp dụng cho hàng nghìn bản ghi. Phải xác định toàn bộ tập bản ghi được xử lý bởi mapping version đó và chạy lại các kiểm tra liên quan.

## 8. Phân công trách nhiệm và RACI

Mỗi tiêu chí cần một người chịu trách nhiệm cuối cùng về tính đúng nghiệp vụ. Đội migration chịu trách nhiệm thực hiện kỹ thuật nhưng không thay thế chữ ký của tài chính, kho hoặc chủ dữ liệu.

### 8.1. Vai trò chính

- **Data Owner:** chịu trách nhiệm định nghĩa và chất lượng dữ liệu trong phạm vi.
- **Data Steward:** duy trì crosswalk, định nghĩa, quy tắc chuẩn hóa và xử lý ngoại lệ dữ liệu.
- **Process Owner:** xác nhận trạng thái, quy trình, điều kiện nghiệp vụ và chấp nhận kết quả vận hành.
- **Finance Controller/AR/AP Lead:** xác nhận công nợ, tài khoản đối chiếu, tuổi nợ và GL.
- **Warehouse Lead:** xác nhận số lượng, UOM, kho, vị trí và giá trị tồn.
- **Fixed Asset Accountant:** xác nhận nguyên giá, hao mòn và giá trị còn lại.
- **Treasury/Bank Reconciliation Owner:** xác nhận số dư ngân hàng và sao kê.
- **Migration Lead:** quản lý run, batch, mapping version, log, rerun và đối soát kỹ thuật.
- **IT/Operations Lead:** quản lý freeze, backup/restore, kết nối, tác vụ, giao diện và nhân sự trực.
- **Security/Access Owner:** xác nhận quyền, phạm vi và dữ liệu nhạy cảm.
- **Independent Reviewer/QA:** kiểm tra độc lập bằng chứng và kết quả.
- **Steering Committee:** quyết định GO/NO-GO và chấp nhận rủi ro ở cấp dự án.

### 8.2. Ma trận RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối và phê duyệt trong phạm vi; C = được tham vấn; I = được thông báo.

| Công việc | Data Owner/Steward | Process Owner | Finance/Kho | Migration Lead | IT/Ops | QA/Reviewer | Ban chỉ đạo |
|---|---|---|---|---|---|---|---|
| Định nghĩa khóa/crosswalk | A/R | C | C | C | I | C | I |
| Xác nhận AR/AP và tuổi nợ | C | C | A/R | R | I | C | I |
| Xác nhận tồn kho/UOM | C | C | A/R (Kho) | R | I | C | I |
| Xác nhận FA/Bank/GL | C | C | A/R (Tài chính) | R | I | C | I |
| Tạo batch và chạy migration | C | I | C | A/R | R | C | I |
| Quản lý backup/restore/cutover | I | C | C | R | A/R | C | I |
| Phân loại và giao ngoại lệ | A/R theo dữ liệu | A theo nghiệp vụ | R theo domain | R về kỹ thuật | C | C | I |
| Xác minh retest | A theo dữ liệu | A theo nghiệp vụ | R theo domain | R | C | R độc lập | I |
| Ký đối soát domain | C | A theo quy trình | A/R theo domain | C | I | C | I |
| Quyết định GO/NO-GO | C | C | C | C | C | C | A |

Trong thực tế, một số vai trò có thể gộp theo quy mô tổ chức, nhưng phải giữ kiểm soát độc lập đối với giao dịch và ngoại lệ trọng yếu. RACI không thay thế ma trận phê duyệt tài chính hoặc SoD.

### 8.3. Phân công cụ thể cho CD-09

| Dữ liệu/việc | Người chịu trách nhiệm xác nhận |
|---|---|
| AR-01, AR-02, BP-A/BP-B, due date và tuổi nợ | Trưởng tài chính/AR Lead cùng Data Owner đối tác |
| AP-01, 70 triệu và ngày đến hạn còn thiếu | AP Lead/Trưởng tài chính |
| ST-01, 100 chiếc, 600.000 đồng/chiếc, kho PL1/K01/M01/L01 | Trưởng kho |
| FA-01, nguyên giá 120, hao mòn 30, giá trị còn lại 90 | Kế toán tài sản cố định |
| BK-01/NH-01, số dư 40 và sao kê | Treasury/Bank Reconciliation Owner |
| Mapping, R1/R2, run ID, batch log và chống trùng | Migration Lead và Data Steward |
| Freeze, tác vụ/giao diện, backup/restore, kết nối và nhân sự trực | Trưởng vận hành/IT |
| Quyết định cuối cùng và chấp nhận rủi ro dự án | Ban chỉ đạo |

Không để Migration Lead tự ký thay trưởng tài chính về tuổi nợ hoặc thay trưởng kho về số lượng thực tế.

## 9. Điều kiện chấp nhận ngoại lệ

Không phải mọi ngoại lệ đều có thể được chấp nhận. Cần phân biệt:

- **Sai lệch không thể chấp nhận:** vi phạm ngưỡng bằng 0 hoặc làm sai dữ liệu trọng yếu.
- **Ngoại lệ có thể xử lý trước go-live:** cần sửa và kiểm tra lại.
- **Ngoại lệ có thể chấp nhận có điều kiện:** dữ liệu không sai ở mức trọng yếu, ảnh hưởng được khoanh vùng, có biện pháp bù trừ và người có thẩm quyền chấp nhận.
- **Ngoại lệ chưa đủ thông tin:** không thể kết luận; giữ trạng thái blocked/pending.

### 9.1. Điều kiện tối thiểu cho accepted exception

Một ngoại lệ chỉ có thể được chấp nhận có điều kiện nếu:

1. Có mô tả chính xác và phạm vi record/quy trình bị ảnh hưởng.
2. Nguyên nhân đã biết hoặc rủi ro chưa biết được mô tả rõ.
3. Không vi phạm ngưỡng zero-tolerance được phê duyệt.
4. Có owner và assignee cụ thể.
5. Có biện pháp giảm thiểu và hướng dẫn người dùng.
6. Có hạn xử lý và cách theo dõi.
7. Có approver đúng thẩm quyền, độc lập phù hợp.
8. Có bằng chứng và được đưa vào quyết định go/no-go.
9. Không làm sai số dư, khóa, số lượng hoặc quyền trọng yếu.
10. Có điều kiện tự hết hạn hoặc review lại nếu ngoại lệ kéo dài.

### 9.2. Trường hợp không được dùng accepted exception

Trong CD-09, không được chấp nhận:
- AR-01/AR-02 gắn sai BP.
- Khoản mở bị thiếu, trùng hoặc sai tiền.
- Số lượng tồn sai.
- Bảng đối chiếu GL không khớp.
- Không xác định được dữ liệu đã commit hay chưa mà vẫn tiếp tục nạp.
- Thiếu thời gian khôi phục theo mốc quyết định.
- Chưa có chữ ký của chủ nghiệp vụ cho dữ liệu trọng yếu.

AP-01 thiếu due date cần được phân biệt: số phải trả 70 triệu vẫn có thể được kiểm tra về đối tác, chứng từ và amount; nhưng tuổi nợ chưa thể xác định. Nếu due date là trường bắt buộc để vận hành thanh toán hoặc báo cáo go-live, đó là điều kiện chặn phần quy trình liên quan cho tới khi xác minh. Nếu ERP cho phép lưu khoản mở mà không có due date, chỉ có thể chấp nhận số dư với ngoại lệ aging được ghi rõ và phê duyệt; không được đưa AP-01 vào bucket quá hạn hoặc chưa đến hạn bằng suy đoán.

## 10. Quyết định GO/NO-GO

Quyết định phải kết hợp ngưỡng, ngoại lệ, bằng chứng và thời gian vận hành.

### 10.1. GO

Có thể GO khi:

- Các tiêu chí trọng yếu đạt ngưỡng đã duyệt.
- Không còn sai lệch critical/high chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Mọi khoản mở có khóa, đối tác, chứng từ, số tiền và trạng thái đúng.
- Các tổng đối soát theo pháp nhân/tài khoản khớp.
- Các ngoại lệ còn lại có owner, hạn, kiểm soát và phê duyệt.
- Quyền truy cập, kết nối, tác vụ, giao diện và backup/restore đã xác minh.
- Người trực và người quyết định sẵn sàng.
- Biên bản ký xác nhận đầy đủ.

### 10.2. NO-GO

NO-GO khi có một trong các điều kiện:

- Sai khóa hoặc hoán đổi đối tác.
- Sai số lượng hoặc tiền trên khoản mở.
- Có duplicate hoặc khoản bị mất.
- Subledger và GL không khớp.
- Không rõ giao dịch đã commit hay chưa.
- Có dữ liệu bị nạp sai pháp nhân/kho hoặc sai quyền.
- Trường bắt buộc chưa có và không có phương án được duyệt.
- Chủ nghiệp vụ không ký số liệu.
- Không còn đủ cửa sổ rollback và xác minh.
- Không có nhân sự vận hành hoặc khả năng phục hồi.

### 10.3. GO có điều kiện

Chỉ dùng khi quy trình quản trị cho phép và ngoại lệ không vi phạm ngưỡng bắt buộc. Quyết định phải nêu:
- Phạm vi được phép mở.
- Phạm vi bị khóa/chưa dùng.
- Người chịu trách nhiệm.
- Biện pháp kiểm soát tạm.
- Hạn hoàn thành.
- Điều kiện tự động chuyển NO-GO hoặc dừng nếu rủi ro tăng.

Không dùng GO có điều kiện để hợp thức hóa dữ liệu khóa, số lượng hoặc tiền đang sai trong CD-09.

## 11. Áp dụng ngưỡng vào số dư CT09

Bộ số CD-09 dùng VND, giờ Việt Nam, chốt lúc **20:00 ngày 30/09/2026**. Các giá trị tiền dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

### 11.1. Ngưỡng cho công nợ

| Record | Expected | Ngưỡng | Kết quả cần có |
|---|---|---|---|
| AR-01 | BP-A, 80 triệu, due 25/09 | Khóa và tiền sai lệch 0 | Đúng BP-A, 80 triệu; quá hạn 5 ngày |
| AR-02 | BP-B, 50 triệu, due 12/10 | Khóa và tiền sai lệch 0 | Đúng BP-B, 50 triệu; còn 12 ngày |
| AP-01 | BP-C, 70 triệu | Khóa và tiền sai lệch 0; due date phải được xác minh hoặc đánh dấu chưa xác định | Đúng BP-C, 70 triệu; không tự gán aging |

### 11.2. Ngưỡng cho tồn kho, tài sản và tiền gửi

- **ST-01:** 100 chiếc × 600.000 đồng = 60 triệu tại PL1/K01/M01/L01. Phải khớp số lượng, UOM, kho và giá trị. Không chỉ so tổng tiền.
- **FA-01:** nguyên giá 120 triệu, hao mòn lũy kế 30 triệu, giá trị còn lại 90 triệu. Bảng cân đối ghi nguyên giá và hao mòn; không cộng thêm 90 triệu vào GL.
- **BK-01:** NH-01 có số dư 40 triệu, đã đối chiếu sao kê. Số dư đích phải khớp đúng ảnh chốt và sao kê đã xác nhận.

### 11.3. Bảng cân đối thử

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 |  |  |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

\[
TotalDebit=130+60+120+40=350
\]

\[
TotalCredit=30+70+250=350
\]

Nợ bằng Có là điều kiện cần, không phải điều kiện đủ. Phải đối chiếu AR theo từng BP, AP theo từng BP/chứng từ, tồn theo kho/item và tài sản theo nguyên giá/hao mòn. Nếu open items đã tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng AR/AP lần thứ hai.

## 12. R1: ngoại lệ trọng yếu dù tổng vẫn khớp

Ở R1, bước chuẩn hóa sai rút A-09 và B-09 thành cùng khóa 09. Sau đó crosswalk bị ghép nhầm:

- AR-01 đáng lẽ thuộc BP-A, nhưng thực tế sang BP-B.
- AR-02 đáng lẽ thuộc BP-B, nhưng thực tế sang BP-A.

Chênh lệch theo quy ước đích trừ nguồn:

| Đối tác | Nguồn đúng | R1 thực tế | Chênh lệch |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

R1 không đạt ngưỡng:
- Sai khóa/định danh đối tác.
- Sai số dư theo BP.
- Khoản quá hạn của A-09 bị gán sang BP-B.
- Khoản chưa đến hạn của B-09 bị gán sang BP-A.

Dù tổng AR là 130 và GL cân, R1 vẫn là **NO-GO**. Không được dùng tổng variance bằng 0 để đóng ngoại lệ.

### 12.1. Ghi nhận ngoại lệ R1

Exception record cần có:
- ID và run/batch R1.
- Source keys AR-01 và AR-02.
- Expected mapping và actual mapping.
- BP-A: -30 triệu; BP-B: +30 triệu.
- Root cause: chuẩn hóa mất tiền tố A-/B-.
- Severity: Critical.
- Owner: Data Steward và AR Lead.
- Assignee: đội mapping/migration.
- Approver: chủ dữ liệu/chủ quy trình có thẩm quyền.
- Action: giữ log R1, sửa crosswalk, reset/đảo hợp lệ trong môi trường thử, chạy R2 và đối soát.
- Evidence: snapshot, mapping version, batch log, báo cáo trước/sau.
- Closure: mỗi source key đúng một target BP, số tiền và due date đúng, không duplicate.

### 12.2. Không xóa dấu vết R1

Giữ nguyên log R1 và đánh dấu hai dòng sai. Dùng thủ tục reset/rollback hoặc đảo hợp lệ trong môi trường thử trước R2. Xác minh kết quả reset, không để hai khoản R1 còn hiệu lực và không nạp chồng hai khoản mới. Nếu đã phát sinh tác động nghiệp vụ, phải đánh giá và dùng giao dịch bù/điều chỉnh phù hợp.

## 13. R2: điều kiện đóng ngoại lệ và nghiệm thu

R2 chạy lại cùng đầu vào sau khi sửa crosswalk. R2 chỉ đạt khi:

1. AR-01 ánh xạ BP-A đúng một lần.
2. AR-02 ánh xạ BP-B đúng một lần.
3. AR-01 có 80 triệu và due date 25/09/2026.
4. AR-02 có 50 triệu và due date 12/10/2026.
5. BP-A variance bằng 0.
6. BP-B variance bằng 0.
7. Tổng AR bằng 130 triệu.
8. Không mất hoặc trùng source key.
9. Tài khoản đối chiếu AR/GL không tăng hai lần.
10. R1 và R2 có nhật ký riêng và liên kết được.
11. Trưởng tài chính/AR Lead ký đối chiếu.
12. Chủ dữ liệu xác nhận crosswalk.

Không được đánh dấu EX-09-01 là CLOSED chỉ vì R2 job báo Success. Phải có kết quả record-level, partner-level, subledger/GL và sign-off.

### 13.1. Nhánh thử BP-B thiếu trường bắt buộc

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra cách từ chối:

- BP-B phải bị từ chối với lý do và mã lỗi rõ.
- AR-02 phụ thuộc BP-B không được tự gán sang BP-A hoặc một đối tác khác.
- Batch phải hiển thị record reject/blocked/unresolved theo thiết kế.
- Không được báo batch hoàn tất nếu record chưa có trạng thái cuối hợp lệ.
- Sau khi bổ sung trường và xác nhận BP-B, chỉ retry phần đủ điều kiện.
- Không tạo duplicate cho các record đã nạp đúng.
- Giữ riêng nhật ký nhánh thử, không cộng dồn vào R2 chính.

Owner của trường bắt buộc là Data Owner/BP Steward; Migration Lead ghi nhận trạng thái và thực hiện retry sau phê duyệt. Người kiểm tra độc lập xác nhận BP-B và AR-02 đã liên kết đúng.

## 14. Giao dịch thử sau R2 và ranh giới ảnh chốt

Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Giao dịch này nhằm kiểm tra xử lý sau migration, không thuộc ảnh chốt 20:00 ngày 30/09/2026.

| Khoản | Trước thử | Giao dịch thử | Sau thử |
|---|---:|---:|---:|
| AR-01/BP-A | 80 | Thu 20 | 60 |
| AR-02/BP-B | 50 | Không đổi | 50 |
| Tổng AR | 130 | Giảm 20 | 110 |
| Tiền gửi NH-01 | 40 | Tăng 20 | 60 |

Ngưỡng chấp nhận của test:
- Khoản thu gắn đúng AR-01/BP-A.
- AR-01 còn 60 triệu.
- AR-02 vẫn 50 triệu.
- Tổng AR sau test là 110 triệu.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Không ghi nhận khoản thu hai lần.
- Audit và chứng từ thu tham chiếu đúng.
- Giao dịch thử được đánh dấu và loại khỏi biên bản số dư lúc chốt.

Nếu đưa số dư sau test vào báo cáo opening balance, sẽ làm sai mốc thời gian và trộn dữ liệu vận hành sau cut-off vào snapshot đầu kỳ. Vì vậy, giữ riêng biên bản số dư chốt và nhật ký giao dịch thử.

## 15. Mốc thời gian cutover và ngưỡng quyết định

Ngưỡng chấp nhận không chỉ là số liệu. Trong cutover, thời gian khôi phục là một điều kiện vận hành bắt buộc.

### 15.1. Đồng hồ CD-09

| Giờ Việt Nam | Công việc |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo dependency |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2: 40 phút; kiểm chứng: 20 phút |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Thời gian quay lui:
- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- Tổng: 75 phút.

Mốc quyết định cuối:

\[
00{:}00-75\text{ phút}=22{:}45
\]

Tại 22:10, R2 cần 40 phút và kiểm chứng cần 20 phút, nên dự kiến xác nhận lúc 23:10. Mốc này muộn hơn 22:45. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo phải quyết định hoãn và bắt đầu khôi phục **trước hoặc tại 22:45**, không chờ tới 23:10.

### 15.2. Ngưỡng quyết định ở 22:45

Tại mốc cuối, các điều kiện không đạt gồm:
- R1 còn sai BP và chưa được chủ nghiệp vụ ký.
- R2 chưa hoàn tất và chưa có bằng chứng kiểm chứng.
- Nếu tiếp tục, sẽ không còn đủ 75 phút khôi phục, xác minh và dự phòng.
- Không thể lấy tổng AR/GL cân làm lý do bỏ qua sai lệch đối tác.

Do đó quyết định phù hợp là **NO-GO, hoãn cutover và bắt đầu khôi phục trước hoặc tại 22:45**.

Không được kéo dài thời gian quyết định chỉ vì đội migration đang chạy gần xong. Cửa sổ khôi phục là một ngưỡng được xác định trước; nếu vượt qua, khả năng quay lui an toàn không còn được bảo đảm.

### 15.3. Rehearsal độc lập tiếp theo

Ở lần diễn tập độc lập sau, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Chỉ GO nếu đồng thời xác nhận:

- Số dư và khoản mở đúng.
- Phân quyền đúng.
- Kết nối và tích hợp hoạt động.
- Khả năng phục hồi được kiểm chứng.
- Nhân sự trực và người quyết định sẵn sàng.
- Tất cả sign-off bắt buộc đã có.
- Ngoại lệ còn lại nằm trong ngưỡng và có owner/mitigation.
- Giao dịch ngoại tuyến được kiểm soát.

Thời điểm hoàn tất trước 22:35 là điều kiện thời gian của lần rehearsal này, không thay thế các tiêu chí dữ liệu và vận hành.

## 16. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc 21:55 trong cửa sổ chuyển đổi. Đây là giao dịch sau snapshot 20:00.

Cần quản lý trong offline transaction register:
- Mã OFF-09 và source reference.
- Thời điểm phát sinh 21:55, giờ Việt Nam.
- Người tạo, người chịu trách nhiệm và chứng từ liên quan.
- Giá trị, đối tác và trạng thái theo quy trình nghiệp vụ.
- Hệ thống được chọn để ghi nhận sau khi mở giao dịch.
- Trạng thái nhập, người nhập và bằng chứng đối soát.
- Kiểm tra duplicate trước khi ghi nhận.

Ngưỡng chấp nhận:
- OFF-09 được nhập đúng một lần.
- Không có bản ghi trùng từ nguồn khác.
- Giao dịch được ghi vào hệ thống được chọn sau khi mở.
- Không cộng OFF-09 vào ảnh chốt 20:00.
- Số dư sau khi nhập được đối soát và theo dõi.

Owner là Process Owner; người thực hiện nhập là bộ phận nghiệp vụ được giao; Migration/Cutover Lead kiểm soát register và đối soát. Nếu OFF-09 không có owner hoặc không thể xác định đã nhập hay chưa, phải giữ trạng thái pending và không nhập lặp.

## 17. Bàn giao và chữ ký chịu trách nhiệm

Biên bản bàn giao phải tách ba loại bằng chứng: nhật ký kỹ thuật, xác nhận nghiệp vụ và quyết định dự án.

| Người ký | Nội dung xác nhận |
|---|---|
| Trưởng tài chính | Công nợ AR/AP, tài khoản đối chiếu, tuổi nợ và sổ cái |
| Trưởng kho | Số lượng, UOM, kho, vị trí và giá trị tồn |
| Kế toán tài sản | Nguyên giá, hao mòn và giá trị còn lại |
| Treasury/Bank Owner | Số dư NH-01 và đối chiếu sao kê |
| Trưởng vận hành | Thời gian cutover, khả năng phục hồi, tác vụ/giao diện và nhân sự trực |
| Data Owner/Steward | Crosswalk, khóa đối tác, dữ liệu chủ và ngoại lệ dữ liệu |
| Migration Lead | Run ID, batch, mapping version, log, trạng thái và đối soát kỹ thuật |
| Ban chỉ đạo | Quyết định cuối cùng GO/NO-GO và chấp nhận rủi ro dự án |

Hồ sơ bàn giao cần lưu:
- Mã run, batch, attempt và thời điểm.
- Snapshot/chốt nguồn.
- Mapping version trước/sau.
- Danh sách ngoại lệ và trạng thái.
- Khóa sai và khóa đúng.
- Báo cáo chênh lệch trước/sau R2.
- Bằng chứng reset/rollback hợp lệ.
- Kết quả kiểm tra BP-B bị từ chối.
- Giao dịch thu thử 20 triệu trong bản sao.
- Offline register OFF-09.
- Quyết định 22:45 hoặc quyết định GO của rehearsal sau.
- Người thực hiện, người kiểm tra và người phê duyệt.

Không dùng chữ ký kỹ thuật thay cho chữ ký tài chính/kho. Ban chỉ đạo quyết định ở cấp dự án dựa trên các xác nhận chuyên môn đã có.

## 18. Bộ tiêu chí chấp nhận và test case

### 18.1. Tiêu chí chấp nhận

| Mã | Tiêu chí | Ngưỡng/kết quả |
|---|---|---|
| AC-REC-01 | Source key và target BP của từng khoản mở | Chính xác 100%, không gộp/hoán đổi |
| AC-REC-02 | Số tiền từng khoản mở | Sai lệch bằng 0 trong CD-09 |
| AC-REC-03 | Số lượng từng record tồn kho | Sai lệch bằng 0 theo UOM và vị trí |
| AC-REC-04 | Due date của khoản có dữ liệu | Khớp nguồn; thiếu phải ghi chưa xác định |
| AC-REC-05 | Tổng AR/AP và tài khoản đối chiếu | Khớp, không double-load |
| AC-REC-06 | Trial balance | Tổng Nợ 350, tổng Có 350; các cấu phần đúng |
| AC-REC-07 | Rerun R2 | Một record cho mỗi source key; không duplicate |
| AC-REC-08 | Nhánh BP-B thiếu trường | Bị từ chối đúng; khoản phụ thuộc không gán sang BP khác |
| AC-REC-09 | Thu thử 20 triệu | AR-01 còn 60, AR-02 còn 50, bank 60 trong bản sao |
| AC-REC-10 | Cutover rollback window | Quyết định không muộn hơn 22:45 trong lần diễn tập đã nêu |
| AC-REC-11 | Rehearsal độc lập | R2 và giao dịch thử xong trước 22:35, đồng thời các điều kiện khác đạt |
| AC-REC-12 | OFF-09 | Nhập đúng một lần sau mở; không vào snapshot 20:00 |
| AC-REC-13 | Exception Register | Mọi ngoại lệ có owner, assignee, approver, hạn và bằng chứng |
| AC-REC-14 | Sign-off | Tài chính, kho, vận hành và ban chỉ đạo ký đúng phạm vi |

### 18.2. Test case

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| TC-REC-01 | Đối soát AR-01 và AR-02 theo BP | BP-A 80, BP-B 50; variance từng BP bằng 0 |
| TC-REC-02 | Đối soát tổng AR | Tổng 130, nhưng vẫn kiểm tra từng khoản |
| TC-REC-03 | Kiểm tra R1 hoán đổi BP | Phát hiện BP-A -30, BP-B +30; không cho GO |
| TC-REC-04 | Giữ log, reset/đảo R1 và chạy R2 | Một record mỗi source key, đúng BP, không nạp chồng |
| TC-REC-05 | AP-01 thiếu due date | 70 triệu được đối chiếu riêng; aging chưa xác định |
| TC-REC-06 | BP-B thiếu trường bắt buộc trong nhánh thử | BP-B bị từ chối, AR-02 chờ/blocked, không gán BP khác |
| TC-REC-07 | Thu 20 triệu cho AR-01 trong bản sao | AR-01 còn 60, BP-B 50, bank 60; không đổi ảnh chốt |
| TC-REC-08 | Đối soát ST-01 | 100 chiếc × 600.000 = 60 triệu đúng vị trí |
| TC-REC-09 | Đối soát FA-01 | Cost 120, accumulated depreciation 30, net 90; không ghi thêm net 90 |
| TC-REC-10 | Đối soát BK-01 | NH-01 bằng 40 tại cut-off |
| TC-REC-11 | Đối soát trial balance | Debit 350, credit 350 và các cấu phần đúng |
| TC-REC-12 | Quyết định lúc 22:45 | Hoãn và bắt đầu rollback; không chờ R2 23:10 |
| TC-REC-13 | Rehearsal độc lập | R2 đúng và test xong trước 22:35; chỉ GO khi đủ điều kiện |
| TC-REC-14 | Nhập OFF-09 | Nhập đúng một lần sau mở; không cộng vào snapshot 20:00 |
| TC-REC-15 | Kiểm tra exception register | Không có ngoại lệ trọng yếu không owner hoặc thiếu phê duyệt |
| TC-REC-16 | Kiểm tra sign-off | Chữ ký đúng vai trò và đúng phạm vi |

## 19. Bài tập thực hành: lập ngưỡng, exception register và quyết định

### Đề bài

Công ty CT09 dùng VND, giờ Việt Nam, chốt lúc 20:00 ngày 30/09/2026. Dữ liệu công nợ:

| Khóa nguồn | BP đúng | Loại | Giá trị (triệu VND) | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | AR | 80 | Khách A-09, due 25/09 |
| AR-02 | BP-B | AR | 50 | Khách B-09, due 12/10 |
| AP-01 | BP-C | AP | 70 | Chưa thanh toán, thiếu due date |

R1 đã hoán đổi AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn 130; BP-A thực tế 50, BP-B thực tế 80. Chênh lệch tính theo target trừ source.

Ở 22:10, R2 cần 40 phút và kiểm chứng thêm 20 phút, dự kiến xong 23:10. Hạn đưa hệ thống đã xác minh trở lại phục vụ là 00:00. Khôi phục cần 45 phút, xác minh 15 phút và dự phòng 15 phút. Mốc quyết định cuối là 22:45.

**Yêu cầu:**

1. Đặt ngưỡng cho khóa, số tiền, due date và tổng GL.
2. Tính variance R1 theo BP-A và BP-B.
3. Viết tối thiểu ba dòng exception register với severity, owner, action và điều kiện đóng.
4. Phân công người xác nhận AR/AP, mapping, GL và cutover.
5. Quyết định GO/NO-GO ở 22:45 và giải thích.
6. Xác định cách xử lý AP-01 thiếu due date.
7. Nêu cách xử lý thu thử 20 triệu và OFF-09 để không làm sai snapshot.

### Tự đối chiếu

**Ngưỡng:**
- Khóa nguồn → BP: không sai, không hoán đổi, không trùng.
- Số tiền từng khoản mở: variance bằng 0.
- Due date: khớp nguồn; thiếu ngày phải ghi chưa xác định, không tự tạo.
- Tổng GL: Nợ/Có bằng nhau và từng tài khoản/subledger khớp; tổng cân không thay thế đối soát từng BP.

**R1:**

| BP | Source | Target R1 | Variance |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |

Tổng variance bằng 0 nhưng cả hai đối tác sai. R1 là Critical và NO-GO.

**Exception Register tối thiểu:**
- EX-01: hoán đổi AR-01/AR-02; owner Data Steward + AR Lead; action giữ log, sửa crosswalk, reset/đảo hợp lệ và chạy R2; đóng khi từng BP/record/GL khớp và được ký.
- EX-02: AP-01 thiếu due date; owner AP Lead; action xác minh invoice/terms; đóng khi due date có bằng chứng hoặc aging exception được phê duyệt. Không tự phân loại tuổi nợ.
- EX-03: BP-B thiếu trường trong nhánh thử; owner BP Data Owner; action bổ sung trường, xác minh BP và retry AR-02; đóng khi BP-B hợp lệ, AR-02 đúng BP và không duplicate.

**Trách nhiệm:**
- AR/AP và GL: Trưởng tài chính/AR/AP Lead.
- Crosswalk BP: Data Owner/Steward.
- Batch/R1/R2: Migration Lead.
- Cutover, backup/restore và nhân sự trực: Trưởng vận hành/IT.
- Quyết định cuối: Ban chỉ đạo.

**Quyết định 22:45:**

\[
45+15+15=75\text{ phút}
\]

\[
00{:}00-75\text{ phút}=22{:}45
\]

R2 dự kiến được kiểm chứng lúc 23:10, muộn hơn mốc cuối. R1 chưa được chủ nghiệp vụ ký và không đạt ngưỡng khóa/tiền. Vì vậy phải NO-GO, hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ tới 23:10.

**AP-01:** giữ số tiền 70 triệu nếu BP-C, chứng từ và amount đã đối chiếu; aging vẫn chưa xác định do thiếu due date. Nếu due date bắt buộc cho payment workflow thì chặn phần nghiệp vụ liên quan cho đến khi xác minh.

**Thu thử 20 triệu:** chỉ trong bản sao sau R2; AR-01 còn 60, AR-02 còn 50, bank tăng từ 40 lên 60. Giao dịch thử không thay đổi ảnh chốt 20:00.

**OFF-09:** ghi vào offline register với thời điểm 21:55, owner và source key; sau khi mở hệ thống, nhập đúng một lần và đối soát; không cộng vào snapshot 20:00.

## 20. Checklist nghiệm thu ngưỡng, ngoại lệ và trách nhiệm

1. **Tiêu chí:** từng chiều đối soát có tiêu chí và cách đo rõ?
2. **Ngưỡng:** zero tolerance, tolerance có kiểm soát và trường hợp chưa xác định được phân biệt?
3. **Phê duyệt:** ngưỡng được duyệt trước khi xem kết quả và có version?
4. **Phạm vi:** kiểm tra theo record, đối tác, chứng từ, tài khoản, kho và pháp nhân?
5. **Tổng hợp:** không dùng tỷ lệ khớp tổng hoặc GL cân để che sai lệch từng record?
6. **Exception Register:** mỗi ngoại lệ có ID, expected/actual, variance, severity và bằng chứng?
7. **Ownership:** có owner, assignee, approver, hạn và người kiểm tra độc lập?
8. **Root cause:** xác định lỗi nguồn, mapping, dependency, kỹ thuật hay quy trình?
9. **Retest:** sau sửa có chạy lại đúng mẫu và regression liên quan?
10. **No duplicate:** rerun không tạo thêm khoản mở hoặc side effect?
11. **Accepted exception:** không vi phạm ngưỡng bắt buộc; có mitigation, hạn và phê duyệt?
12. **AR/AP:** đúng đối tác, chứng từ, số tiền, due date và trạng thái?
13. **GL:** tài khoản đối chiếu khớp subledger; không double-load số dư?
14. **Other balances:** tồn kho, tài sản và tiền gửi được xác nhận bởi owner tương ứng?
15. **Cutover:** có mốc quyết định cuối, đủ thời gian rollback và xác minh?
16. **Offline:** giao dịch phát sinh sau cut-off được ghi nhận riêng và nhập đúng một lần?
17. **Sign-off:** tài chính, kho, vận hành, data owner và ban chỉ đạo ký đúng phạm vi?
18. **Handover:** run/batch, exception, decision, log và bằng chứng được lưu ở nơi kiểm soát?
19. **Operations:** có người theo dõi sau mở hệ thống, tác vụ, giao diện, kết nối và số dư?

## Ghi nhớ

Ngưỡng chấp nhận phải được xác định theo từng loại dữ liệu và mức rủi ro; một tỷ lệ khớp cao hoặc bảng cân đối cân không chứng minh mọi khoản đã đúng. Trong CD-09, khóa đối tác, số lượng và tiền của từng khoản mở có ngưỡng sai lệch bằng 0. R1 vì thế phải NO-GO dù tổng AR vẫn là 130 triệu. Mỗi ngoại lệ cần có dữ kiện, severity, owner, assignee, approver, hạn, hành động và bằng chứng retest. AP-01 thiếu due date phải giữ tuổi nợ chưa xác định. Mốc 22:45 bảo vệ đủ 75 phút khôi phục; khi R2 không thể được xác minh trước mốc này, phải hoãn thay vì kéo dài cutover. Chỉ GO khi các ngưỡng trọng yếu đạt, ngoại lệ được xử lý đúng thẩm quyền, các chủ nghiệp vụ ký xác nhận và vận hành có khả năng phục hồi.
