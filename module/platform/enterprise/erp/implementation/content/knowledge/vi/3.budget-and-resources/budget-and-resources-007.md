# Theo dõi chi phí đã dùng, cam kết chi và dự báo hoàn thành

## 1. Mục đích của việc theo dõi ba lớp chi phí

Trong dự án **ERP_IMPLEMENTATION**, kiểm soát ngân sách không chỉ là cộng các hóa đơn đã thanh toán. Việc lựa chọn giải pháp, khảo sát chênh lệch (fit-gap), cấu hình quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ sau vận hành đều sử dụng nguồn lực ở những thời điểm khác nhau. Một khoản chi phí có thể đã phát sinh nhưng chưa được thanh toán; một hợp đồng có thể đã ký nhưng phần lớn công việc chưa thực hiện; một phần việc chắc chắn cần làm nhưng chưa đặt hàng.

Vì vậy, báo cáo quản trị dự án cần nhìn đồng thời ba lớp:

| Lớp theo dõi | Câu hỏi cần trả lời | Ví dụ triển khai ERP |
|---|---|---|
| **Chi phí đã dùng (Actual Cost – AC)** | Đến ngày khóa số, dự án đã tiêu thụ bao nhiêu giá trị nguồn lực và dịch vụ? | Công tư vấn được xác nhận, phần dịch vụ tích hợp đã thực hiện, công lao động nội bộ đã ghi nhận theo quy định. |
| **Cam kết chi còn mở (Open Commitments)** | Dự án đã có nghĩa vụ mua sắm hoặc thuê dịch vụ nào cho phần việc **chưa được tính vào AC**? | Phần giá trị còn lại của đơn đặt hàng hoặc hợp đồng tư vấn đã được phê duyệt. |
| **Ước tính chi phí còn cần thực hiện (Estimate to Complete – ETC)** | Từ ngày khóa số đến hoàn tất phạm vi hiện hành, tổng chi phí tương lai dự kiến là bao nhiêu? | Giá trị cam kết còn mở cộng phần công việc, giấy phép, hạ tầng và xử lý phát sinh dự kiến nhưng chưa cam kết. |

**Dự báo chi phí khi hoàn thành (Estimate at Completion – EAC)** ghép chi phí đã dùng với chi phí còn cần để trả lời câu hỏi quản trị quan trọng nhất: **Nếu tiếp tục thực hiện theo kế hoạch đang biết, tổng dự án có vượt ngân sách được duyệt hay không?**

Ba lớp này phải được theo dõi cùng phạm vi, cấu trúc công việc, đơn vị tiền tệ, mốc chốt số và nguyên tắc ghi nhận. Nếu không, các phép cộng có thể đúng về số học nhưng sai về ý nghĩa.

## 2. Thiết lập đường cơ sở ngân sách và phạm vi chi phí

Trước khi theo dõi biến động, cần thống nhất **Budget at Completion (BAC)**: tổng ngân sách được phê duyệt cho phạm vi công việc đang dùng làm cơ sở đánh giá. BAC phải có phiên bản và ngày hiệu lực. Kế hoạch chi phí nên được phân rã theo cấu trúc công việc (Work Breakdown Structure – WBS) hoặc các nhóm chi phí đủ chi tiết để đối chiếu với hợp đồng, nghiệm thu và giờ công.

### 2.1. Các nhóm chi phí thường gặp

| Nhóm chi phí | Thành phần điển hình | Câu hỏi kiểm soát |
|---|---|---|
| Khảo sát và thiết kế | Lựa chọn giải pháp, workshop, fit-gap, thiết kế quy trình mục tiêu. | Bao nhiêu đợt khảo sát; ai phải tham gia; số lần phê duyệt thiết kế? |
| Cấu hình, phát triển, kiểm soát truy cập | Cấu hình phân hệ, workflow, mở rộng, vai trò và quyền người dùng. | Phần nào chuẩn, phần nào tùy biến, điều kiện nghiệm thu ra sao? |
| Tích hợp | Thiết kế giao diện, API/tệp, middleware, kiểm thử và xử lý lỗi. | Số giao diện, số chiều dữ liệu, môi trường và đối tác phụ thuộc? |
| Dữ liệu | Làm sạch, ánh xạ, chạy thử migration, số dư mở và đối soát. | Bao nhiêu nguồn, bao nhiêu vòng thử, ai chịu công làm sạch dữ liệu? |
| Kiểm thử, đào tạo và chuyển đổi | SIT, UAT, kiểm thử phi chức năng, hướng dẫn sử dụng, diễn tập cutover. | Có ngân sách cho vòng chạy lại và người dùng chủ chốt không? |
| Go-live và hỗ trợ tăng cường | Điều phối chuyển đổi, trực hỗ trợ, xử lý lỗi, bàn giao vận hành. | Thời lượng và phạm vi hypercare được ký rõ chưa? |
| Phần mềm và hạ tầng | Phí giấy phép, thuê bao, môi trường thử nghiệm/sản xuất, lưu trữ và công cụ. | Phí một lần hay định kỳ; có khoản nào chỉ bắt đầu tính sau go-live? |
| Nguồn lực nội bộ và chi phí khác | Thời gian PM, key user, IT, kế toán; đi lại; nhà thầu phụ. | Giá trị lao động nội bộ có được đưa vào BAC và AC nhất quán không? |

Danh mục này là khung tham khảo, không phải mặc định mọi dự án đều bao gồm toàn bộ. Chỉ cộng những khoản nằm trong **phạm vi ngân sách đã duyệt**, theo cùng phương pháp hạch toán hoặc quản trị. Ví dụ, nếu thời gian key user nội bộ không được tính vào BAC thì không tự cộng riêng giờ công đó vào AC rồi kết luận vượt ngân sách; vẫn nên theo dõi sức chứa nguồn lực bằng chỉ tiêu riêng.

Các thỏa thuận cần xác định trước:

1. **Phạm vi và phiên bản:** những pháp nhân, phân hệ, đợt triển khai, dịch vụ bàn giao và thời hạn hỗ trợ nào thuộc BAC?
2. **Loại tiền và thuế:** VND hay ngoại tệ; có bao gồm VAT, thuế không được khấu trừ, phí chuyển đổi và chênh lệch tỷ giá không?
3. **Nguyên tắc chi phí:** dùng chi phí dồn tích quản trị hay dòng tiền thanh toán; các khoản mua phần mềm được phân loại tài sản hay chi phí theo chính sách tài chính?
4. **Dự phòng:** dự phòng cho rủi ro đã nhận diện nằm trong BAC/WBS hay được giữ ở khoản riêng; dự phòng quản lý ngoài baseline được xử lý theo quyền phê duyệt nào?
5. **Mốc thời gian:** báo cáo theo tuần/tháng, ngày chốt số, ngày bàn giao và quy tắc xử lý hóa đơn đến muộn.
6. **Đường cơ sở thay đổi:** một yêu cầu thay đổi chỉ làm tăng hoặc giảm BAC khi đã được phê duyệt theo cơ chế dự án.

**Lưu ý:** chi phí đã cam kết, chi phí kế toán, chi phí quản trị dự án và **tiền đã chi** có thể có thời điểm ghi nhận khác nhau. Nhóm dự án phải mô tả rõ cột nào dùng cho mục tiêu nào, thay vì đặt chung nhãn “đã chi”.

## 3. Xác định đúng chi phí đã dùng (AC)

AC là giá trị nguồn lực hoặc công việc đã được sử dụng đến ngày khóa số theo quy ước quản trị chi phí của dự án. Tùy chính sách doanh nghiệp, AC có thể lấy từ sổ kế toán, bảng công được phê duyệt, hồ sơ nghiệm thu dịch vụ hoặc bảng phân bổ nội bộ có đối chiếu.

Để ghi nhận một khoản AC, tối thiểu cần biết: **WBS, loại chi phí, nhà cung cấp/nhóm thực hiện, kỳ phát sinh, số tiền, tiền tệ, chứng từ nguồn, trạng thái xác nhận và người chịu trách nhiệm**.

### 3.1. Khác biệt giữa phát sinh, ghi nhận và thanh toán

Ví dụ đối với một hợp đồng tích hợp trị giá **1,0 tỷ đồng**:

- Công việc đã thực hiện, được chấp nhận và ghi nhận chi phí quản trị **0,4 tỷ**.
- Công việc còn phải cung cấp theo hợp đồng **0,6 tỷ**.
- Nhà cung cấp mới được thanh toán **0,2 tỷ** cho phần đã ghi nhận.

Nếu dùng cơ sở dồn tích quản trị, báo cáo cho thấy **AC = 0,4 tỷ**, **cam kết còn mở = 0,6 tỷ**, còn **tiền đã thanh toán = 0,2 tỷ**. Khoản phải trả 0,2 tỷ còn lại của phần đã thực hiện là nhu cầu tiền mặt, **không được cộng lại thành chi phí cần hoàn thành**.

Nếu hợp đồng đã được lập hóa đơn trước khi dịch vụ thực hiện, cần xem chính sách ghi nhận khoản trả trước và phần việc thực tế. Không mặc định toàn bộ giá trị hóa đơn hoặc giá trị đơn đặt hàng là AC.

Đối với lao động nội bộ, có thể tính:

\[
\text{Chi phí nhân sự đã dùng} = \sum (\text{giờ công hợp lệ} \times \text{đơn giá đầy đủ đã duyệt})
\]

Nếu quản trị bằng ngày công, áp dụng cùng quy tắc quy đổi giờ/ngày cho toàn dự án. Đơn giá đầy đủ có thể bao gồm lương và chi phí liên quan nếu phương pháp lập BAC đã sử dụng cách đó. Thời gian dự kiến trong kế hoạch nhân sự **không phải** giờ công đã dùng.

### 3.2. Kiểm tra chất lượng số AC

- Đối chiếu chi phí đã ghi nhận với mã dự án/WBS, kỳ kế toán và bảng công thực tế.
- Phát hiện hóa đơn trùng, ghi sai đơn vị, ghi sai kỳ, khoản chi chưa được phê duyệt hoặc chưa rõ chứng từ.
- Xử lý công việc đã hoàn tất nhưng chưa có hóa đơn theo quy tắc trích trước/ghi nhận quản trị, đồng thời ghi rõ mức độ chắc chắn.
- Giữ thống nhất cách xử lý thuế, tỷ giá, tài sản, phí thuê bao và phân bổ chi phí chung.
- Khóa **ngày chốt số** trên báo cáo; giao dịch điều chỉnh sau đó cần được giải thích trong kỳ kế tiếp.

Một con số AC đáng tin cậy cần truy ngược được tới chứng từ và cách tính, đồng thời đối chiếu được với dữ liệu tài chính trong giới hạn khác biệt đã thống nhất.

## 4. Theo dõi cam kết chi còn mở

**Cam kết chi** hình thành khi doanh nghiệp có nghĩa vụ đã được phê duyệt, ví dụ hợp đồng, statement of work (SOW), đơn đặt hàng (PO) hoặc lệnh dịch vụ được chấp thuận theo quy chế mua sắm. Chỉ phần giá trị **còn phải thực hiện và chưa được tính vào AC** mới được đưa vào cột *cam kết còn mở* để tính chi phí hoàn thành.

Với hợp đồng có giá trị chắc chắn, nguyên tắc tổng quát là:

\[
\text{Cam kết còn mở} =
\text{Giá trị nghĩa vụ được duyệt còn hiệu lực}
- \text{Phần nghĩa vụ đã chuyển sang AC}
- \text{Phần đã hủy/giải phóng}
\]

Công thức thực tế cần điều chỉnh theo cơ chế PO và hợp đồng: một hóa đơn tạm ứng không nhất thiết làm giảm phần việc chưa thực hiện, còn giá trị thanh toán chưa trả không phải phần cam kết mới.

### 4.1. Sổ cam kết chi tối thiểu

| Trường | Ý nghĩa |
|---|---|
| Mã hợp đồng/PO và WBS | Truy được đơn vị chịu chi phí và nghĩa vụ pháp lý. |
| Nhà cung cấp, hình thức giá | Trọn gói, theo thời gian/vật tư (T&M), thuê bao hoặc điều khoản khác. |
| Giá trị được duyệt, tiền tệ | Cơ sở hợp đồng và tỷ giá theo nguyên tắc báo cáo. |
| Phần đã ghi nhận AC | Trị giá dịch vụ, hàng hóa hoặc công đã được tính trong thực tế. |
| **Cam kết còn mở** | Phần việc còn phải thực hiện theo nghĩa vụ đã duyệt. |
| Mốc giao hàng/nghiệm thu | Gắn chi phí với tiến độ và điều kiện thanh toán. |
| Thay đổi hợp đồng và ngoại lệ | Gia hạn, giảm khối lượng, PO sắp hết hạn, phát sinh ngoài SOW. |

### 4.2. Những điểm dễ đếm trùng

| Tình huống | Cách xử lý để không tính trùng |
|---|---|
| PO trị giá 1,0 tỷ, 0,4 tỷ công việc đã ghi AC. | Đưa 0,4 vào AC và 0,6 vào cam kết còn mở; không cộng cả PO 1,0 vào dự báo tương lai. |
| Hóa đơn cho 0,4 tỷ đã ghi AC nhưng chưa thanh toán. | Giữ trong AC; theo dõi công nợ và dòng tiền riêng. |
| Một lần nhập dữ liệu nằm cả trong SOW chính và PO nhà thầu phụ. | Xác định ai thanh toán thực sự; tránh cộng hai lớp hợp đồng cho cùng chi phí. |
| Phát sinh ngoài hợp đồng chưa phê duyệt. | Ghi vào danh mục phát sinh và kịch bản dự báo nếu có khả năng thực hiện; không tự coi là cam kết được duyệt. |
| Hợp đồng T&M có trần chi tối đa. | Cam kết thực tế phụ thuộc nghĩa vụ trong hợp đồng; phần giờ công dự kiến cần phân biệt với mức trần chưa chắc sẽ sử dụng. |

**Không sử dụng “giá trị hóa đơn chưa thanh toán” làm định nghĩa cho cam kết còn mở.** Chỉ tiêu đó phục vụ kế hoạch dòng tiền/công nợ, còn cam kết còn mở ở đây phục vụ ước tính **chi phí của phần việc tương lai**.

## 5. Tính ETC, EAC và chênh lệch khi hoàn thành

Để lập dự báo dễ kiểm toán, tách ETC thành hai thành phần không chồng lặp:

- **Cam kết còn mở (Open Commitments):** phần công việc tương lai đã được đặt hàng/hợp đồng hóa.
- **Chi phí tương lai chưa cam kết (Uncommitted Forecast):** công việc còn lại chưa nằm trong cam kết, phần tăng công do chênh lệch, giấy phép/hạ tầng chưa mua, số vòng kiểm thử bổ sung hoặc chi phí dự kiến khác.

Khi đó:

\[
\begin{aligned}
ETC &= \text{Cam kết còn mở} + \text{Chi phí tương lai chưa cam kết}\\
EAC &= AC + ETC\\
VAC &= BAC - EAC\\
\text{Tỷ lệ dùng ngân sách} &= \frac{AC}{BAC}\times 100\%\\
\text{Chênh lệch dự báo \%} &= \frac{EAC-BAC}{BAC}\times 100\%
\end{aligned}
\]

Trong đó **VAC (Variance at Completion)** dương là dự kiến còn dư, âm là dự kiến vượt ngân sách. Khi sử dụng các công thức trên, dữ liệu phải bảo đảm **mọi chi phí tương lai dự kiến được tính đúng một lần**. Nếu mô hình ETC nhập trực tiếp một giá trị tổng đã bao gồm cam kết, không cộng cam kết lần thứ hai.

Các chỉ tiêu phục vụ những quyết định khác nhau:

- **AC/BAC** cho biết phần ngân sách đã ghi nhận; **không** chứng minh mức độ hoàn thành công việc.
- **AC + cam kết còn mở** cho biết chi phí đã ghi nhận và phần nghĩa vụ tương lai đã ràng buộc; **không** đại diện cho toàn bộ EAC nếu còn công việc chưa đặt hàng.
- **EAC so với BAC** cho biết xu hướng vượt/tiết kiệm của toàn bộ phạm vi hiện hành.
- **Xu hướng EAC qua các kỳ** cho biết vấn đề mới đã xuất hiện hoặc dự báo đang được điều chỉnh như thế nào.

### 5.1. Ví dụ tính nhất quán theo WBS

Giả sử một dự án triển khai ERP cho doanh nghiệp phân phối có **BAC = 10,0 tỷ đồng**, bao gồm dự phòng đã phân bổ vào các nhóm WBS. Đơn vị trong bảng là **tỷ VND**, chưa tính VAT; số liệu chỉ dùng để minh họa phương pháp. Tại ngày khóa báo cáo, PM và tài chính thống nhất:

| Nhóm WBS | BAC | AC đã dùng | Cam kết còn mở | Tương lai chưa cam kết | EAC |
|---|---:|---:|---:|---:|---:|
| Quản lý dự án, khảo sát và thiết kế | 1,6 | 1,0 | 0,3 | 0,4 | 1,7 |
| Cấu hình và quy trình nghiệp vụ | 2,2 | 0,9 | 0,8 | 0,6 | 2,3 |
| Tích hợp và phân quyền | 1,7 | 0,5 | 0,6 | 0,8 | 1,9 |
| Migration và đối soát dữ liệu | 1,6 | 0,4 | 0,5 | 0,7 | 1,6 |
| Kiểm thử và đào tạo | 1,4 | 0,3 | 0,3 | 0,8 | 1,4 |
| Cutover và hỗ trợ tăng cường | 1,5 | 0,1 | 0,6 | 0,7 | 1,4 |
| **Tổng** | **10,0** | **3,2** | **3,1** | **4,0** | **10,3** |

Phép tính:

\[
\begin{aligned}
ETC &= 3,1 + 4,0 = 7,1\text{ tỷ đồng}\\
EAC &= 3,2 + 7,1 = 10,3\text{ tỷ đồng}\\
VAC &= 10,0 - 10,3 = -0,3\text{ tỷ đồng}\\
\text{Dự báo vượt ngân sách} &= 0,3/10,0 = 3\%\\
\text{Ngân sách đã dùng} &= 3,2/10,0 = 32\%
\end{aligned}
\]

**Cách đọc:** mới ghi nhận 32% BAC nhưng đã dự báo sử dụng 103% BAC nếu hoàn thành theo kế hoạch hiện tại. Hai số này không mâu thuẫn: nhiều khối lượng tương lai chưa thực hiện vẫn phải tính vào dự báo.

Với dữ liệu minh họa này, nhóm **tích hợp và phân quyền** có EAC 1,9 tỷ so với BAC 1,7 tỷ, tức dự báo vượt 0,2 tỷ. Đó là tín hiệu để PM tìm nguyên nhân (giao diện bổ sung, thay đổi phân quyền, nhiều vòng sửa lỗi, đơn giá hoặc năng suất), kiểm chứng bằng lịch công việc còn lại và quyết định phương án xử lý. Không thể kết luận nguyên nhân chỉ từ số tổng.

### 5.2. Khi chỉ có số hóa đơn và PO

Giả sử một tháng tiếp theo, **0,2 tỷ** công việc trước đây thuộc cam kết còn mở được hoàn thành và chuyển sang AC; không có thay đổi phạm vi, giá hay ETC chưa cam kết.

| Chỉ tiêu | Trước ghi nhận | Sau ghi nhận |
|---|---:|---:|
| AC | 3,2 | 3,4 |
| Cam kết còn mở | 3,1 | 2,9 |
| Tương lai chưa cam kết | 4,0 | 4,0 |
| **EAC** | **10,3** | **10,3** |

EAC không đổi vì đây chỉ là **chuyển giá trị từ cam kết sang chi phí đã dùng**. Nếu báo cáo lại tăng EAC thêm 0,2 tỷ, cần kiểm tra khả năng đếm trùng trước khi kết luận vượt ngân sách mới.

## 6. Lập dự báo từ công việc còn lại và năng lực nguồn lực

ETC không nên chỉ là “BAC trừ AC”. Khi dự án có thay đổi yêu cầu, tái kiểm thử, lỗi dữ liệu hoặc thiếu người dùng chủ chốt, chi phí hoàn thành thực tế có thể cao hơn phần ngân sách chưa sử dụng. Phương pháp đáng tin cậy là **ước tính từ dưới lên (bottom-up)** theo đầu việc còn lại.

Với từng WBS:

1. Chốt khối lượng đã nghiệm thu hoặc xác nhận hoàn thành và lượng công việc còn lại.
2. Xác định đội chịu trách nhiệm, vai trò, năng suất thực tế, số vòng thử/đối soát, thời gian đợi và các phụ thuộc.
3. Tách phần đã nằm trong hợp đồng/PO còn mở khỏi phần cần mua thêm hoặc do nhân sự nội bộ đảm nhiệm.
4. Áp dụng đơn giá được duyệt, chi phí đi lại, môi trường, phí thuê bao và điều kiện hợp đồng tương ứng.
5. Đánh giá thay đổi đang đề xuất, rủi ro, khoản dự phòng và mức độ tin cậy; lập kịch bản khi chưa thể chốt.
6. Tổng hợp EAC theo cùng cơ sở như BAC, đối chiếu với tiến độ và cập nhật sau các mốc quan trọng.

Ví dụ, dự án còn **15 ngày công** của chuyên gia dữ liệu với đơn giá quản trị **12 triệu đồng/ngày**. Chi phí dự kiến cho phần việc đó là:

\[
15\times 12 = 180\text{ triệu đồng}
\]

Nếu dự báo cần thêm **5 ngày** để xử lý dữ liệu trùng, tác động chi phí là **60 triệu đồng**, với điều kiện 5 ngày này **chưa** được bao gồm trong hợp đồng/PO hoặc dự báo cũ. Nếu đã bao gồm, chỉ điều chỉnh khối lượng hoặc phân loại; không cộng thêm lần nữa.

### 6.1. Ước tính nguồn lực theo loại hợp đồng

| Hình thức | Cách dự báo chi phí còn lại | Rủi ro cần chú ý |
|---|---|---|
| Hợp đồng trọn gói | Phần giá hợp đồng chưa thực hiện và các thay đổi được chấp thuận hoặc dự báo phát sinh. | Phạm vi bàn giao chưa rõ, điều kiện nghiệm thu, phí ngoài hợp đồng. |
| Theo thời gian và nguồn lực (T&M) | Giờ/ngày công còn cần × đơn giá theo vai trò, cộng chi phí hợp lệ khác. | Tốc độ tiêu thụ giờ công, năng suất thực tế, trần giá trị hợp đồng. |
| Nội bộ doanh nghiệp | Năng lực còn cần × đơn giá nội bộ nếu đã đưa vào BAC; song song theo dõi số giờ và mức sẵn sàng. | Key user bị kéo về vận hành, UAT kéo dài, nhiều lần làm lại. |
| Thuê bao/phần mềm/hạ tầng | Số lượng, cấp phép, thời điểm kích hoạt và số tháng sử dụng thuộc kỳ dự án. | Phí kích hoạt sớm, môi trường song song, thuê bao sau mốc bàn giao. |
| Nhà thầu tích hợp hoặc dữ liệu | Giao diện/bộ dữ liệu còn lại, công sửa lỗi, kiểm thử và vòng đối soát theo cam kết. | Phụ thuộc hệ thống nguồn, thay đổi đặc tả, độ sạch dữ liệu. |

Ngân sách chi phí và **khả năng bố trí người** là hai góc nhìn bổ sung. Dự báo vẫn có thể nằm trong BAC nhưng không khả thi về lịch nếu chuyên gia tích hợp chỉ sẵn sàng 2 ngày/tuần trong khi đường găng cần 5 ngày/tuần. Vì thế, dự báo EAC phải được rà cùng kế hoạch nguồn lực và tiến độ, không tách rời.

### 6.2. Trường hợp áp dụng Earned Value Management

Nếu dự án có cách đo tiến độ khối lượng đáng tin cậy, có thể bổ sung **Planned Value (PV)**, **Earned Value (EV)** và **Cost Performance Index (CPI = EV/AC)** để đánh giá hiệu quả chi phí. Một cách dự báo tham khảo là:

\[
EAC_{\text{theo CPI}} = AC+\frac{BAC-EV}{CPI}
\]

Công thức này dựa trên giả định hiệu suất chi phí hiện tại tiếp tục cho phần việc còn lại, với **CPI > 0**. Nó phù hợp làm đối chứng, không thay thế dự báo bottom-up khi còn các cam kết hợp đồng, thay đổi giải pháp hoặc công việc bất thường. Không suy EV trực tiếp từ tỷ lệ ngân sách đã tiêu hay tỷ lệ ngày đã trôi qua.

## 7. Lập dự báo theo thời gian, rủi ro và kịch bản

EAC là tổng dự báo; ban điều hành còn cần biết **chi phí dự kiến xảy ra khi nào**. Cần phân bổ AC, cam kết còn mở và dự báo chưa cam kết theo tháng hoặc tuần, nhất là quanh mốc kiểm thử tích hợp, UAT, migration rehearsal, cutover, go-live và hypercare.

Phân biệt hai lịch:

- **Lịch chi phí:** thời kỳ dịch vụ/nguồn lực được tiêu thụ, dùng theo dõi EAC và đối chiếu ngân sách.
- **Lịch tiền mặt:** thời kỳ doanh nghiệp thanh toán theo mốc hợp đồng, thời hạn công nợ, phí thuê bao hoặc tạm ứng, dùng dự báo dòng tiền.

Một hợp đồng có thể tạo chi phí trong tháng 3 nhưng thanh toán vào tháng 4; vì vậy không lấy dòng tiền thay cho tiến độ tiêu thụ ngân sách.

### 7.1. Cập nhật dự báo theo độ tin cậy

Nên gắn mỗi khoản ETC với giả định và mức chắc chắn: đã có hợp đồng, đã được báo giá, ước tính khối lượng từ nhóm chuyên môn, hay chỉ là rủi ro chưa đủ dữ kiện. Những khoản chưa phê duyệt cần được thể hiện tách bạch khỏi chi phí đã cam kết; mức rủi ro cao phải được quản trị bằng quyết định có chủ sở hữu.

Tiếp tục ví dụ BAC 10,0 tỷ và EAC cơ sở 10,3 tỷ:

| Kịch bản độc lập | Giả định | EAC | Chênh lệch với BAC |
|---|---|---:|---:|
| Tốt hơn | Tối ưu số vòng kiểm thử/nguồn lực giúp giảm 0,2 tỷ so với dự báo cơ sở. | 10,1 tỷ | +0,1 tỷ (1%) |
| **Cơ sở hiện tại** | Thực hiện các hạng mục còn lại theo ước tính đã rà soát. | **10,3 tỷ** | **+0,3 tỷ (3%)** |
| Bất lợi | Cần thêm 0,5 tỷ để xử lý lỗi liên phòng ban so với cơ sở. | 10,8 tỷ | +0,8 tỷ (8%) |

Đây là **ba phương án thay thế nhau**, không cộng ba EAC hoặc cộng thêm rủi ro đã nằm trong kịch bản cơ sở. Nếu dùng xác suất để tính dự báo kỳ vọng, phải có căn cứ cho xác suất và bảo đảm các tình huống không bị đếm hai lần.

**Đường cơ sở BAC** chỉ thay đổi khi có quyết định phê duyệt phù hợp. Nếu phát sinh 0,5 tỷ chưa được phê duyệt nhưng được đánh giá có khả năng phải thực hiện để đạt phạm vi, cần thể hiện rõ trong dự báo/kịch bản và báo cáo thay đổi; không tự nâng BAC để làm biến mất cảnh báo vượt ngân sách.

## 8. Chu kỳ cập nhật và mẫu báo cáo điều hành

### 8.1. Dòng dữ liệu và điểm kiểm soát

~~~text
BAC được duyệt + kế hoạch WBS/nguồn lực
                 |
                 v
   Khóa số kỳ báo cáo và đối chiếu dữ liệu
          /            |             \
         v             v              v
   AC thực tế     Cam kết còn mở   Công việc còn lại
   /ghi nhận      theo hợp đồng   + ước tính chưa mua
          \            |             /
           \           v            /
            ------ ETC & EAC -------
                       |
                       v
             Đối chiếu BAC, xu hướng,
              rủi ro và nguồn lực
                       |
                       v
             Quyết định / cập nhật kế hoạch
~~~

**Hằng tuần hoặc trước mốc lớn**, PM theo dõi tốc độ sử dụng nguồn lực, tiêu hao hợp đồng, phát sinh và nguy cơ trễ. **Hằng tháng**, PM phối hợp tài chính/mua sắm khóa AC, rà cam kết, cập nhật ETC, EAC và trình quyết định. Nhịp thực tế tùy quy mô dự án, nhưng mỗi báo cáo phải có ngày khóa và phiên bản.

Báo cáo điều hành ngắn có thể trình bày:

| Nội dung | Cách thể hiện |
|---|---|
| Thông tin cơ sở | Tên dự án, phiên bản BAC, kỳ báo cáo, loại tiền, quy tắc VAT/tỷ giá. |
| Tổng quan ngân sách | BAC, AC, cam kết còn mở, chưa cam kết, ETC, EAC, VAC, % dự báo vượt/dư. |
| Diễn biến | EAC kỳ trước, EAC kỳ này, phần thay đổi và nguyên nhân. |
| Các WBS đáng chú ý | Nhóm vượt/dư dự báo lớn; giải thích bằng phạm vi, khối lượng, đơn giá, lịch hoặc năng suất. |
| Nguồn lực và tiến độ | Năng lực nhân sự còn lại, mốc quan trọng, hiệu ứng của chậm trễ lên ETC. |
| Quyết định cần ban hành | Phương án tiết giảm, điều chỉnh nguồn lực, change request, mua sắm hoặc dùng dự phòng. |
| Hồ sơ đối chiếu | Liên kết sổ AC, hợp đồng/PO, dự báo công việc còn lại và biên bản quyết định. |

Ví dụ, nếu EAC kỳ trước là **9,8 tỷ** và kỳ này là **10,3 tỷ**, báo cáo phải giải thích **+0,5 tỷ** theo nguồn phát sinh thực tế, như mở rộng kiểm thử tích hợp, chênh lệch công làm sạch dữ liệu hoặc cập nhật đơn giá. Việc ghi “do chi phí tăng” không giúp người phê duyệt lựa chọn giải pháp.

### 8.2. Ngưỡng cảnh báo và phân quyền

Có thể thỏa thuận các ngưỡng cảnh báo theo giá trị tuyệt đối, tỷ lệ phần trăm hoặc tác động tới mốc quan trọng. Ví dụ **ngưỡng cảnh báo nội bộ 3% BAC** có thể kích hoạt yêu cầu PM giải trình, trong khi phê duyệt thay đổi ngân sách thuộc sponsor/ban chỉ đạo theo điều lệ dự án. Con số 3% chỉ là **ví dụ**, không phải chuẩn bắt buộc cho mọi dự án.

Tình huống cần trình sớm dù giá trị chưa vượt ngưỡng:

- Nguồn lực trọng yếu không sẵn sàng trước UAT, cutover hoặc go-live.
- Hợp đồng tích hợp sắp hết trần giờ công trong khi còn lỗi chặn.
- Vượt phạm vi ở những hạng mục liên quan bảo mật, phân quyền, đối soát dữ liệu hoặc tuân thủ.
- Phải kéo dài môi trường song song, phí thuê bao, hợp đồng hỗ trợ vì trễ chuyển đổi.
- Phát sinh mới có thể ảnh hưởng tiêu chí nghiệm thu hoặc giới hạn hợp đồng.

Người giữ ngân sách chịu trách nhiệm quyết định trong phạm vi phân quyền; PM tổng hợp dự báo và tác động; chủ quy trình, IT, dữ liệu, mua sắm và tài chính cung cấp bằng chứng chuyên môn. Khi cần bổ sung phạm vi hoặc tiền, thực hiện **change control** và ghi riêng **ngân sách gốc, thay đổi đã phê duyệt, BAC hiện hành và EAC** để có thể giải thích lịch sử.

## 9. Tình huống quản trị trong triển khai ERP

### Tình huống A — Cam kết trông lớn nhưng EAC không tăng

Đối tác tích hợp đã ký PO 1,0 tỷ. Sau khi nghiệm thu 0,4 tỷ, báo cáo mới thấy AC tăng 0,4 tỷ trong khi cam kết mở giảm đúng 0,4 tỷ. Nếu công việc chưa cam kết không đổi, EAC giữ nguyên. PM xác minh trạng thái nghiệm thu và PO, thay vì báo “phát sinh vượt dự toán” chỉ vì AC tăng.

### Tình huống B — Dự toán chưa cam kết tăng vì dữ liệu xấu

Sau vòng nạp thử, nhóm migration phát hiện mã hàng trùng, dữ liệu khách hàng thiếu mã số thuế cần kiểm tra và số dư công nợ chưa khớp. Data lead lượng hóa công việc làm sạch và đối soát thêm, dự báo giờ công, người chịu trách nhiệm và mốc hoàn thành. PM so sánh với phần việc **đã nằm trong hợp đồng và ETC cũ** trước khi điều chỉnh ETC chưa cam kết. Nếu chi phí bổ sung do thay đổi phạm vi, mở change request; nếu do rủi ro thực hiện trong phạm vi cũ, xử lý theo cơ chế rủi ro, trách nhiệm hợp đồng và ngân sách dự phòng được phê duyệt.

### Tình huống C — Tiến độ trễ tạo chi phí dù khối lượng không đổi

UAT kéo dài một tháng làm phát sinh thêm phí môi trường kiểm thử, duy trì đội hỗ trợ và thời gian của key user. Khối lượng cấu hình có thể không đổi, nhưng ETC tăng do **thời gian duy trì nguồn lực**. Báo cáo cần chỉ rõ khoản tăng, tháng phát sinh và phương án rút ngắn vòng sửa lỗi, tránh coi trễ lịch là vấn đề độc lập với ngân sách.

### Tình huống D — Thay đổi được duyệt làm tăng BAC

Giả sử EAC là 10,3 tỷ và ban chỉ đạo sau thẩm định chính thức phê duyệt **tăng BAC thêm 0,3 tỷ** để thực hiện phần việc bổ sung, thì BAC hiện hành trở thành 10,3 tỷ; nếu EAC không đổi, VAC hiện hành là 0. Tuy nhiên, so với **BAC gốc 10,0 tỷ**, dự án vẫn có chênh lệch +0,3 tỷ. Cả hai góc nhìn phải được giữ trong báo cáo để tránh việc cập nhật baseline che khuất lịch sử quyết định.

## 10. Sai sót phổ biến cần tránh

| Sai sót | Vì sao gây lệch | Cách ngăn ngừa |
|---|---|---|
| Lấy số tiền đã thanh toán làm AC. | Thanh toán có thể sớm hoặc muộn hơn thời điểm thực hiện. | Thống nhất cơ sở ghi nhận; theo dõi dòng tiền ở cột riêng. |
| Cộng toàn bộ PO và toàn bộ AC cùng hợp đồng. | Phần đã ghi nhận AC bị đếm lại. | Theo dõi phần PO còn mở sau khi chuyển giá trị đã thực hiện sang AC. |
| Tính ETC bằng BAC trừ AC trong mọi trường hợp. | Bỏ qua công phát sinh, năng suất thay đổi và khối lượng còn thiếu. | Dự báo từ công việc còn lại và dữ kiện hiện tại. |
| Dùng % ngân sách đã dùng làm % hoàn thành. | Không đo sản phẩm bàn giao hoặc tiến độ nghiệp vụ. | Theo dõi milestone, khối lượng nghiệm thu hoặc EV có cơ sở. |
| Ghi giờ công nội bộ vào AC nhưng loại khỏi BAC. | Phát sinh vượt ngân sách giả tạo do khác phạm vi tính. | Quy định rõ chi phí và nguồn lực nào thuộc baseline. |
| Gộp rủi ro, dự phòng và phát sinh vào một khoản. | Dễ đếm trùng và khó xác định người phê duyệt. | Gắn từng khoản ETC với giả định, mức chắc chắn, WBS, dự phòng và quyết định. |
| Không cập nhật ETC sau vòng SIT/UAT hoặc migration. | Dự báo không phản ánh việc làm lại và số vòng kiểm thử bổ sung. | Rà soát tại mọi cổng kiểm soát và sau biến cố lớn. |
| Tự tăng BAC theo EAC khi có nguy cơ vượt. | Mất dấu vết thay đổi và trách nhiệm giải trình. | Chỉ thay BAC khi được duyệt; ghi riêng EAC và lịch sử thay đổi. |

## 11. Checklist thực hành cho PM và chủ ngân sách

Trước khi gửi báo cáo, rà soát:

- [ ] BAC có phiên bản được duyệt, phạm vi WBS rõ ràng, cùng loại tiền, thuế và quy tắc ghi nhận với AC/ETC.
- [ ] AC có ngày khóa số, tài liệu nguồn, phân loại đúng WBS và được đối chiếu với tài chính, bảng công hoặc hồ sơ nghiệm thu.
- [ ] Cam kết còn mở phản ánh nghĩa vụ tương lai chưa tính trong AC; đã loại phần hủy và xử lý đúng tạm ứng/công nợ.
- [ ] Phần ETC chưa cam kết dựa trên công việc còn lại, năng lực nguồn lực, đơn giá và tiến độ đã cập nhật.
- [ ] Không đếm trùng AC, PO, nhà thầu phụ, dự phòng và công phát sinh.
- [ ] EAC, ETC, VAC và tỷ lệ biến động được tính đúng; báo cáo rõ WBS gây vượt/dư dự báo.
- [ ] Có dự báo theo tháng và kế hoạch dòng tiền riêng, nhất là khi cần thanh toán theo mốc.
- [ ] Các rủi ro về dữ liệu, tích hợp, bảo mật, UAT, cutover và hypercare đã được đánh giá tác động chi phí.
- [ ] Đã xác định người quyết định, biện pháp xử lý, hạn hoàn thành và change request khi cần thay đổi ngân sách.
- [ ] Lưu lịch sử BAC gốc, BAC được điều chỉnh, EAC qua các kỳ, bằng chứng và quyết định liên quan.

**Ghi nhớ:** đối với quản trị ngân sách và nguồn lực ERP, câu hỏi không dừng ở “đã chi bao nhiêu”. PM phải xác định **đã dùng bao nhiêu, còn ràng buộc phải chi bao nhiêu, còn cần thêm bao nhiêu và tổng chi phí sẽ là bao nhiêu khi đạt đủ điều kiện nghiệm thu**. Báo cáo đáng tin cậy là báo cáo cho thấy cả phép tính, nguồn dữ liệu, rủi ro, người chịu trách nhiệm và quyết định tiếp theo.
