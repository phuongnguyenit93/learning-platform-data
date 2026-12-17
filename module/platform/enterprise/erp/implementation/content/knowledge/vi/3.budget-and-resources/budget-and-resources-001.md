# Business case và so sánh lợi ích với tổng chi phí sở hữu

> **Chương:** Ngân sách và nguồn lực  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành. Dự án bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **business case** của dự án ERP: nhu cầu kinh doanh, phương án đầu tư, giả định, lợi ích, chi phí, rủi ro và điều kiện ra quyết định.
2. Lập **tổng chi phí sở hữu** (Total Cost of Ownership — **TCO**) xuyên suốt lựa chọn giải pháp, triển khai, vận hành, nâng cấp và kết thúc sử dụng.
3. Lượng hóa các lợi ích có thể chứng minh, phân biệt lợi ích **có thể quy đổi thành dòng tiền** với lợi ích năng lực/quản trị chưa quy đổi.
4. So sánh lợi ích với TCO bằng dòng tiền theo năm, **NPV**, tỷ số lợi ích/chi phí, ROI đơn giản và thời gian hoàn vốn.
5. Phân tích độ nhạy, phân công chủ sở hữu lợi ích và thiết lập cơ chế theo dõi giá trị thực hiện sau go-live.

## 2. Business case ERP trả lời câu hỏi gì?

**Business case** là hồ sơ lập luận để một tổ chức quyết định **có nên triển khai ERP, triển khai phương án nào, trong phạm vi và thời điểm nào, với nguồn lực nào**. Đây là hồ sơ ra quyết định có thể kiểm chứng, cần được cập nhật khi giả định hoặc phạm vi thay đổi; không đơn thuần là báo giá phần mềm hay lời hứa tăng năng suất.

Một business case đủ dùng thường trả lời:

| Câu hỏi | Nội dung cần có | Bằng chứng/chủ thể xác nhận |
|---|---|---|
| **Vì sao thay đổi?** | Vấn đề hiện tại, rủi ro, chi phí duy trì và mục tiêu kinh doanh | KPI AS-IS, báo cáo vận hành, chủ quy trình |
| **Đang so sánh phương án nào?** | Duy trì hiện trạng, cải tiến quy trình/công cụ hiện có, ERP theo giai đoạn, các phương án sản phẩm hoặc mô hình vận hành | Khảo sát thị trường, fit-gap, phương án kiến trúc |
| **Phạm vi nào được cam kết?** | Quy trình, phân hệ, đơn vị, địa điểm, nhóm người dùng, dữ liệu, tích hợp, kỳ triển khai | Scope baseline và danh sách ngoài phạm vi |
| **Chi ra bao nhiêu và vào lúc nào?** | Chi phí một lần, chi phí định kỳ, nội lực, hạ tầng, dữ liệu, kiểm thử, cutover, hỗ trợ | Dự toán có chủ sở hữu, báo giá và lịch chi |
| **Nhận được lợi ích gì, từ khi nào?** | KPI trước–sau, công thức lợi ích, độ trễ hiện thực hóa, người chịu trách nhiệm | Baseline, giả định được kiểm chứng, kế hoạch benefit realization |
| **Các rủi ro chính là gì?** | Đội chi phí, chậm tiến độ, không đạt tỷ lệ sử dụng, dữ liệu kém, vận hành song song kéo dài | Risk register, phương án kịch bản |
| **Tiêu chí quyết định là gì?** | NPV, giới hạn ngân sách, mức rủi ro chấp nhận, điều kiện triển khai và nghiệm thu | Ban tài trợ/ban chỉ đạo phê duyệt |

**Business case, ngân sách và TCO không phải một khái niệm**:

- **Business case:** đánh giá giá trị ròng và tính hợp lý của phương án, kể cả lợi ích, rủi ro và lựa chọn thay thế.
- **TCO:** toàn bộ chi phí kinh tế thuộc phạm vi sở hữu/vận hành giải pháp trong một **kỳ đánh giá xác định**.
- **Ngân sách dự án:** hạn mức chi được phê duyệt theo kỳ, hạng mục, nguồn vốn và đơn vị chịu trách nhiệm. Ngân sách triển khai thường chỉ là **một phần của TCO**.

Ví dụ, nhà cung cấp báo phí triển khai 3 tỷ đồng không có nghĩa TCO là 3 tỷ. Dự án có thể còn cần nhân sự nội bộ, làm sạch dữ liệu, tích hợp, vận hành thuê bao, nâng cấp, đào tạo người dùng mới và xử lý hệ thống cũ.

## 3. Đặt đường cơ sở và phạm vi trước khi tính tiền

Tính toán giá trị chỉ đáng tin nếu các phương án cùng dựa trên điều kiện so sánh nhất quán. Trước khi lập bảng chi phí/lợi ích, cần khóa các **giả định mô hình**:

| Nội dung | Câu hỏi cần chốt |
|---|---|
| **Phạm vi đầu ra** | Go-live gồm quy trình/phân hệ/đơn vị/địa điểm/vai trò nào? Những hạng mục nào hoãn hoặc loại trừ? |
| **Phương án so sánh** | Nếu không triển khai ERP mới, tổ chức vẫn phải trả những chi phí và chịu những rủi ro gì? |
| **Kỳ tính toán** | So sánh 3, 5, 7 năm hay kỳ phù hợp vòng đời hợp đồng? Có tính chi phí kết thúc sử dụng không? |
| **Mốc thời gian** | Năm đầu tư, mốc go-live, thời gian chạy song song, kỳ bắt đầu ghi nhận lợi ích |
| **Đơn vị tiền và mặt bằng giá** | VND/USD; giá danh nghĩa hay giá cố định; thuế, ngoại tệ, lạm phát và tỷ giá xử lý ra sao? |
| **Nguyên tắc dòng tiền** | So sánh **dòng tiền gia tăng** giữa phương án ERP và phương án cơ sở; tránh ghi trùng chi phí/lợi ích |
| **Tỷ lệ chiết khấu** | Tỷ lệ do doanh nghiệp quy định phù hợp tiền danh nghĩa/thực, mức rủi ro và chính sách đầu tư |
| **Quyền sở hữu và mức chắc chắn** | Ai cung cấp số gốc, ai xác thực ước tính, những giả định nào còn yếu? |

### Chi phí và lợi ích phải tính theo chênh lệch so với phương án cơ sở

Giả sử ERP hiện tại có phí duy trì 350 triệu đồng/năm. Nếu bỏ hệ thống cũ khi ERP mới hoạt động, **350 triệu** có thể là lợi ích tránh chi phí trong những năm thực sự chấm dứt hợp đồng. Ngược lại, nếu hợp đồng cũ vẫn bắt buộc duy trì một năm để tra cứu, năm đó **không được ghi đủ lợi ích tiết kiệm**.

Tương tự, nếu doanh nghiệp đã trả lương cố định cho nhân viên và không giảm giờ làm trả tiền, không cắt thuê ngoài và không tránh tuyển thêm, số giờ xử lý giao dịch tiết kiệm được là **năng lực giải phóng**, chưa chắc là dòng tiền tiết kiệm. Vẫn nên ghi nhận KPI này, nhưng không tùy tiện cộng vào NPV dưới nhãn tiền mặt.

Tài liệu mô tả **AS-IS → TO-BE** và phạm vi đã duyệt là căn cứ để xác định những khoản gia tăng thực sự do dự án gây ra.

## 4. Xây dựng TCO: đủ vòng đời và không đếm trùng

### 4.1. Các nhóm chi phí phải khảo sát

| Nhóm | Hạng mục điển hình | Lưu ý kiểm soát |
|---|---|---|
| **Lựa chọn và khởi động** | Khảo sát, RFP/đánh giá nhà cung cấp, tư vấn nghiệp vụ, thiết kế tổng thể | Xác định khoản nào đã phát sinh và khoản nào còn liên quan đến quyết định; không gộp chi phí chìm vào so sánh dòng tiền tương lai |
| **Bản quyền/thuê bao** | License, phí SaaS theo tài khoản/giao dịch, quyền sử dụng phân hệ, môi trường bổ sung | Kiểm tra đơn vị tính, thời hạn hợp đồng, phí mở rộng, điều kiện tăng giá |
| **Triển khai giải pháp** | Khảo sát fit-gap, thiết kế TO-BE, cấu hình, mở rộng, phát triển báo cáo, quản lý dự án nhà cung cấp | Phân biệt giá cố định, time-and-materials và thay đổi phạm vi |
| **Tích hợp** | API, middleware, EDI, kết nối ngân hàng, WMS, POS, CRM, máy chấm công… | Bao gồm kiểm thử đầu-cuối, giám sát lỗi, bảo trì kết nối |
| **Dữ liệu** | Kiểm kê nguồn, làm sạch, mapping, chuyển đổi, nạp thử, đối soát, nạp cuối | Có người chịu trách nhiệm chất lượng dữ liệu của từng bộ phận |
| **Kiểm thử và chuyển đổi** | SIT, UAT, kiểm thử quyền, hiệu năng, cutover rehearsal, chạy song song, phương án quay lui | Tính cả thời gian người dùng chủ chốt và ngừng giao dịch dự kiến |
| **Nhân lực nội bộ** | Key user, IT, kế toán, kho, sản xuất, quản lý dự án, backfill, làm ngoài giờ | Quy định rõ cách tính chi phí cơ hội/năng lực; không ghi trùng nếu đã nằm trong giá dịch vụ |
| **Đào tạo và thay đổi** | Tài liệu theo vai trò, đào tạo, truyền thông, hỗ trợ tại hiện trường, tái đào tạo | Ước lượng theo nhóm vai trò, địa điểm và đợt triển khai |
| **Hạ tầng và bảo mật** | Thiết bị, mạng, máy quét, máy in, cloud, lưu trữ, sao lưu, giám sát, an ninh | SaaS vẫn có thể phát sinh hạ tầng mạng/thiết bị và chi phí tích hợp |
| **Vận hành và bảo trì** | Helpdesk, quản trị người dùng, hỗ trợ nhà cung cấp, xử lý sự cố, vận hành tích hợp | Có thể tăng theo số người dùng, giao dịch hoặc địa điểm |
| **Nâng cấp/tuân thủ** | Bản phát hành, kiểm thử hồi quy, thay đổi biểu mẫu, pháp luật, bảo mật, DR drill | Xác định ai trả phí và ai thực hiện kiểm thử |
| **Kết thúc/chuyển đổi tiếp** | Ngừng hệ thống cũ, lưu trữ/tra cứu dữ liệu, xuất dữ liệu khi hết hợp đồng, chuyển hệ thống | Tính nếu nằm trong kỳ đánh giá hoặc là nghĩa vụ có thể ước lượng |

Một số khoản có tính **chi ra một lần**, số khác **lặp hằng năm** hoặc **phát sinh theo sự kiện**. Đội dự án nên lập chi tiết đến mức có thể gắn **số lượng × đơn giá × thời điểm × giả định × người chịu trách nhiệm**.

### 4.2. Công thức TCO

Với kỳ xem xét từ năm 0 đến năm N:

\[
\mathrm{TCO}_{\mathrm{không\ chiết\ khấu}}=\sum_{t=0}^{N} C_t
\]

\[
\mathrm{PV(TCO)}=\sum_{t=0}^{N}\frac{C_t}{(1+r)^t}
\]

Trong đó **Cₜ** là chi phí **gia tăng** dự kiến của phương án ERP trong năm t, và **r** là tỷ lệ chiết khấu mỗi năm. Năm 0 là thời điểm quyết định/đầu tư ban đầu, có hệ số chiết khấu bằng 1.

Khi so sánh hai phương án, cần dùng **cùng kỳ, cùng cách xử lý giá, thuế, tỷ giá và chiết khấu**. Ví dụ SaaS có phí ban đầu thấp nhưng phát sinh thuê bao hằng năm; on-premise có thể có phí giấy phép ban đầu, hạ tầng và vận hành riêng. Không thể so giá triển khai SaaS một lần với toàn bộ TCO năm năm của on-premise.

### 4.3. Dự phòng ngân sách và tránh trùng lặp

Phân biệt:

- **Cost estimate:** ước lượng các khoản có hạng mục, định lượng và giả định cụ thể.
- **Contingency reserve:** phần dự phòng cho bất định **đã nhận diện**, ví dụ chuyển đổi dữ liệu phức tạp hơn dự kiến. Quản lý theo quy tắc phê duyệt giải ngân.
- **Management reserve:** dự phòng quản trị cho vấn đề ngoài baseline, nếu doanh nghiệp áp dụng; không mặc nhiên gộp vào ngân sách được phép chi của PM.

Trong dự toán, phải nói rõ dự phòng **đã bao gồm trong từng hạng mục** hay là một dòng riêng. Không cộng thêm lần nữa khi làm TCO. Với business case dựa trên **dòng tiền kỳ vọng**, cách xử lý dự phòng cần nhất quán: chi phí kỳ vọng có thể dựa trên xác suất và tác động; phần hạn mức dự phòng chưa chắc giải ngân không được tự động coi là dòng tiền đã chi. Có thể trình bày riêng **TCO dự kiến** và **giới hạn ngân sách được tài trợ**.

## 5. Lượng hóa lợi ích có thể chứng minh

ERP tạo giá trị khi thay đổi quy trình, chất lượng dữ liệu và quyết định vận hành. Chỉ triển khai phần mềm hoặc tăng số tài khoản đăng nhập chưa đủ để tạo ra lợi ích tài chính.

### 5.1. Phân nhóm lợi ích

| Loại lợi ích | Ví dụ và cách đo | Có tự động đưa vào dòng tiền không? |
|---|---|---|
| **Tránh chi phí trực tiếp** | Dừng license hệ thống cũ, giảm phí thuê kho, giảm thuê ngoài đối soát, bớt in ấn/chuyển phát | Có, khi hợp đồng/chi phí thực sự giảm và không trùng khoản khác |
| **Giảm thất thoát/sai lỗi** | Giảm hàng hỏng, chênh lệch tồn, thanh toán trùng, phạt do lỗi hóa đơn, trả hàng do sai giao nhận | Có thể, nếu có số gốc, cơ chế giảm và chứng cứ kiểm chứng |
| **Giảm vốn lưu động** | Giảm hàng tồn bình quân, giảm số ngày thu tiền nhờ theo dõi công nợ | Phải mô hình hóa **dòng tiền giải phóng vốn** và xử lý giá trị còn lại/cuối kỳ phù hợp; không cộng trùng với tiết kiệm phí kho |
| **Tăng doanh thu/lợi nhuận** | Giảm mất đơn do hết hàng, tăng tỷ lệ giao đúng hạn, rút ngắn thời gian báo giá | Chỉ ghi **phần dòng tiền đóng góp gia tăng** sau chi phí biến đổi, không ghi toàn bộ doanh thu |
| **Nâng cao năng lực** | Tiết kiệm giờ nhập liệu, tăng tốc đóng sổ, dữ liệu kịp thời | Nếu chưa chuyển thành chi phí tránh được, ghi thành KPI phi tiền tệ |
| **Rủi ro/tuân thủ** | Truy vết phê duyệt, giảm quyền xung đột, nâng chất lượng kiểm soát | Lượng hóa nếu có mô hình tổn thất kỳ vọng đủ căn cứ; còn không thì đánh giá định tính |

Các lợi ích thường xuất hiện **sau go-live**, có độ trễ do ổn định dữ liệu, đào tạo và thay đổi thói quen. Business case cần có đường cong **ramp-up**; không mặc định đạt 100% công suất ngay ngày vận hành đầu tiên.

### 5.2. Công thức và biện pháp tránh thổi phồng

**Giảm chi phí xử lý giao dịch:**

\[
\mathrm{Lợi\ ích}=(\mathrm{Chi\ phí\ AS\!-\!IS}-\mathrm{Chi\ phí\ TO\!-\!BE})\times\mathrm{Tỷ\ lệ\ hiện\ thực}
\]

Ví dụ một năm doanh nghiệp giảm được 3.000 giờ nhập liệu, nhưng **không giảm giờ làm được trả tiền hoặc chi phí thuê ngoài**. Không ghi 3.000 giờ nhân đơn giá lương như một khoản tiết kiệm tiền chắc chắn. Nếu 900 giờ trong số đó giúp cắt các ca làm thêm có trả tiền, có thể ước lượng theo **chi phí làm thêm được tránh**, kèm bằng chứng về giảm chi thực tế.

**Giảm lỗi:**

\[
\mathrm{Lợi\ ích\ giảm\ lỗi}=
(\mathrm{Số\ lỗi\ trước}-\mathrm{Số\ lỗi\ sau})\times
\mathrm{Chi\ phí\ bình\ quân\ mỗi\ lỗi}
\]

Chỉ dùng chi phí liên quan thực sự: điều chỉnh chứng từ, phí phạt, hoàn trả, thiệt hại có cơ sở. Nếu thời gian sửa lỗi đã nằm trong lợi ích giảm nhân công, không cộng thêm cùng giờ công vào khoản này.

**Lợi ích cải thiện tồn kho:** tách **giải phóng vốn do giảm tồn bình quân** (dòng tiền vốn lưu động, có thể chỉ một lần) khỏi **giảm phí kho, hao hụt, bảo quản** (có thể lặp hằng năm). Tránh lấy chi phí sử dụng vốn của lượng tồn giảm làm lợi ích thường niên rồi tiếp tục chiết khấu cùng dòng tiền giải phóng vốn theo cách gây đếm trùng.

### 5.3. Sổ đăng ký lợi ích (benefit register)

Một lợi ích phải có:

- **Mã và mô tả:** ví dụ BEN-INV-01 — giảm chi phí lưu kho ngoài.
- **KPI gốc:** chi phí 12 tháng gần nhất, số chứng từ, tỷ lệ lỗi, ngày đóng sổ; ghi thời kỳ và nguồn dữ liệu.
- **Cơ chế tạo lợi ích:** ERP và thay đổi quy trình nào làm KPI khác đi.
- **Công thức:** sản lượng, đơn giá, tỷ lệ áp dụng, tỷ lệ hiện thực và thời điểm hưởng lợi.
- **Chủ sở hữu:** lãnh đạo nghiệp vụ chịu trách nhiệm tạo kết quả; **Finance** xác thực số tiền.
- **Điều kiện và phụ thuộc:** go-live đúng lịch, master data sạch, người dùng được đào tạo, ngừng hợp đồng cũ…
- **Cách đo sau vận hành:** báo cáo nào, tần suất, mốc kiểm tra và quy tắc xử lý sai lệch.

Đối với lợi ích khó quy tiền, vẫn đặt mục tiêu đo được, chẳng hạn **tỷ lệ PO qua phê duyệt điện tử**, **số ngày đóng sổ**, **tỷ lệ giao đúng hạn** hay **tỷ lệ sai lệch dữ liệu tồn kho**. Đưa vào thẻ điểm chiến lược, không tự gán tiền nếu chưa có căn cứ.

## 6. Ví dụ đầy đủ: business case ERP trong 5 năm

> **Tình huống giả định để học tính toán:** Công ty Nam Việt có 180 người dùng ở trụ sở, nhà máy và kho. Dự án triển khai mua hàng, bán hàng, kho và tài chính, có tích hợp hệ thống liên quan, chuyển dữ liệu chủ và chứng từ mở, thiết lập vai trò/phân quyền, SIT/UAT liên phòng ban và hỗ trợ sau go-live. Đây là **dữ liệu minh họa**, không phải dự toán hoặc giá thị trường áp dụng cho mọi dự án.

### 6.1. Giả định chung

- Đơn vị: **tỷ VND**, số liệu trước ảnh hưởng thuế theo một cách xử lý thống nhất; không tính lạm phát trong ví dụ và không dùng khoản vay.
- Xét **năm 0** đầu tư/triển khai và **năm 1–5** vận hành. Go-live cuối năm 0; lợi ích bắt đầu trong năm 1.
- Dòng tiền cuối năm, trừ chi đầu tư năm 0; **tỷ lệ chiết khấu 10%/năm** do ví dụ giả định, không phải mức chuẩn áp dụng cho mọi công ty.
- Tất cả chi phí/lợi ích trong bảng là **gia tăng so với phương án cơ sở**. Không tính giải phóng vốn lưu động, giá trị còn lại hay thanh lý hệ thống ở cuối năm 5.
- Dòng dự phòng năm 0 trong ví dụ được **giả định sử dụng toàn bộ** để minh họa phương án thận trọng; trong dự án thực tế, dự phòng phải mô hình theo khả năng giải ngân.

### 6.2. Chi phí triển khai năm 0

| Hạng mục | Năm 0 (tỷ VND) | Phạm vi công việc |
|---|---:|---|
| Tư vấn, khảo sát fit-gap, cấu hình và triển khai lõi | 2,20 | Các quy trình và phân hệ cam kết |
| Phát triển và tích hợp | 0,80 | Giao diện, bản đồ dữ liệu, kiểm thử kết nối |
| Chuẩn bị, chuyển đổi và đối soát dữ liệu | 0,55 | Dữ liệu chủ, số dư, chứng từ mở; nạp thử và nạp cuối |
| SIT, UAT và chuyển đổi hệ thống | 0,35 | Kiểm thử end-to-end, cutover rehearsal, go-live |
| Đào tạo và quản trị thay đổi | 0,35 | Người dùng ở các đơn vị/địa điểm |
| Nhân sự nội bộ và backfill | 0,60 | PM, key user, IT và nguồn lực thay thế cần chi |
| Hạ tầng, thiết bị và an toàn thông tin | 0,40 | Kết nối, thiết bị, cấu hình bảo mật |
| Dự phòng sử dụng trong mô hình | 0,45 | Giả định giải ngân toàn bộ trong năm 0 |
| **Tổng năm 0** | **5,70** | |

**Kiểm tra:** 2,20 + 0,80 + 0,55 + 0,35 + 0,35 + 0,60 + 0,40 + 0,45 = **5,70 tỷ VND**.

### 6.3. Chi phí vận hành và phát sinh sau go-live

| Hạng mục định kỳ | Mỗi năm vận hành (tỷ VND) |
|---|---:|
| Thuê bao ERP và hỗ trợ nhà cung cấp | 0,90 |
| Cloud, kết nối, sao lưu và hạ tầng liên quan | 0,30 |
| Nhân lực quản trị ứng dụng và hỗ trợ nội bộ | 0,35 |
| Bảo mật, nâng cấp nhỏ, kiểm thử định kỳ | 0,15 |
| **Tổng định kỳ** | **1,70** |

Ngoài khoản 1,70 tỷ VND/năm, giả định **năm 1 có 0,50 tỷ** chi phí hypercare để ổn định vận hành và **năm 3 có 0,30 tỷ** nâng cấp tích hợp. Do đó:

- **Năm 1:** 1,70 + 0,50 = **2,20** tỷ VND.
- **Năm 2:** **1,70** tỷ VND.
- **Năm 3:** 1,70 + 0,30 = **2,00** tỷ VND.
- **Năm 4–5:** **1,70** tỷ VND mỗi năm.

### 6.4. Lợi ích tiền tệ sau go-live

Giả định các khoản dưới đây **đã được Finance kiểm tra cơ sở ước lượng**, có phương án hiện thực hóa thành giảm chi hoặc tránh chi, và không trùng nhau.

| Lợi ích | Năm 1 (tỷ VND) | Mỗi năm 2–5 (tỷ VND) | Điều kiện hiện thực |
|---|---:|---:|---|
| Giảm chi phí xử lý giao dịch có trả tiền/thuê ngoài | 1,00 | 1,40 | Tự động hóa thực sự giảm ca làm thêm, thuê ngoài hoặc nhu cầu tuyển bổ sung |
| Giảm chi phí đối soát và đóng sổ thuê ngoài | 0,30 | 0,45 | Quy trình và báo cáo tài chính được chuẩn hóa |
| Giảm tổn thất do sai chứng từ và xử lý ngoại lệ | 0,40 | 0,55 | Quyền, phê duyệt, kiểm soát giao dịch và dữ liệu tốt |
| Giảm phí kho ngoài, hao hụt và chi phí bảo quản | 0,45 | 0,65 | Tồn kho minh bạch; không cộng trùng giá trị vốn lưu động giải phóng |
| Ngừng dần phí duy trì hệ thống cũ | 0,25 | 0,35 | Chấm dứt được phí thực tế theo hợp đồng |
| **Tổng lợi ích** | **2,40** | **3,40** | |

Năm 1 thấp hơn các năm tiếp theo vì nhân viên còn làm quen, chạy song song một số bước và hệ thống cũ chưa được ngừng hoàn toàn. Không tính giờ lao động **chỉ được giải phóng nhưng chưa chuyển thành giảm chi** vào bảng tiền tệ này.

### 6.5. Bảng dòng tiền và dòng tiền tích lũy

Đơn vị toàn bộ bảng: **tỷ VND**, chưa chiết khấu.

| Năm | Chi phí Cₜ | Lợi ích Bₜ | Dòng tiền ròng Bₜ − Cₜ | Ròng tích lũy |
|---|---:|---:|---:|---:|
| 0 | 5,70 | 0,00 | −5,70 | −5,70 |
| 1 | 2,20 | 2,40 | +0,20 | −5,50 |
| 2 | 1,70 | 3,40 | +1,70 | −3,80 |
| 3 | 2,00 | 3,40 | +1,40 | −2,40 |
| 4 | 1,70 | 3,40 | +1,70 | −0,70 |
| 5 | 1,70 | 3,40 | +1,70 | +1,00 |
| **Tổng** | **15,00** | **16,00** | **+1,00** | |

Đối soát:

- TCO không chiết khấu = 5,70 + 2,20 + 1,70 + 2,00 + 1,70 + 1,70 = **15,00 tỷ**.
- Tổng lợi ích không chiết khấu = 2,40 + 4 × 3,40 = **16,00 tỷ**.
- Chênh lệch cộng dồn = 16,00 − 15,00 = **+1,00 tỷ**.

## 7. So sánh lợi ích với TCO bằng các chỉ số tài chính

### 7.1. NPV — Giá trị hiện tại ròng

\[
\mathrm{NPV}=\sum_{t=0}^{N}\frac{B_t-C_t}{(1+r)^t}
\]

Với r = 10%:

| Năm | PV chi phí | PV lợi ích | PV dòng tiền ròng |
|---|---:|---:|---:|
| 0 | 5,700 | 0,000 | −5,700 |
| 1 | 2,000 | 2,182 | +0,182 |
| 2 | 1,405 | 2,810 | +1,405 |
| 3 | 1,503 | 2,554 | +1,052 |
| 4 | 1,161 | 2,322 | +1,161 |
| 5 | 1,056 | 2,111 | +1,056 |
| **Tổng** | **12,824** | **11,980** | **−0,845** |

Các số PV được làm tròn đến ba chữ số thập phân; giá trị tính từ số chưa làm tròn là **NPV ≈ −0,845 tỷ VND**. Theo ngưỡng yêu cầu giá trị hiện tại ròng không âm ở mức 10%/năm, **phương án minh họa chưa đạt yêu cầu** dù tổng dòng tiền chưa chiết khấu là dương.

NPV phụ thuộc kỳ đánh giá, tỷ lệ chiết khấu, thời điểm ghi nhận dòng tiền và độ tin cậy của lợi ích. Không nên so hai NPV khác kỳ hoặc khác giả định tài chính mà không chuẩn hóa.

### 7.2. ROI đơn giản và tỷ số lợi ích/chi phí

ROI tính theo tổng số trong ví dụ:

\[
\mathrm{ROI}_{\mathrm{đơn\ giản}}=
\frac{\sum B_t-\sum C_t}{\sum C_t}\times 100\%
=\frac{16-15}{15}\times100\%\approx6,7\%
\]

ROI **đơn giản cho toàn kỳ năm năm**, không phải ROI hằng năm, và **không phản ánh giá trị thời gian của tiền**. Vì vậy ROI dương **không bảo đảm** NPV dương.

Tỷ số lợi ích/chi phí dựa trên giá trị hiện tại (**BCR**):

\[
\mathrm{BCR}=\frac{\mathrm{PV(lợi\ ích)}}{\mathrm{PV(TCO)}}
=\frac{11,980}{12,824}\approx0,934
\]

BCR nhỏ hơn 1 cho thấy lợi ích quy về hiện tại chưa đủ bù chi phí quy về hiện tại theo giả định đã chọn. Không dùng BCR một mình để chọn giữa các dự án có quy mô và tính loại trừ khác nhau: NPV tuyệt đối, rủi ro, giới hạn ngân sách và yêu cầu chiến lược cũng quan trọng.

### 7.3. Thời gian hoàn vốn

**Thời gian hoàn vốn không chiết khấu** là mốc dòng tiền ròng tích lũy lần đầu không âm. Bảng cho thấy hết năm 4 còn **−0,70 tỷ**, hết năm 5 đạt **+1,00 tỷ**. Theo quy ước **dòng tiền nhận cuối năm**, dự án **hoàn vốn tại cuối năm 5**.

Nếu giả sử dòng tiền năm 5 phân bổ đều trong năm, có thể nội suy **4 + 0,70/1,70 ≈ 4,41 năm sau năm 0**. Đây chỉ là ước tính theo giả định dòng tiền đều; không nên đồng thời tuyên bố dòng tiền chỉ xảy ra cuối năm và thời điểm hoàn vốn chính xác ở tháng thứ năm của năm 5. **Hoàn vốn có chiết khấu** vẫn chưa đạt trong kỳ năm năm vì NPV âm.

### 7.4. Đọc đúng kết quả để ra quyết định

| Chỉ số trong ví dụ | Kết quả | Ý nghĩa |
|---|---:|---|
| TCO chưa chiết khấu | 15,00 tỷ | Tổng dòng chi cho năm 0–5 |
| Tổng lợi ích chưa chiết khấu | 16,00 tỷ | Tổng lợi ích tiền tệ dự tính |
| Chênh lệch chưa chiết khấu | +1,00 tỷ | Dương nhưng không xét thời điểm |
| ROI đơn giản toàn kỳ | +6,7% | Mức lãi/lợi ích ròng so với tổng chi theo cách tính đơn giản |
| PV(TCO) tại 10% | 12,824 tỷ | Chi phí quy về năm 0 |
| PV(lợi ích) tại 10% | 11,980 tỷ | Lợi ích quy về năm 0 |
| NPV tại 10% | **−0,845 tỷ** | Chưa đáp ứng tiêu chí NPV ≥ 0 |
| BCR | 0,934 | PV lợi ích thấp hơn PV chi phí |
| Hoàn vốn chưa chiết khấu | Cuối năm 5 | Chưa hoàn vốn có chiết khấu trong kỳ |

Nếu dự án là yêu cầu tuân thủ bắt buộc hoặc giải pháp giảm rủi ro không dễ quy tiền, tổ chức vẫn có thể xem xét. Khi đó hồ sơ phải trình bày minh bạch **giá trị phi tài chính và các phương án ít tốn kém hơn**, không sửa bảng tính để ép NPV thành dương.

## 8. Độ nhạy, kịch bản và điểm hòa vốn giá trị

Một con số NPV duy nhất che giấu bất định: số người dùng thật, mức tùy biến, chất lượng dữ liệu nguồn, tỷ lệ sử dụng chức năng, thời điểm chấm dứt hệ thống cũ và mức lợi ích quy được ra tiền.

### 8.1. Kiểm tra độ nhạy một biến

Giữ nguyên các giả định còn lại và thay **một biến**:

| Kịch bản | Giả định thay đổi | NPV xấp xỉ tại 10% (tỷ VND) |
|---|---|---:|
| **Cơ sở** | Theo bảng năm 0–5 | **−0,845** |
| **Lợi ích trưởng thành tăng 20%** | Chỉ lợi ích năm 2–5 tăng từ 3,40 lên 4,08 tỷ/năm | **+1,115** |
| **Đầu tư ban đầu tăng 20%** | Chi phí năm 0 tăng từ 5,70 lên 6,84 tỷ | **−1,985** |
| **Lợi ích trưởng thành giảm 20%** | Chỉ lợi ích năm 2–5 giảm từ 3,40 xuống 2,72 tỷ/năm | **−2,804** |

Cách tính kịch bản lợi ích tăng 20%:

\[
\Delta \mathrm{NPV}=0,68\left(\frac1{1,1^2}+\frac1{1,1^3}+\frac1{1,1^4}+\frac1{1,1^5}\right)
\approx1,960
\]

\[
\mathrm{NPV}_{\mathrm{mới}}\approx-0,845+1,960=+1,115\ \mathrm{tỷ}
\]

Các kịch bản này **không phải dự báo xác suất**. Để lập kịch bản tốt/cơ sở/xấu thực tế, nhiều biến liên quan cần thay cùng nhau: chậm go-live vừa giảm lợi ích trong kỳ vừa có thể tăng chi phí dự án; giảm phạm vi có thể giảm cả lợi ích lẫn chi phí. Không nên tự cộng nhiều tình huống độc lập mà không xét trùng lặp hoặc điều kiện phụ thuộc.

### 8.2. Tính mức cải thiện tối thiểu để đạt NPV = 0

Giả sử chỉ tìm **lợi ích tiền tệ bổ sung cố định trong mỗi năm 2–5**, không đổi các năm khác. Tổng hệ số hiện giá của bốn năm này là:

\[
F=\frac1{1,1^2}+\frac1{1,1^3}+\frac1{1,1^4}+\frac1{1,1^5}
\approx2,8817
\]

Khoảng thiếu giá trị hiện tại là 0,8447 tỷ VND. Do đó:

\[
\Delta B_{\mathrm{hằng\ năm}}\approx
\frac{0,8447}{2,8817}
\approx0,293\ \mathrm{tỷ\ VND/năm}
\]

Về mặt tính toán, để **vừa đạt NPV xấp xỉ 0**, lợi ích từ năm 2–5 cần đạt khoảng **3,693 tỷ VND/năm** thay vì 3,400 tỷ, nếu không đổi các dòng tiền khác. Con số này là **ngưỡng phân tích**, không phải bằng chứng doanh nghiệp có thể thu thêm lợi ích đó. Cần tìm cơ chế nghiệp vụ thực, người chịu trách nhiệm và chi phí phát sinh để đạt ngưỡng.

### 8.3. Những rủi ro nên đưa vào kịch bản

- **Chậm go-live:** kéo dài chuyên gia, chạy song song, dời kỳ bắt đầu lợi ích và nguy cơ hết hợp đồng cũ.
- **Dữ liệu nguồn kém:** tăng làm sạch, nạp lại, đối soát và tăng khối lượng lỗi UAT.
- **Tùy biến quá mức:** tăng chi phí phát triển, thử nghiệm, nâng cấp và phụ thuộc nhà cung cấp.
- **Lệch số người dùng/khối lượng:** thay đổi số license, kích thước cloud, băng thông, thiết bị và lớp đào tạo.
- **Tỷ lệ áp dụng thấp:** người dùng tiếp tục bảng tính ngoài ERP; lợi ích giảm hoặc đến muộn.
- **Biến động hợp đồng:** thay đổi đơn giá, ngoại tệ, giới hạn SLA, phí xuất dữ liệu/thoát hệ thống.
- **Rủi ro kiểm soát:** quyền sai, đối soát thiếu, không đạt điều kiện nghiệm thu, phát sinh hỗ trợ khẩn cấp.

Khi lượng hóa các rủi ro, ghi rõ biến số bị ảnh hưởng; tránh cộng thêm “phần trăm rủi ro” lên toàn bộ chi phí nếu đã tính chi phí rủi ro cụ thể trong từng dòng.

## 9. Kết nối business case với kế hoạch triển khai và ngân sách nguồn lực

Business case không dừng ở quyết định đầu tư ban đầu. Nó cần đi cùng các mốc quản trị từ lựa chọn giải pháp tới bàn giao vận hành.

| Mốc dự án ERP | Cập nhật business case và TCO | Quyết định thường cần có |
|---|---|---|
| **Khởi động/lựa chọn giải pháp** | Ước lượng sơ bộ theo phương án, license, phạm vi và benchmark phù hợp | Có tiếp tục khảo sát/đấu thầu không? |
| **Fit-gap và thiết kế TO-BE** | Bổ sung chi phí tùy biến, tích hợp, dữ liệu, báo cáo, quyền; xác nhận lợi ích từng quy trình | Chốt scope baseline hay chia giai đoạn? |
| **Lập kế hoạch thực hiện** | Chuyển ước lượng thành ngân sách theo gói việc, người chịu trách nhiệm và lịch chi | Phê duyệt baseline ngân sách, nguồn lực và dự phòng |
| **Cấu hình/tích hợp/chuyển dữ liệu** | Theo dõi chi thực tế, chi cam kết, dự báo khi hoàn thành, đề nghị thay đổi | Xử lý sai lệch, thay đổi phạm vi, sử dụng dự phòng |
| **SIT/UAT/cutover** | Cập nhật chi phí sửa lỗi, kéo dài nhà cung cấp, điều chỉnh lịch lợi ích | Quyết định go/no-go dựa trên điều kiện sẵn sàng |
| **Hypercare/bàn giao vận hành** | Ghi nhận chi phí hỗ trợ thực tế, SLA, năng lực đội nội bộ | Kết thúc hypercare và phê duyệt mô hình vận hành |
| **Sau go-live 3/6/12 tháng và các kỳ tiếp theo** | So KPI/lợi ích thực hiện với baseline; điều chỉnh forecast | Chốt hành động bù thiếu lợi ích hoặc thay đổi quy trình |

### 9.1. Ma trận trách nhiệm tối thiểu

| Chủ thể | Trách nhiệm |
|---|---|
| **Nhà tài trợ/ban chỉ đạo** | Duyệt business case, ngưỡng chấp nhận, ngân sách và thay đổi lớn |
| **Finance/Controlling** | Thống nhất quy ước tài chính, tỷ lệ chiết khấu, xác thực chi phí/lợi ích và đối soát thực tế |
| **PM/PMO** | Quản lý scope, kế hoạch nguồn lực, lịch chi, forecast chi phí khi hoàn thành, quyết định thay đổi |
| **Chủ quy trình (process owner)** | Cam kết KPI nghiệp vụ và điều kiện hiện thực lợi ích; ký xác nhận kết quả |
| **IT/Enterprise architect** | Ước lượng tích hợp, hạ tầng, dữ liệu, bảo mật, chi phí vận hành và thoát hệ thống |
| **Nhà cung cấp/đối tác triển khai** | Báo giá, phạm vi bàn giao, giả định và đơn giá thay đổi; hỗ trợ đánh giá chi phí vòng đời |
| **Đại diện người dùng/đơn vị/địa điểm** | Ước lượng thời gian UAT, đào tạo, chuyển đổi, rủi ro gián đoạn và mức sẵn sàng |

**Chủ sở hữu ngân sách** và **chủ sở hữu lợi ích** có thể là người khác nhau. Ví dụ IT chịu phí ERP, nhưng Giám đốc Kho vận phải chứng minh giảm chi phí kho và mức tồn. Do đó phải có cơ chế xác nhận chéo, tránh việc đội dự án tự báo cáo toàn bộ giá trị.

### 9.2. Kiểm soát ngân sách khi triển khai

Tối thiểu cần theo dõi:

| Chỉ tiêu | Ý nghĩa |
|---|---|
| **Approved budget** | Hạn mức đã duyệt, theo nhóm chi và kỳ |
| **Actual cost** | Chi phí thực tế đã ghi nhận theo nguyên tắc kế toán đã thống nhất |
| **Committed cost** | Giá trị hợp đồng/PO đã cam kết nhưng có thể chưa phát sinh actual |
| **Estimate to complete (ETC)** | Chi phí ước tính còn cần để hoàn thành |
| **Estimate at completion (EAC)** | Chi phí dự báo khi hoàn tất: actual + ETC theo cùng phạm vi |
| **Forecast variance** | EAC so với ngân sách đã duyệt; phân tích nguyên nhân và hành động |

Không cộng **actual + committed + ETC** một cách máy móc vì committed có thể bao gồm phần đã ghi actual hoặc đã tính trong ETC. Phải biết trạng thái hóa đơn, cam kết và dự báo còn lại để tránh đếm trùng.

Khi xảy ra change request thêm phân hệ, địa điểm, tích hợp hoặc chuyển lịch go-live, cập nhật cùng lúc **chi phí, năng lực nguồn lực, lịch lợi ích và chỉ số giá trị**. Cần quản lý phiên bản của cả scope baseline lẫn business case.

### 9.3. Theo dõi lợi ích sau nghiệm thu kỹ thuật

Nghiệm thu hệ thống chứng minh yêu cầu và kịch bản kiểm thử đạt tiêu chí; **hiện thực lợi ích** cần thêm thời gian sử dụng và thay đổi quy trình. Một kế hoạch benefits realization nên nêu:

1. **Trước triển khai:** chốt KPI gốc, nguồn số liệu, giá trị mục tiêu, phương pháp đo và chủ sở hữu.
2. **Sau go-live:** kiểm tra tỷ lệ sử dụng và chất lượng dữ liệu; chưa vội quy mọi chênh lệch KPI cho ERP.
3. **Theo kỳ:** đo actual so với baseline và target, tách tác động ERP khỏi mùa vụ, thay đổi sản lượng hoặc chính sách kinh doanh.
4. **Khi hụt lợi ích:** xác định nguyên nhân như thao tác ngoài ERP, dữ liệu sai, quy trình chưa tối ưu; gắn hành động, hạn hoàn thành và người xử lý.
5. **Khi chốt kết quả:** Finance xác nhận lợi ích tiền tệ đã thực hiện, process owner xác nhận KPI nghiệp vụ; trình ban chỉ đạo các khoảng chênh còn lại.

Ví dụ, nếu thời gian đóng sổ giảm 3 ngày nhưng chưa làm giảm thuê ngoài, chưa tránh tuyển dụng hay chi phí có thể chứng minh, báo cáo thành quả **giảm 3 ngày đóng sổ** trước. Chỉ thêm số tiền khi có căn cứ chuyển thành lợi ích tài chính.

## 10. Mẫu dữ liệu tối thiểu để lập bảng tính business case

Có thể dùng một workbook với các bảng liên kết qua mã định danh:

| Bảng | Các cột nên có |
|---|---|
| **Assumptions** | ID giả định, mô tả, giá trị, đơn vị, nguồn, ngày cập nhật, người phê duyệt |
| **Scope** | Mã phạm vi, quy trình, phân hệ, đơn vị, địa điểm, nhóm vai trò, đợt, trạng thái phê duyệt |
| **Costs** | Cost ID, loại chi, mô tả, cost owner, số lượng, đơn giá, năm 0–N, cơ sở ước tính, liên kết scope |
| **Benefits** | Benefit ID, KPI gốc, KPI mục tiêu, công thức, tỷ lệ hiện thực, năm 0–N, benefit owner, bằng chứng |
| **Cash flow** | Năm, tổng cost, tổng benefit, dòng tiền ròng, hệ số hiện giá, PV ròng, lũy kế |
| **Scenarios** | Kịch bản, biến thay đổi, mức thay đổi, lý do, NPV, TCO, chênh lệch so baseline |
| **Decisions & actuals** | Phiên bản, người duyệt, thay đổi, actual theo kỳ, forecast, khoảng chênh và hành động |

**Quy tắc bảng tính:** mỗi khoản có ID duy nhất; cùng một chi phí không được xuất hiện ở cả bảng triển khai và vận hành nếu đó là cùng nghĩa vụ; khóa giả định chính; công thức tham chiếu bảng gốc; đánh dấu khoản tiền tệ, phi tiền tệ và giá trị chưa xác thực; không thay số actual để khớp mục tiêu.

## 11. Bài tập áp dụng và tự đối chiếu

### Đề bài

Sử dụng bộ số liệu của Công ty Nam Việt ở mục 6:

1. Nếu dự án go-live cuối năm 0, hãy xác định tổng chi phí chưa chiết khấu, tổng lợi ích chưa chiết khấu và dòng tiền lũy kế cuối năm 3.
2. Với tỷ lệ chiết khấu 10%, NPV của phương án có dương không? Vì sao không thể chỉ đọc ROI đơn giản để kết luận?
3. Giả sử Finance phát hiện khoản **0,40 tỷ VND/năm “giảm lỗi” năm 1** đã được tính trùng trong chi phí xử lý giao dịch giảm. Nếu xác nhận trùng toàn bộ, cần làm gì với business case?
4. Nếu đề nghị thêm một kho vào đợt 1, những dòng chi phí và lợi ích nào phải rà soát trước khi sửa dự toán?

### Gợi ý tự đối chiếu

1. TCO **15,00 tỷ**, lợi ích **16,00 tỷ**, dòng tiền lũy kế cuối năm 3 **−2,40 tỷ**.
2. NPV **xấp xỉ −0,845 tỷ**, âm ở mức chiết khấu 10%. ROI đơn giản **+6,7%** không xét độ trễ của dòng tiền nên không đủ để kết luận.
3. Loại phần lợi ích bị ghi trùng khỏi **năm 1** (và kiểm tra thêm các năm 2–5 có trùng hay không); cập nhật benefit register, bảng dòng tiền và toàn bộ NPV/ROI/BCR. Không tự ý bù bằng giả định lợi ích khác khi chưa có bằng chứng. Nếu chỉ năm 1 bị trùng, lợi ích năm 1 từ 2,40 còn **2,00 tỷ**, giảm NPV thêm **0,40/1,10 ≈ 0,364 tỷ**.
4. Rà soát quyền theo kho, thiết bị và kết nối, dữ liệu tồn đầu kỳ, giao nhận/điều chuyển, tích hợp kho thuê ngoài, UAT, đào tạo, cutover, hỗ trợ và lịch lợi ích. Đề xuất thay đổi phải có tác động đến **scope, chi phí, thời gian, nguồn lực và lợi ích** để cấp thẩm quyền quyết định.

## 12. Checklist trước khi trình duyệt business case ERP

- [ ] Phương án cơ sở, lựa chọn thay thế, mục tiêu và ranh giới phạm vi đã được thống nhất.
- [ ] Kỳ xem xét, đơn vị tiền, giá danh nghĩa/thực, thuế, tỷ giá và tỷ lệ chiết khấu có quy ước rõ.
- [ ] Chi phí triển khai, nội lực, tích hợp, di chuyển dữ liệu, kiểm thử, đào tạo, cutover, vận hành, nâng cấp và hỗ trợ đã được rà soát.
- [ ] Dự phòng được giải thích và không cộng trùng với chi phí đã ước lượng.
- [ ] Lợi ích có KPI gốc, công thức, bằng chứng, thời điểm hưởng lợi và người chịu trách nhiệm.
- [ ] Lợi ích tiền tệ và lợi ích năng lực/quản trị được phân biệt; không cộng trùng giữa các nguồn lợi ích.
- [ ] Dòng tiền từng năm cộng đúng với TCO và lợi ích; NPV, BCR, ROI, hoàn vốn có định nghĩa thống nhất.
- [ ] Đã kiểm tra độ nhạy đối với lịch go-live, chi phí ban đầu, tỷ lệ hiện thực lợi ích và thuê bao.
- [ ] Ngân sách, nguồn lực, quyền phê duyệt, phiên bản baseline và cơ chế thay đổi được xác lập.
- [ ] Kế hoạch đo lợi ích 3/6/12 tháng và bàn giao chủ sở hữu sau go-live đã rõ ràng.

**Kết luận học tập:** Một business case ERP tốt phải nối được **vấn đề nghiệp vụ → phạm vi và phương án → chi phí toàn vòng đời → lợi ích có thể chứng minh → dòng tiền theo thời gian → điều kiện phê duyệt và đo lường sau go-live**. TCO cho biết doanh nghiệp phải trả bao nhiêu; phân tích lợi ích so với TCO cho biết giá trị dự kiến có đủ bù những khoản chi đó theo tiêu chí ra quyết định hay không.
