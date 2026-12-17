# Quản lý RAID gồm rủi ro, giả định, vấn đề và phụ thuộc trong dự án ERP

## 1. RAID là gì và vì sao cần quản lý?

**RAID** là cách tổ chức bốn nhóm thông tin ảnh hưởng đến việc hoàn thành dự án:

- **R — Risks (Rủi ro):** Sự kiện *chưa xảy ra*, có khả năng xảy ra và có thể ảnh hưởng đến mục tiêu dự án.
- **A — Assumptions (Giả định):** Điều nhóm dự án đang tạm coi là đúng để lập kế hoạch, nhưng **chưa được xác nhận đầy đủ**.
- **I — Issues (Vấn đề):** Sự kiện hoặc sai lệch **đã xảy ra**, đang cần được xử lý.
- **D — Dependencies (Phụ thuộc):** Công việc, quyết định hoặc kết quả đầu ra phải có trước để công việc khác có thể tiến hành hay hoàn tất.

Trong triển khai **ERP_IMPLEMENTATION**, quản lý RAID là một hoạt động của **quản trị dự án**. Mục đích không chỉ là lập một bảng theo dõi mà còn là bảo đảm những việc có thể đe dọa tiến độ, chi phí, chất lượng, khả năng vận hành và tính sẵn sàng chuyển đổi hệ thống đều có người chịu trách nhiệm, hành động xử lý và thời hạn rõ ràng.

Triển khai ERP thường trải qua lựa chọn giải pháp, khảo sát quy trình và phân tích chênh lệch (fit-gap), thiết kế và cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi vận hành (cutover/go-live) và hỗ trợ sau triển khai (hypercare). Một điểm nghẽn ở bộ phận này có thể làm cả chuỗi công việc của bộ phận khác bị trễ. RAID giúp biến các tín hiệu rời rạc thành thông tin đủ rõ để nhóm dự án ra quyết định.

**Ví dụ:** Kế hoạch kiểm thử quy trình từ đơn bán hàng đến thu tiền cần dữ liệu khách hàng sạch, cấu hình giá/thuế đúng và tích hợp đơn hàng ổn định. Dữ liệu khách hàng có nguy cơ trùng mã là **rủi ro**; nhận định rằng hệ thống cũ có thể xuất đủ trường dữ liệu là **giả định**; API đang tạo đơn hàng trùng là **vấn đề**; và lịch kiểm thử phụ thuộc vào việc làm sạch dữ liệu, sửa API là **phụ thuộc**. Bốn mục liên quan nhau nhưng không thể thay thế cho nhau.

## 2. Phân biệt bốn loại RAID

| Loại | Câu hỏi cần trả lời | Dấu hiệu nhận diện | Hướng xử lý chính |
| --- | --- | --- | --- |
| **Risk** | *Điều gì có thể xảy ra?* | Chưa chắc xảy ra; có xác suất và hậu quả | Ngăn ngừa, giảm tác động, chuyển giao hoặc chấp nhận có kiểm soát; chuẩn bị phương án dự phòng |
| **Assumption** | *Chúng ta đang tin điều gì là đúng?* | Được dùng làm cơ sở cho kế hoạch nhưng chưa đủ bằng chứng | Kiểm chứng với người có thẩm quyền, ghi kết quả và ngày hết hiệu lực |
| **Issue** | *Điều gì đang xảy ra hoặc đã xảy ra?* | Có lỗi, chênh lệch, quyết định chưa được giải quyết hoặc trở ngại thực tế | Khoanh vùng ảnh hưởng, khắc phục, kiểm tra lại và xác nhận đóng |
| **Dependency** | *Việc nào đang chờ việc nào?* | Có đầu ra/điều kiện tiên quyết và mốc bàn giao | Xác định bên giao/bên nhận, cam kết thời điểm, theo dõi điểm nghẽn và phương án sắp lịch |

Chú ý ba ranh giới dễ nhầm:

1. **Rủi ro khác vấn đề ở thời điểm:** “Có thể không nhận được tài liệu mapping đúng hạn” là rủi ro. “Đã quá hạn mà tài liệu mapping chưa được bàn giao” là vấn đề. Khi rủi ro hiện thực hóa, liên kết mục rủi ro với issue mới, cập nhật trạng thái và hành động; không âm thầm xóa lịch sử rủi ro.
2. **Giả định khác cam kết:** “Nhà cung cấp sẽ có chuyên gia tích hợp trong tuần tới” chỉ là giả định nếu chưa có xác nhận về nhân sự và lịch. Khi có chứng cứ, chuyển thành điều kiện kế hoạch đã được xác nhận; nếu không đúng, đánh giá tác động và mở risk/issue cần thiết.
3. **Phụ thuộc không tự động là rủi ro:** “UAT chỉ bắt đầu sau khi môi trường kiểm thử sẵn sàng” là một quan hệ phụ thuộc bình thường. Nếu môi trường có nguy cơ bàn giao trễ, thêm mục risk và liên kết với dependency tương ứng.

## 3. RAID trong vòng đời triển khai ERP

RAID cần xuất hiện từ giai đoạn lập kế hoạch đến sau go-live, nhưng trọng tâm thay đổi theo từng giai đoạn:

| Giai đoạn | Cần nhận diện và kiểm soát | Ví dụ cụ thể |
| --- | --- | --- |
| Lựa chọn giải pháp và khởi động | Giả định về phạm vi, ngân sách, nguồn lực, khả năng đáp ứng của giải pháp | Chưa xác nhận hệ thống có thể xử lý một quy tắc tính giá đặc thù |
| Khảo sát hiện trạng và fit-gap | Rủi ro về yêu cầu bỏ sót, quyết định thiết kế chậm, phụ thuộc phê duyệt | Quy trình phê duyệt mua hàng chưa thống nhất giữa các đơn vị |
| Thiết kế, cấu hình, tích hợp | Issue kỹ thuật, phụ thuộc giữa hệ thống, cấu hình và phân quyền | API đồng bộ hàng tồn trả kết quả sai khi retry |
| Di chuyển và đối soát dữ liệu | Giả định chất lượng nguồn, rủi ro mapping, sai lệch đối soát | Tổng số dư phải thu theo khách hàng không khớp sổ cái |
| SIT/UAT và nghiệm thu | Issue theo kịch bản nghiệp vụ, rủi ro không đạt tiêu chí hoàn thành | Chuỗi bán hàng – kho – hóa đơn – thu tiền không chạy hết được |
| Cutover/go-live | Phụ thuộc theo giờ, quyết định go/no-go, kế hoạch dự phòng | Chưa ký đối soát số dư đầu kỳ trước mốc mở giao dịch |
| Hypercare và bàn giao vận hành | Issue tồn đọng, chủ sở hữu vận hành, chuyển giao tri thức | Bộ phận hỗ trợ chưa được bàn giao quy trình xử lý lỗi tích hợp |

Không nên đợi cuộc họp định kỳ mới ghi nhận một rủi ro hoặc issue quan trọng. Mỗi khi phát hiện, người phát hiện thông báo cho đầu mối quản lý RAID và chủ sở hữu liên quan để tạo bản ghi, đánh giá ảnh hưởng, rồi đưa vào chu kỳ theo dõi phù hợp.

## 4. Thiết kế một sổ đăng ký RAID có thể hành động

Có thể dùng bảng tính, công cụ quản lý dự án hoặc ticket system, miễn là có **một nguồn dữ liệu chính thức**, lịch sử thay đổi và các liên kết đến tài liệu chứng minh.

### 4.1. Trường thông tin tối thiểu

| Nhóm trường | Nội dung phải ghi |
| --- | --- |
| Định danh | Mã duy nhất (R-001, A-001, I-001, D-001), loại RAID, tiêu đề ngắn, ngày tạo |
| Bối cảnh | Giai đoạn, quy trình/module, mô tả thực tế, nguyên nhân hoặc điều kiện liên quan |
| Hệ quả | Ảnh hưởng đến nghiệp vụ, dữ liệu, tích hợp, bảo mật/phân quyền, tiến độ, chi phí hoặc tiêu chí nghiệm thu |
| Trách nhiệm | **Owner** chịu trách nhiệm kết quả; người thực thi có thể khác owner; bên phải phê duyệt nếu cần |
| Xử lý | Hành động cụ thể, đầu ra mong đợi, người thực hiện và hạn hoàn thành |
| Trạng thái | Trạng thái hiện tại, thời điểm cập nhật cuối, lý do thay đổi |
| Liên kết và chứng cứ | ID liên quan, yêu cầu/fit-gap, thay đổi phạm vi, biên bản quyết định, test case, log kiểm thử, kết quả đối soát |

Mỗi loại có các trường riêng:

- **Risk:** xác suất, mức tác động, mức ưu tiên trước/sau xử lý; dấu hiệu cảnh báo (trigger), biện pháp phòng ngừa, phương án dự phòng.
- **Assumption:** căn cứ đang sử dụng, cách kiểm chứng, người xác nhận, hạn xác nhận, điều xảy ra nếu giả định sai.
- **Issue:** thời điểm phát hiện, mức độ nghiêm trọng, ảnh hưởng đang có, cách khắc phục hoặc biện pháp tạm thời, bằng chứng kiểm thử lại, người chấp nhận đóng.
- **Dependency:** công việc **tiền nhiệm** và **kế nhiệm**, bên giao/bên nhận, điều kiện hoàn thành có thể kiểm chứng, hạn bàn giao, độ trễ/ảnh hưởng đường găng.

Một bản ghi kém: “Dữ liệu có vấn đề, IT xử lý sớm”.

Một bản ghi tốt: “R-014: Dữ liệu khách hàng có thể trùng mã số thuế, khiến chuyển đổi công nợ sai khách hàng; owner: Trưởng nhóm dữ liệu; trước G-6 phải chạy báo cáo trùng, xác nhận quy tắc hợp nhất với Kế toán và chạy thử chuyển đổi; bằng chứng: biên bản xác nhận mapping và báo cáo đối soát”. Trong ví dụ này, **G** là thời điểm go-live dự kiến; **G-6** nghĩa là sáu tuần trước go-live.

### 4.2. Trạng thái nên dùng

| Loại | Trạng thái gợi ý | Điều kiện đóng |
| --- | --- | --- |
| Risk | Open → Mitigating → Monitoring → Closed | Rủi ro hết hiệu lực, đã được xử lý đến mức chấp nhận, hoặc được cấp có thẩm quyền chấp nhận rõ ràng |
| Assumption | Pending validation → Validated / Invalidated / Expired | Có bằng chứng xác nhận; nếu sai/hết hiệu lực, đã đánh giá các hệ quả phát sinh |
| Issue | Open → In progress → Ready for verification → Resolved → Closed | Có bằng chứng sửa xong và người nghiệp vụ/kỹ thuật có thẩm quyền xác nhận |
| Dependency | Planned → Committed → Delivered / Blocked → Closed | Đầu ra đã được bên nhận kiểm tra và chấp thuận; kế hoạch công việc sau đã được cập nhật |

Tên trạng thái có thể tùy theo công cụ, nhưng phải có quy tắc chuyển trạng thái rõ ràng. **“Đã gửi email”, “đã báo vendor” hoặc “đang theo dõi” không phải bằng chứng rằng vấn đề đã được giải quyết.**

## 5. Phân tích và ưu tiên rủi ro (R)

Một risk statement nên có dạng: **“Do [nguyên nhân], có thể xảy ra [sự kiện chưa chắc chắn], dẫn đến [hậu quả cụ thể].”**

Ví dụ: “Do dữ liệu khách hàng của hệ thống cũ thiếu quy tắc kiểm tra trùng, có thể phát sinh nhiều bản ghi cho cùng một khách hàng khi chuyển đổi, dẫn đến sai công nợ đầu kỳ và chậm nghiệm thu dữ liệu”.

### 5.1. Chấm điểm xác suất và tác động

Một mô hình đơn giản là **Điểm rủi ro = Xác suất × Tác động**, với mỗi chiều từ 1 đến 5:

| Điểm | Xác suất (định tính) | Tác động đến dự án ERP |
| --- | --- | --- |
| 1 | Rất thấp | Ảnh hưởng nhỏ, xử lý trong nhóm, không tác động mốc chính |
| 2 | Thấp | Làm lại ít, có dư địa hấp thụ |
| 3 | Trung bình | Có thể ảnh hưởng một hạng mục hoặc lịch của một bộ phận |
| 4 | Cao | Có thể ảnh hưởng quy trình liên phòng ban, dữ liệu trọng yếu hoặc mốc nghiệm thu |
| 5 | Rất cao | Có thể chặn go-live, gây sai lệch tài chính đáng kể, vi phạm yêu cầu bảo mật hoặc làm gián đoạn vận hành nghiêm trọng |

**Ngưỡng ví dụ do dự án tự quy ước:** 1–4 thấp, 5–9 trung bình, 10–16 cao, 17–25 rất cao. Đây là cách sắp thứ tự ưu tiên, **không phải tiêu chuẩn chung cho mọi dự án**. Cần thống nhất định nghĩa xác suất và tác động ngay từ đầu; một risk có tác động rất lớn vẫn cần xem xét riêng dù điểm tích nhỏ.

Giả sử R-014 được đánh giá xác suất **4**, tác động **4**, điểm ban đầu **16 (cao)**. Sau khi áp dụng kiểm tra trùng, xác nhận mapping và chuyển đổi thử, nhóm dự án có thể đánh giá lại xác suất **2**, tác động **3**, điểm còn lại **6 (trung bình)**. Điểm sau xử lý chỉ được cập nhật khi có chứng cứ về hiệu quả biện pháp; việc ghi một kế hoạch xử lý chưa làm rủi ro tự giảm.

### 5.2. Chọn phản ứng phù hợp

- **Tránh:** Thay đổi giải pháp/phạm vi/cách thực hiện để loại bỏ nguồn rủi ro.
- **Giảm thiểu:** Dùng thử chuyển đổi dữ liệu, kiểm tra phân quyền, kiểm thử tích hợp và đối soát trước nghiệm thu.
- **Chuyển giao/chia sẻ:** Giao một phần trách nhiệm thực hiện hoặc hậu quả theo thỏa thuận với đối tác; **owner nội bộ vẫn phải theo dõi**.
- **Chấp nhận:** Có phê duyệt, nêu rõ mức rủi ro còn lại, người chịu trách nhiệm và phương án ứng phó nếu xảy ra.

Với risk có thể ảnh hưởng cutover, cần ghi rõ **trigger** (ví dụ: tỷ lệ đối soát không đạt ngưỡng đã phê duyệt tại buổi diễn tập) và **contingency** (ví dụ: dừng chuyển đổi, khôi phục trạng thái theo phương án rollback đã kiểm chứng, trình hội đồng go/no-go quyết định).

## 6. Quản lý giả định (A)

Giả định là một công cụ tạm thời để lập kế hoạch khi thông tin chưa hoàn chỉnh; không nên để giả định tồn tại vô hạn. Mỗi giả định cần có:

1. **Phát biểu có thể kiểm chứng:** “Hệ thống cũ có thể xuất đầy đủ mã khách hàng, mã công ty, mã tiền tệ và số dư công nợ theo thời điểm chốt”.
2. **Lý do đang sử dụng:** Kế hoạch chuyển đổi số dư đang dựa trên khả năng xuất các trường trên.
3. **Người xác nhận và thời hạn:** Owner hệ thống cũ phối hợp Kế toán xác nhận trước mốc chuẩn bị mapping.
4. **Cách xác nhận:** Chạy trích xuất mẫu, đối chiếu số bản ghi, trường bắt buộc, tổng tiền theo khách hàng và sổ cái.
5. **Hệ quả nếu sai:** Cần bổ sung cách trích xuất, điều chỉnh mapping, ước lượng lại khối lượng làm sạch dữ liệu và mốc cutover.

Giả định đã được xác nhận phải kèm **bằng chứng**, không chỉ một bình luận “OK”. Nếu không được xác nhận đúng hạn, chủ sở hữu đánh giá có cần tạo risk/issue hay sửa baseline tiến độ, rồi cập nhật các phụ thuộc chịu ảnh hưởng.

## 7. Quản lý vấn đề (I)

Issue là sự thật cần xử lý **ở hiện tại**. Ví dụ: trong kiểm thử tích hợp (SIT), API đồng bộ đơn hàng tạo hai bản ghi khi hệ thống gọi lại sau timeout. Đây không còn là “nguy cơ lỗi API”; đó là lỗi đã tái hiện.

Một quy trình xử lý issue đầy đủ:

1. **Ghi nhận và khoanh vùng:** Nêu môi trường, phiên bản, bước tái hiện, dữ liệu mẫu, log, quy trình nghiệp vụ bị ảnh hưởng và thời điểm phát hiện.
2. **Phân loại mức độ:** Xác định lỗi có chặn các kịch bản nghiệp vụ trọng yếu, ảnh hưởng bảo mật/tài chính, hay có biện pháp tạm thời an toàn.
3. **Giao trách nhiệm:** Chỉ định owner quyết định xử lý, người sửa, người kiểm thử và hạn cần hoàn tất.
4. **Khắc phục và giảm thiệt hại:** Với lỗi tạo đơn trùng, xem xét cơ chế idempotency, khóa giao dịch và xử lý retry; việc tạm ngừng retry có thể chỉ phù hợp trong SIT, phải đánh giá trước khi dùng trong sản xuất.
5. **Kiểm tra hồi quy:** Tái hiện trường hợp lỗi trước đó; thử cả trường hợp bình thường, timeout, retry và kiểm tra không tạo bản ghi trùng hoặc mất giao dịch.
6. **Đóng có xác nhận:** Đính kèm kết quả SIT/UAT và phê duyệt của người có trách nhiệm; ghi lại issue tồn đọng nếu được chấp thuận mang sang giai đoạn tiếp theo.

**Mức độ nghiêm trọng khác điểm rủi ro.** Ví dụ dự án có thể quy định issue **Critical** khi chặn luồng nghiệp vụ lõi hoặc làm sai dữ liệu tài chính, **High** khi chức năng quan trọng có thể thực hiện với giải pháp tạm thời được chấp thuận, **Medium/Low** khi phạm vi ảnh hưởng nhỏ hơn. Phải xác lập tiêu chí cụ thể với nghiệp vụ và PMO, không chỉ dựa vào số người báo lỗi.

## 8. Quản lý phụ thuộc (D)

Phụ thuộc biến những mốc “ai làm trước, ai nhận sau” thành cam kết kiểm soát được. Trong ERP, phụ thuộc thường vượt qua ranh giới giữa đơn vị triển khai, đội ứng dụng, đội dữ liệu và các phòng ban nghiệp vụ:

- Cấu hình sổ cái và quy tắc hạch toán trước khi kiểm thử luồng mua hàng – công nợ – thanh toán.
- Làm sạch và mapping dữ liệu trước khi chạy thử chuyển đổi, rồi mới đối soát và ký nghiệm thu dữ liệu.
- Hoàn thành vai trò và ma trận phân quyền trước khi kiểm thử theo từng nhóm người dùng.
- Tích hợp hệ thống bán hàng/kho/ngân hàng đủ ổn định trước khi chạy UAT xuyên suốt.
- Đào tạo người dùng, phê duyệt SOP, kiểm chứng khôi phục và xác nhận số dư trước khi chuyển sang vận hành chính thức.

Mỗi dependency cần ghi **đầu ra phải giao** (không chỉ “xong việc”), **tiêu chí chấp nhận**, bên **cung cấp** và **nhận** đầu ra, ngày cam kết và hệ quả nếu trễ. Ví dụ “bàn giao file mapping đã được trưởng nghiệp vụ ký xác nhận, đủ các trường bắt buộc và đã qua một lần chạy thử” rõ ràng hơn “đội dữ liệu hoàn thành mapping”.

Khi một dependency bị chặn, PM cần kiểm tra **đường găng**: liệu công việc sau có thể chạy song song bằng dữ liệu thử, đổi thứ tự, chia nhỏ phạm vi, hay bắt buộc điều chỉnh mốc? Phải nêu rõ giả định và hệ quả của phương án thay thế. Không mặc định tăng nhân sự sẽ khôi phục được thời gian khi công việc có thứ tự bắt buộc.

## 9. Ví dụ xuyên suốt: quản lý RAID trước khi go-live

**Bối cảnh minh họa:** Một doanh nghiệp phân phối triển khai ERP cho bán hàng, kho và kế toán. Các bộ phận phải nghiệm thu quy trình **đặt hàng → xuất kho → xuất hóa đơn → ghi nhận công nợ → thu tiền**. G là tuần go-live dự kiến; các mốc G-8, G-6, G-4, G-3 lần lượt là tám, sáu, bốn và ba tuần trước G. Đây là dữ liệu ví dụ để học cách quản trị, không phải lịch bắt buộc của mọi dự án.

| ID / loại | Bản ghi cụ thể | Owner và hành động kế tiếp | Hạn / trạng thái |
| --- | --- | --- | --- |
| **A-009 / Giả định** | Hệ thống cũ có thể xuất đủ số dư công nợ và khóa định danh để chuyển đổi | Chủ hệ thống cũ và Kế toán trích xuất mẫu, đối chiếu tổng và xác nhận đủ trường | **G-8 / Pending validation** |
| **R-014 / Rủi ro** | Khách hàng trùng mã định danh có thể làm sai công nợ và chậm nghiệm thu; xác suất 4, tác động 4, điểm 16 | Trưởng nhóm dữ liệu chạy phát hiện trùng, xác nhận quy tắc hợp nhất với Kế toán, chạy thử và đối soát | **G-6 / Mitigating** |
| **I-021 / Vấn đề** | Khi SIT gặp timeout rồi retry, API tạo đơn hàng trùng; chặn kiểm thử luồng bán hàng | Trưởng nhóm tích hợp sửa xử lý retry, tái kiểm thử, cung cấp log và kết quả hồi quy | **G-4 / In progress, Critical** |
| **D-011 / Phụ thuộc** | UAT bán hàng – thu tiền tại G-3 cần dữ liệu đã làm sạch và API đơn hàng được xác nhận đạt | Trưởng UAT nhận đầu ra đã ký xác nhận từ nhóm dữ liệu và tích hợp; cập nhật lịch test khi bị chặn | **G-3 / Blocked** |

Trong buổi rà soát ở G-5, I-021 chưa được khắc phục nên D-011 vẫn bị chặn. PM ghi rõ UAT nào không thể chạy, dự báo ảnh hưởng đến mốc G-3 và trình phương án tăng thời gian sửa/kiểm thử hoặc đổi lịch với trưởng nghiệp vụ. R-014 vẫn được theo dõi theo mức rủi ro còn lại; A-009 chỉ được chuyển **Validated** khi có hồ sơ trích xuất và đối soát được Kế toán xác nhận.

Đến G-4, nếu đội tích hợp sửa xong nhưng chưa có kết quả kiểm thử hồi quy, **I-021 chưa thể đóng** và **D-011 chưa thể xem là hoàn tất**. Ngược lại, nếu kiểm thử đạt và bên nhận chấp thuận đầu ra, cập nhật I-021 thành Closed, ghi bằng chứng, mở chặn D-011 và xác nhận lại kế hoạch UAT. Nếu một giả định sai dẫn đến phát sinh lỗi thực tế, tạo hoặc liên kết issue tương ứng để không mất dấu nguyên nhân.

### Sơ đồ liên hệ

~~~mermaid
flowchart LR
    A["A-009: Khả năng trích xuất dữ liệu"] --> V{"Đã kiểm chứng?"}
    V -->|Chưa hoặc không đạt| R["Đánh giá/cập nhật rủi ro dữ liệu"]
    V -->|Đạt| M["Mapping và đối soát dữ liệu"]
    R --> M
    M --> D["D-011: Điều kiện bắt đầu UAT"]
    I["I-021: API tạo đơn trùng"] --> T["Sửa lỗi và kiểm thử hồi quy"]
    T --> D
    D --> U["UAT luồng bán hàng - thu tiền"]
~~~

Sơ đồ thể hiện quan hệ thông tin giữa các mục RAID và đầu ra dự án, không ngụ ý rằng chỉ cần tạo mục trong sổ là công việc kỹ thuật đã hoàn tất.

## 10. Nhịp quản trị, trách nhiệm và cơ chế leo thang

**Ai phát hiện thì báo; ai sở hữu thì chịu trách nhiệm đưa đến kết quả.** Không nên mặc định PM là owner của toàn bộ RAID. PM/PMO chịu trách nhiệm duy trì nhịp rà soát và tính minh bạch, còn người hiểu quy trình hoặc hệ thống phải sở hữu xử lý chuyên môn.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| PM / PMO | Duy trì sổ RAID, đôn đốc hạn, kiểm tra liên kết với kế hoạch, ghi quyết định và đề xuất leo thang |
| Trưởng nghiệp vụ / Process owner | Đánh giá tác động nghiệp vụ, xác nhận yêu cầu, dữ liệu, UAT và khả năng chấp nhận sai lệch |
| Trưởng kỹ thuật / Tích hợp / Bảo mật | Phân tích và sửa issue hệ thống, quản lý phụ thuộc kỹ thuật, cung cấp log và bằng chứng kiểm thử |
| Trưởng dữ liệu / Kế toán đối soát | Chịu trách nhiệm chất lượng mapping, số dư, đối soát, sai lệch dữ liệu và chứng cứ xác nhận |
| Đối tác triển khai / Vendor | Thực hiện các đầu việc theo cam kết, phản hồi kỹ thuật và cung cấp đầu ra để owner nội bộ kiểm tra |
| Sponsor / Ban chỉ đạo | Quyết định khi cần thay đổi phạm vi, nguồn lực, mốc lớn, chấp nhận rủi ro cao hoặc go/no-go |

Nhịp rà soát tham khảo:

- **Ngay khi phát hiện:** ghi issue chặn quy trình trọng yếu hoặc rủi ro đe dọa go-live; báo đúng owner và cấp cần quyết định.
- **Hằng tuần trong triển khai:** rà các mục mới, mục quá hạn, biến động mức ưu tiên, bằng chứng đã nhận và tác động đến mốc công việc.
- **Hằng ngày trong cutover và giai đoạn ổn định đầu tiên:** rà blocker, công việc phụ thuộc theo giờ/ngày, lỗi nghiêm trọng, công việc khôi phục và người trực.
- **Theo nhịp Ban chỉ đạo:** tổng hợp các mục vượt thẩm quyền nhóm, quyết định cần phê duyệt và những thay đổi baseline; không đợi buổi họp nếu ngưỡng leo thang đã bị vượt.

**Ngưỡng leo thang gợi ý** cần được thống nhất trong kế hoạch quản trị: risk mức rất cao; issue chặn nghiệp vụ cốt lõi hoặc gây sai số dư; dependency nằm trên đường găng bị trễ; giả định trọng yếu không được xác nhận trước ngày phải chốt quyết định; hoặc hành động quá hạn làm thay đổi tiêu chí go-live. Khi leo thang, gửi **bối cảnh → ảnh hưởng định lượng/định tính → các phương án → đề xuất → thời điểm cần quyết định → người ra quyết định**, sau đó ghi quyết định vào decision log và liên kết lại RAID.

RAID là **bảng kiểm soát và điều phối**, không thay thế lịch triển khai, change request, defect tracker hay decision log. Ví dụ một lỗi API có thể có ticket kỹ thuật chi tiết; sổ RAID chỉ cần link tới ticket, thể hiện ảnh hưởng đến UAT, owner, mốc và quyết định xử lý.

## 11. Kết nối RAID với quyết định go-live và hypercare

Ở các mốc kiểm soát quan trọng, nhóm dự án nên chuyển từ câu hỏi “còn bao nhiêu mục mở?” sang “**những điều kiện để vận hành an toàn đã đạt hay chưa?**”. Có thể lập bảng điều kiện go/no-go kèm bằng chứng:

| Điều kiện cần xem | Cách đối chiếu với RAID và bằng chứng |
| --- | --- |
| Luồng nghiệp vụ thiết yếu | Không còn issue chặn end-to-end UAT chưa được xử lý hoặc chấp nhận theo đúng thẩm quyền; có biên bản UAT |
| Dữ liệu đầu kỳ | Rủi ro sai lệch đã được kiểm soát; số dư và số lượng bản ghi được đối soát theo tiêu chí đã thống nhất và người chịu trách nhiệm ký xác nhận |
| Tích hợp và phân quyền | Đã xác nhận kết quả kiểm thử giao diện, retry, bảo mật và vai trò người dùng; có phương án giám sát lỗi |
| Điều kiện cutover | Những dependency phải hoàn tất trước mốc đã được bên nhận kiểm tra; có lịch từng bước, owner, tiêu chí dừng/tiếp tục và phương án khôi phục |
| Hỗ trợ vận hành | Issue còn tồn đọng được phân loại, có người nhận xử lý trong hypercare, cơ chế hỗ trợ, thời hạn và hướng dẫn vận hành |

Đôi khi Ban chỉ đạo quyết định go-live dù còn issue hoặc risk. Khi đó cần ghi rõ **điều kiện chấp nhận, mức ảnh hưởng, biện pháp kiểm soát tạm thời, owner và hạn xử lý**. Không xem một mục “được chấp nhận” là đồng nghĩa “đã biến mất”.

Khi kết thúc hypercare, chuyển các issue/risk còn mở sang đầu mối vận hành chính thức, cùng lịch sử xử lý, hướng dẫn khắc phục, SLA/ưu tiên phù hợp và người tiếp nhận. Chỉ đóng các mục đã đủ tiêu chí, tránh đóng hàng loạt để làm đẹp báo cáo dự án.

## 12. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gộp mọi chuyện vào “risk” | Không phân biệt việc đang xảy ra với việc chỉ có khả năng xảy ra | Dùng câu hỏi phân loại ở mục 2; liên kết các mục khi sự kiện chuyển trạng thái |
| Chỉ ghi tiêu đề, không ghi owner/hạn | Bảng RAID trở thành danh sách tồn đọng | Ghi rõ người chịu trách nhiệm kết quả, hành động, đầu ra và hạn |
| Đánh giá tất cả rủi ro là “cao” | Không có thứ tự ưu tiên đáng tin cậy | Dùng tiêu chí chung, tách mức trước và sau giảm thiểu, nêu bằng chứng |
| Coi giả định là dữ kiện chắc chắn | Lập kế hoạch trên cơ sở thiếu xác minh | Quy định hạn xác nhận và hậu quả nếu sai |
| Quên bên nhận của dependency | Bàn giao “đã xong” nhưng UAT hoặc đối soát vẫn không thể bắt đầu | Quy định điều kiện chấp nhận và xác nhận hai chiều |
| Đóng issue khi vendor báo đã sửa | Lỗi tái phát ở SIT/UAT hoặc sản xuất | Bắt buộc kiểm thử lại và có người chấp nhận đóng |
| Quá nhiều mục nhỏ không cần quyết định dự án | Mất dấu blocker thật sự | Theo dõi lỗi tác nghiệp chi tiết trong hệ thống chuyên trách; đưa vào RAID các mục ảnh hưởng mục tiêu, mốc hoặc quyết định |
| Không kết nối RAID với go/no-go | Quyết định chuyển hệ thống thiếu căn cứ | Tổng hợp các mục còn mở theo tác động đến tiêu chí go-live và người phê duyệt |

## 13. Checklist áp dụng cho một cuộc họp RAID

Trước khi kết thúc buổi rà soát, PM và các owner phải trả lời được:

1. Có rủi ro mới, giả định mới cần kiểm chứng, issue phát sinh hoặc dependency thay đổi không?
2. Mỗi mục ưu tiên cao có **một owner rõ ràng**, hành động kế tiếp, hạn và tiêu chí hoàn tất chưa?
3. Có mục nào đã quá hạn, tăng mức nghiêm trọng hoặc ảnh hưởng mốc kiểm thử, đối soát, nghiệm thu hay go-live không?
4. Có bằng chứng mới cho phép điều chỉnh mức rủi ro, xác nhận giả định, đóng issue hoặc nhận bàn giao dependency không?
5. Các mục liên quan đã được nối với kế hoạch, ticket, biên bản nghiệm thu và decision log chưa?
6. Quyết định nào vượt thẩm quyền nhóm dự án, phải trình ai và **muộn nhất khi nào**?

**Kết quả mong đợi:** Một sổ RAID tốt cho thấy rõ điều gì **có thể xảy ra**, điều gì **đang được giả định**, điều gì **đã xảy ra** và điều gì **đang chờ điều kiện khác**; đồng thời làm rõ trách nhiệm, hạn xử lý, bằng chứng và tác động đến các quyết định triển khai ERP. Nhờ vậy, các nhóm nghiệp vụ, dữ liệu, tích hợp và vận hành có thể phối hợp trước khi vướng mắc nhỏ trở thành trở ngại cho nghiệm thu hoặc chuyển đổi hệ thống.
