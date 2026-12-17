# Xác định điều kiện ký duyệt của đơn vị địa phương trước khi nhân rộng sang đợt kế tiếp

## 1. Vì sao cần cổng ký duyệt của đơn vị địa phương?

Trong **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khi triển khai cho nhiều pháp nhân, chi nhánh, nhà máy hoặc quốc gia, doanh nghiệp thường chia thành các đợt (*wave*). Một đơn vị đã triển khai trước có thể đóng vai trò thí điểm hoặc là đơn vị đầu tiên xác nhận mẫu giải pháp; kết quả của đơn vị đó ảnh hưởng trực tiếp đến thiết kế, kế hoạch và mức rủi ro của các wave sau.

**Ký duyệt của đơn vị địa phương (local sign-off)** là xác nhận chính thức của các chủ thể có thẩm quyền tại đơn vị rằng giải pháp, dữ liệu, quy trình, kiểm soát, nhân sự và phương án vận hành đã đáp ứng các điều kiện được thống nhất cho phạm vi của họ. Ký duyệt phải dựa trên bằng chứng có thể truy vết, nêu rõ phạm vi, thời điểm, phiên bản và các ngoại lệ còn tồn tại.

Trước khi nhân rộng, chương trình cần trả lời hai câu hỏi riêng:

1. **Đơn vị hiện tại đã sẵn sàng go-live và được phép đưa hệ thống vào vận hành chưa?** Đây là cổng *Go/No-Go* trước khi chuyển đổi.
2. **Đơn vị hiện tại đã chứng minh mô hình đủ ổn định và có thể lặp lại để dùng làm đầu vào cho wave tiếp theo chưa?** Đây là cổng *wave exit/replication readiness* sau go-live và giai đoạn ổn định.

Hai quyết định này không nên gộp thành một chữ ký. Một đơn vị có thể đủ điều kiện go-live nhưng chưa đủ thời gian vận hành để chứng minh độ ổn định, chưa đóng hết lỗi hoặc chưa hoàn tất bài học cần đưa vào mẫu triển khai chung. Ngược lại, một đơn vị có thể vận hành tốt nhưng vẫn còn một hạng mục hồ sơ cần hoàn thiện trước khi được coi là đã đóng wave.

**Nguyên tắc:** Không nhân rộng chỉ vì đã đến ngày dự kiến hoặc vì đơn vị đầu tiên đã bật hệ thống. Chỉ nhân rộng khi có đủ bằng chứng cho các điều kiện bắt buộc, các rủi ro còn lại được chấp nhận đúng thẩm quyền và năng lực triển khai wave tiếp theo đã sẵn sàng.

~~~~mermaid
flowchart TD
    A[Chốt tiêu chí và phạm vi địa phương] --> B[Design sign-off và chuẩn bị giải pháp]
    B --> C[SIT, UAT, dữ liệu, quyền và cutover rehearsal]
    C --> D{Local Go / No-Go}
    D -- No-Go --> E[Khắc phục và kiểm thử lại]
    E --> C
    D -- Go --> F[Go-live và hypercare]
    F --> G[Đo KPI, đối soát và bàn giao vận hành]
    G --> H{Đủ điều kiện wave exit?}
    H -- Chưa --> I[Đóng tồn đọng, ổn định và đo lại]
    I --> G
    H -- Đạt --> J[Rà soát template, bài học và nguồn lực]
    J --> K{Đủ điều kiện nhân rộng?}
    K -- Chưa --> L[Defer và hoàn tất điều kiện còn thiếu]
    L --> J
    K -- Đạt --> M[Phê duyệt chuẩn bị wave kế tiếp]
~~~~

## 2. Phân biệt các loại ký duyệt và phạm vi trách nhiệm

Một dự án nhiều đơn vị thường có nhiều cấp xác nhận. Cần ghi rõ ai xác nhận điều gì để tránh tình trạng một biên bản tổng quát bị hiểu thành chấp thuận mọi mặt.

| Loại xác nhận | Nội dung được xác nhận | Thời điểm điển hình |
|---|---|---|
| **Local design sign-off** | Quy trình To-Be, biến thể địa phương, cấu hình, báo cáo, tích hợp và yêu cầu bản địa hóa phù hợp với đơn vị. | Sau khảo sát, fit–gap và thiết kế chi tiết. |
| **Local UAT sign-off** | Người dùng địa phương đã kiểm thử các kịch bản trọng yếu và xác nhận kết quả nghiệp vụ đáp ứng yêu cầu. | Sau UAT và xử lý lỗi. |
| **Local go-live readiness sign-off** | Dữ liệu, quyền, kiểm soát, tích hợp, đào tạo, cutover, hỗ trợ và phương án dự phòng đủ điều kiện đưa hệ thống vào dùng. | Trước quyết định Go/No-Go. |
| **Local operational acceptance** | Đơn vị đã tiếp nhận trách nhiệm vận hành, hỗ trợ, giám sát và xử lý sự cố theo mô hình đã bàn giao. | Trong hoặc sau hypercare. |
| **Wave exit sign-off** | Các mục tiêu của wave đã đạt, tồn đọng được xử lý hoặc chuyển giao có kiểm soát, hồ sơ và bài học đã cập nhật. | Khi kết thúc giai đoạn ổn định. |
| **Replication/next-wave approval** | Mẫu giải pháp, phương pháp triển khai, năng lực hỗ trợ và các điều kiện dùng lại đã đủ tin cậy cho wave kế tiếp. | Sau khi xem xét kết quả của wave hiện tại. |

Local sign-off không thay thế trách nhiệm phê duyệt cấp chương trình. Đơn vị địa phương có thể xác nhận tính phù hợp nghiệp vụ và mức sẵn sàng tại nơi mình vận hành; ban chỉ đạo hoặc cấp quản trị chương trình quyết định việc chuyển wave, thay đổi baseline, ngân sách và mức rủi ro xuyên nhiều đơn vị. Các vấn đề thuộc pháp lý, thuế, kế toán, an toàn thông tin hoặc kiểm soát nội bộ phải được người có chuyên môn và thẩm quyền tương ứng xác nhận.

### 2.1. Ba lớp tiêu chí

- **Điều kiện chặn (hard gate):** Không đạt thì không được go-live hoặc không được nhân rộng. Ví dụ số dư trọng yếu chưa đối soát, kiểm soát truy cập quan trọng chưa hoạt động, hoặc yêu cầu tuân thủ bắt buộc chưa được xác nhận.
- **Điều kiện phải hoàn tất trước khi đóng wave:** Có thể không chặn vận hành nếu đã có kiểm soát tạm được phê duyệt, nhưng phải đóng trong thời hạn và có người chịu trách nhiệm. Ví dụ hoàn thiện một tài liệu hướng dẫn không trọng yếu.
- **Cơ hội cải tiến:** Không làm mất tính an toàn hoặc khả năng vận hành hiện tại, nhưng cần được đưa vào backlog hoặc chuẩn triển khai cho wave sau. Ví dụ tối ưu bố cục một báo cáo quản trị sau khi người dùng đã xác nhận số liệu đúng.

Không cộng điểm trung bình để bù một hard gate chưa đạt. Một dashboard có 95% tiêu chí màu xanh vẫn không thể hợp thức hóa việc chưa đối soát được số dư kế toán đầu kỳ.

## 3. Xây dựng bộ điều kiện ký duyệt từ đầu chương trình

Điều kiện ký duyệt cần được thống nhất **trước khi UAT và cutover**, không chờ đến sát ngày go-live mới hỏi đơn vị phải ký những gì. Mỗi wave nên dùng bộ tiêu chí chuẩn của chương trình, sau đó bổ sung phần áp dụng riêng cho pháp nhân, địa điểm hoặc thị trường.

### 3.1. Một tiêu chí tốt phải kiểm chứng được

Mỗi tiêu chí nên có các trường:

| Trường | Nội dung |
|---|---|
| Mã tiêu chí | Mã ổn định để liên kết với yêu cầu, test case và hồ sơ nghiệm thu. |
| Phạm vi áp dụng | Pháp nhân, kho, phân hệ, quy trình, loại giao dịch và người dùng liên quan. |
| Điều kiện đạt | Trạng thái hoặc ngưỡng phải thỏa mãn; định nghĩa rõ ngoại lệ. |
| Phương pháp kiểm tra | Quan sát, chạy thử, đối soát, lấy mẫu, phỏng vấn hay kiểm tra log. |
| Bằng chứng | Biên bản, báo cáo, kết quả test, ảnh chụp màn hình có ngữ cảnh, log hoặc tài liệu ký duyệt. |
| Chủ thể thực hiện và xác nhận | Người thu thập, chủ sở hữu nghiệp vụ, người kiểm tra độc lập và người ký. |
| Thời điểm/cửa sổ đo | Trước go-live, trong diễn tập, 30 ngày vận hành hoặc kỳ đóng sổ đã định nghĩa. |
| Phân loại | Hard gate, điều kiện đóng wave hoặc cải tiến. |
| Cách xử lý nếu không đạt | Chặn, khắc phục và đo lại, chấp nhận ngoại lệ có hạn, hoặc chuyển sang backlog. |

Ví dụ tiêu chí “dữ liệu đã sẵn sàng” là quá mơ hồ. Có thể viết thành: “Toàn bộ số dư đầu kỳ thuộc phạm vi tài khoản trọng yếu đã được đối chiếu giữa nguồn và ERP tại thời điểm chốt; không còn chênh lệch chưa giải trình; các sai lệch do thời điểm hoặc quy tắc chuyển đổi có bảng giải thích và chữ ký của chủ dữ liệu cùng người phụ trách tài chính.” Phạm vi tài khoản trọng yếu và thời điểm chốt phải được xác định trong kế hoạch của dự án.

### 3.2. Tách tiêu chí chung và tiêu chí địa phương

| Nhóm tiêu chí | Nội dung dùng chung | Phần địa phương cần xác nhận |
|---|---|---|
| Quy trình | Quy trình lõi, luồng phê duyệt, điểm kiểm soát, trạng thái giao dịch. | Quy định nội bộ, vai trò, ngưỡng, ngày làm việc, quy trình đặc thù của đơn vị. |
| Bản địa hóa | Cách quản lý đa tiền tệ, đa ngôn ngữ, lịch, định dạng và báo cáo hợp nhất. | Ngôn ngữ, tiền tệ chức năng, quy định thuế/hóa đơn/chứng từ và yêu cầu pháp lý áp dụng. |
| Dữ liệu | Chuẩn mã, mapping, nguyên tắc làm sạch, đối soát và kiểm soát chất lượng. | Nguồn dữ liệu tại chỗ, người sở hữu, độ đầy đủ và xác nhận số dư. |
| Tích hợp | Kiến trúc, chuẩn giao diện, bảo mật, retry, log và đối soát. | Hệ thống địa phương, ngân hàng, hóa đơn, logistics, nhà cung cấp và lịch kết nối. |
| Phân quyền | Mô hình vai trò chuẩn, nguyên tắc tối thiểu và SoD. | Danh sách người dùng, cơ cấu tổ chức, ủy quyền và trường hợp ngoại lệ. |
| Vận hành | Mô hình hỗ trợ, giám sát, backup, khôi phục, quản lý thay đổi. | Đội trực, lịch làm việc, đầu mối địa phương, ngôn ngữ hỗ trợ và SLA áp dụng. |

Một tiêu chí địa phương không được tự ý làm yếu tiêu chuẩn chung về bảo mật, dữ liệu hoặc kiểm soát. Nếu có xung đột giữa template toàn cầu và nghĩa vụ địa phương, phải có quyết định thiết kế và tuân thủ được ghi nhận; không xử lý bằng một thay đổi cấu hình không có hồ sơ.

## 4. Các nhóm điều kiện bắt buộc trước khi cho phép go-live

### 4.1. Quy trình và thiết kế nghiệp vụ đã được đơn vị xác nhận

Chủ quy trình địa phương phải xác nhận rằng quy trình đích phản ánh được hoạt động thực tế và trách nhiệm tại đơn vị. Cần kiểm tra:

- Phạm vi pháp nhân, đơn vị kinh doanh, kho, địa điểm, phân hệ và giao dịch được đưa vào wave.
- Luồng đầu cuối liên phòng ban: mua hàng đến thanh toán (*Procure-to-Pay*), bán hàng đến thu tiền (*Order-to-Cash*), ghi nhận đến báo cáo (*Record-to-Report*), kho, sản xuất hoặc quy trình khác thuộc phạm vi.
- Điểm phê duyệt, điều kiện chặn, xử lý ngoại lệ, hủy/điều chỉnh và quyền ủy nhiệm.
- Các biến thể địa phương đã có căn cứ, chủ sở hữu, điều kiện kích hoạt và quyết định phê duyệt.
- Báo cáo, biểu mẫu, chứng từ và KPI cần thiết để vận hành.

Ký thiết kế không có nghĩa mọi yêu cầu đã hoạt động đúng; nó xác nhận baseline nghiệp vụ để làm cơ sở cấu hình và kiểm thử. Các thay đổi sau đó phải đi qua quản lý thay đổi.

### 4.2. Bản địa hóa và tuân thủ địa phương

Với mỗi pháp nhân/quốc gia, cần kiểm tra các yêu cầu thực sự áp dụng, ví dụ:

- Ngôn ngữ giao diện, biểu mẫu, thông báo và tài liệu hướng dẫn.
- Đồng tiền giao dịch, đồng tiền hạch toán, tỷ giá, quy tắc làm tròn và quy đổi.
- Lịch làm việc, múi giờ, kỳ tài chính và cách xác định ngày giao dịch.
- Thuế, hóa đơn điện tử, chứng từ kế toán, lưu trữ hồ sơ và báo cáo theo quy định liên quan.
- Quy định về dữ liệu cá nhân, vị trí lưu trữ, truy cập, thời hạn lưu và chuyển dữ liệu qua biên giới nếu áp dụng.
- Mẫu chứng từ, chữ ký, luồng phê duyệt và nghĩa vụ báo cáo đặc thù.

Không giả định một mẫu cấu hình phù hợp với mọi quốc gia hoặc mọi pháp nhân. Người phụ trách thuế, kế toán, pháp chế, an toàn thông tin hoặc tư vấn đủ thẩm quyền tại địa phương phải xác nhận nội dung thuộc chuyên môn của họ. Nếu chưa có ý kiến bắt buộc, đó là khoảng trống cần xử lý trước khi chấp thuận phạm vi liên quan.

### 4.3. Dữ liệu chuyển đổi và đối soát

Đơn vị địa phương phải có bằng chứng về:

1. Nguồn dữ liệu chuẩn và người chịu trách nhiệm đối với khách hàng, nhà cung cấp, vật tư, tài khoản, kho, đơn hàng và các đối tượng liên quan.
2. Kết quả làm sạch, loại trùng, mapping mã và quy tắc chuyển đổi.
3. Các lần tải thử, lỗi tải, xử lý ngoại lệ và kết quả kiểm tra sau tải.
4. Đối soát số dư kế toán, công nợ, tồn kho, đơn hàng mở và các số liệu trọng yếu tại thời điểm chốt.
5. Quy trình xử lý giao dịch phát sinh giữa lần trích xuất cuối và thời điểm go-live.

Điều kiện hard gate thường bao gồm **không còn chênh lệch trọng yếu chưa giải trình** và có xác nhận của chủ dữ liệu/tài chính. Không dùng tỷ lệ tải thành công cao để bỏ qua một sai lệch số dư trọng yếu. Nếu có sai số được phép theo quy tắc làm tròn hoặc chuyển đổi, phải có căn cứ, bảng tính và người phê duyệt.

### 4.4. Tích hợp và luồng giao dịch đầu cuối

Kiểm tra các giao diện với ngân hàng, hóa đơn điện tử, hệ thống bán hàng, thương mại điện tử, kho vận, nhân sự hoặc ứng dụng địa phương trong phạm vi. Bằng chứng nên cho thấy:

- Mapping dữ liệu, mã trạng thái và quy tắc nghiệp vụ đã được xác nhận.
- Giao dịch thành công, thất bại, gửi lại, trùng lặp và xử lý ngoài thứ tự đã được thử.
- Log, cảnh báo, retry, đối soát và người xử lý lỗi đã sẵn sàng.
- Tần suất/độ trễ đáp ứng nhu cầu; hệ thống nguồn và đích có đầu mối hỗ trợ.
- Luồng liên phòng ban không bị đứt ở điểm bàn giao giữa hệ thống.

Một API trả mã thành công không chứng minh nghiệp vụ hoàn tất. Cần đối chiếu kết quả ở cả hai hệ thống, đặc biệt với tiền, số lượng, thuế, trạng thái giao hàng và bút toán.

### 4.5. Phân quyền và kiểm soát nội bộ

Đơn vị phải xác nhận ma trận vai trò và người dùng theo công việc, phạm vi tổ chức, nguyên tắc cấp quyền tối thiểu, quy trình cấp/thu hồi quyền, tài khoản quản trị, nhật ký kiểm toán và xung đột SoD.

Ví dụ: người tạo nhà cung cấp không đồng thời tự sửa tài khoản ngân hàng và phê duyệt thanh toán mà không có kiểm soát bù trừ được chấp thuận. Những ngoại lệ quyền phải có người phê duyệt, thời hạn, giám sát và bằng chứng. Kiểm tra cả người nghỉ việc/chuyển vị trí, tài khoản dịch vụ và quyền truy cập của đối tác.

### 4.6. SIT, UAT và lỗi còn mở

UAT cần do đại diện nghiệp vụ địa phương thực hiện trên các kịch bản thực tế, gồm cả luồng chuẩn, biến thể, giao dịch biên, trường hợp từ chối, dữ liệu thiếu và lỗi tích hợp. SIT cần chứng minh các phân hệ và hệ thống ngoài trao đổi dữ liệu đúng. Ngoài ra cần kiểm tra hiệu năng, sao lưu/khôi phục, bảo mật và tính liên tục theo mức rủi ro.

Trước go-live, các kịch bản trọng yếu phải đạt và không còn lỗi ở mức nghiêm trọng theo định nghĩa severity của chương trình. Ví dụ có thể quy định P0/P1 là lỗi chặn go-live; mức thấp hơn chỉ được tồn tại khi có giải pháp tạm, người sở hữu, hạn khắc phục và chấp thuận đúng thẩm quyền. Severity phải được định nghĩa trước theo tác động nghiệp vụ, tài chính, dữ liệu, bảo mật và khả năng phục hồi.

### 4.7. Người dùng, đào tạo và mức sẵn sàng thay đổi

Đào tạo phải gắn với vai trò và giao dịch thực tế. Bằng chứng có thể gồm danh sách người dùng theo vai trò, kết quả thực hành, key user, tài liệu địa phương, truyền thông, kênh hỗ trợ và kế hoạch cho người vắng mặt. Số buổi đào tạo không đủ để chứng minh người dùng có thể thực hiện nhiệm vụ.

Các bộ phận cần biết thời điểm chuyển đổi, thay đổi trong trách nhiệm, nơi tiếp nhận yêu cầu, cách xử lý giao dịch bị lỗi và người có quyền quyết định khi xảy ra tình huống bất thường.

### 4.8. Cutover, dự phòng và khả năng khôi phục

Kế hoạch cutover phải có thứ tự công việc, người thực hiện, thời lượng, điều kiện đầu vào, điểm xác nhận, cửa sổ dừng hệ thống cũ, backup, tải dữ liệu, đối soát, kích hoạt tích hợp và mở quyền. Cần diễn tập trên kịch bản đủ đại diện; ghi lại thời gian thực tế và vấn đề phát sinh.

Phải xác định tiêu chí **dừng hoặc rollback**, người có thẩm quyền ra quyết định, cách khôi phục dữ liệu và cách tiếp tục vận hành nếu cutover thất bại. Một kế hoạch chỉ có checklist go-live mà không có phương án khôi phục chưa đủ để chứng minh mức sẵn sàng.

### 4.9. Mô hình hỗ trợ và bàn giao vận hành

Trước go-live cần có đầu mối hỗ trợ địa phương và trung tâm, ma trận phân tuyến L1/L2/L3 nếu áp dụng, lịch trực, quy tắc ưu tiên sự cố, SLA, kênh liên hệ, danh sách liên hệ nhà cung cấp, runbook, hướng dẫn giám sát, backup/restore và quản lý thay đổi. Người vận hành phải được cấp quyền và được hướng dẫn thực hành.

## 5. Điều kiện ổn định và kết thúc wave trước khi nhân rộng

Đạt Go/No-Go chỉ cho phép bắt đầu vận hành. Trước khi dùng đơn vị đó làm cơ sở nhân rộng, chương trình cần xác nhận hoạt động thực tế trong một **cửa sổ quan sát đã thống nhất**. Cửa sổ có thể bao gồm các chu kỳ giao dịch và kỳ đóng sổ đại diện; thời lượng tùy độ phức tạp và chu kỳ nghiệp vụ, không áp dụng một số ngày cố định cho mọi đơn vị.

### 5.1. Ổn định dịch vụ và xử lý sự cố

- ERP và các tích hợp trọng yếu duy trì mức sẵn sàng theo mục tiêu đã phê duyệt trong cửa sổ đo.
- Không còn sự cố nghiêm trọng đang mở làm gián đoạn quy trình trọng yếu, gây sai dữ liệu hoặc làm mất kiểm soát.
- Sự cố mức thấp hơn có người chịu trách nhiệm, mức ưu tiên, thời hạn và giải pháp tạm được chấp thuận.
- Cơ chế giám sát, cảnh báo, backup, phục hồi và xử lý giao dịch lỗi hoạt động và có bằng chứng.
- Ticket được phân loại đúng; các vấn đề lặp lại có phân tích nguyên nhân gốc và hành động phòng ngừa.

Không kết luận ổn định chỉ vì số ticket thấp. Cần đối chiếu ticket với log, giao dịch bị xử lý ngoài ERP, phản hồi của key user và dữ liệu nghiệp vụ để phát hiện vấn đề không được báo cáo.

### 5.2. Hoàn tất các chu kỳ nghiệp vụ đại diện

Tùy phạm vi đơn vị, có thể yêu cầu chứng minh:

- Hoàn tất một hoặc nhiều chu kỳ mua hàng, bán hàng, kho và thanh toán.
- Đối chiếu công nợ, ngân hàng, hóa đơn và sổ cái.
- Hoàn tất kiểm kê hoặc đối soát tồn kho theo kế hoạch.
- Đóng kỳ kế toán đầu tiên hoặc chu kỳ tài chính đại diện.
- Chạy các báo cáo quản trị trọng yếu và truy vết được số liệu về giao dịch nguồn.

Nếu chưa đến kỳ đóng sổ hoặc chưa phát sinh giao dịch đặc thù, trạng thái đúng là **chưa đủ dữ liệu để xác nhận**. Có thể nhân rộng một phần khi phạm vi rủi ro đã được giới hạn và có quyết định riêng, nhưng không tuyên bố đã chứng minh đầy đủ một tiêu chí chưa được quan sát.

### 5.3. KPI vận hành và mức sử dụng ERP

KPI phải có baseline, mục tiêu, định nghĩa tử số/mẫu số, nguồn dữ liệu, cửa sổ đo và người sở hữu. Một số chỉ số thường dùng:

| Nhóm | Ví dụ KPI | Cách diễn giải |
|---|---|---|
| Sẵn sàng | Tỷ lệ thời gian dịch vụ hoạt động trong giờ nghiệp vụ. | Dùng cùng định nghĩa thời gian phải sẵn sàng và thời gian gián đoạn. |
| Áp dụng | Tỷ lệ giao dịch thuộc phạm vi được xử lý đúng quy trình trong ERP. | Tính cả giao dịch bị thực hiện ngoài hệ thống trong mẫu số. |
| Dữ liệu | Tỷ lệ dòng tồn kho khớp, số dư đối soát, số bản ghi thiếu/trùng. | Tách chênh lệch trọng yếu và sai số không trọng yếu. |
| Chất lượng | Tỷ lệ giao dịch phải sửa, số lỗi lặp lại, số giao dịch treo. | Phân tích theo nguyên nhân và quy trình. |
| Hiệu quả | Thời gian xử lý đơn, số ngày đóng sổ, tỷ lệ xử lý thẳng. | So với baseline và điều kiện kinh doanh tương đương. |
| Hỗ trợ | Thời gian phản hồi/khôi phục, ticket quá hạn, tỷ lệ chuyển tuyến. | Phân biệt câu hỏi đào tạo với sự cố gây gián đoạn. |

Mục tiêu KPI cần được chốt theo từng wave. Không dùng một ngưỡng minh họa của chương trình khác làm điều kiện bắt buộc nếu chưa xác định phù hợp với đặc thù đơn vị.

### 5.4. Hoàn tất chuyển giao và đóng tồn đọng

Trước wave exit, đơn vị phải nhận được tài liệu cấu hình và quy trình, danh mục giao diện, ma trận quyền, runbook, lịch backup, quy trình sự cố, hướng dẫn người dùng, danh sách lỗi còn lại và backlog cải tiến. Người sở hữu tại đơn vị phải xác nhận có khả năng vận hành hoặc có hợp đồng hỗ trợ tiếp tục.

Các tồn đọng cần được phân loại:

1. **Chặn nhân rộng:** có thể ảnh hưởng trực tiếp đến đơn vị tiếp theo hoặc mẫu lõi, ví dụ lỗi mapping dùng chung, lỗi phân quyền phổ biến, thiếu kiểm soát tích hợp.
2. **Chặn đóng wave hiện tại:** ảnh hưởng đáng kể đến trách nhiệm bàn giao hoặc KPI của đơn vị, nhưng có thể không liên quan wave khác.
3. **Có thể chuyển giao có kiểm soát:** lỗi thấp, có giải pháp tạm, chủ sở hữu và hạn hoàn tất rõ ràng.
4. **Cải tiến:** không ảnh hưởng tiêu chí nghiệm thu, được đưa vào backlog có ưu tiên.

Một lỗi cục bộ có thể không chặn đơn vị khác nếu được chứng minh là không ảnh hưởng template chung; nhưng phải có lý do và người phê duyệt. Ngược lại, lỗi tưởng như nhỏ ở một wave có thể ảnh hưởng tất cả wave nếu nằm trong cấu hình lõi.

## 6. Điều kiện chứng minh có thể nhân rộng sang wave kế tiếp

Ngoài việc đơn vị hiện tại vận hành ổn định, chương trình phải kiểm tra **khả năng tái sử dụng và khả năng triển khai của wave sau**. Kết quả của một đơn vị không tự động chứng minh mọi đơn vị khác có cùng điều kiện.

### 6.1. Template và thiết kế lõi đã được xác nhận

- Các quy trình lõi, business rule, vai trò chuẩn, cấu hình, tích hợp và mẫu báo cáo đã có phiên bản được duyệt.
- Biến thể địa phương được phân loại, có căn cứ, điều kiện kích hoạt và hướng dẫn cấu hình.
- Các lỗi hoặc thay đổi phát hiện trong pilot đã được đánh giá: sửa template chung, chỉ sửa tại chỗ hay mở CR.
- Có ma trận truy vết yêu cầu–thiết kế–cấu hình–test–bằng chứng để wave sau sử dụng.
- Tài liệu chỉ rõ phần nào có thể sao chép và phần nào bắt buộc khảo sát lại tại địa phương.

Không nhân bản toàn bộ cấu hình của một đơn vị sang đơn vị khác nếu chưa kiểm tra pháp nhân, tiền tệ, thuế, sơ đồ tài khoản, cơ cấu tổ chức, dữ liệu và giao diện tại nơi nhận.

### 6.2. Phương pháp triển khai và ước tính có thể lặp lại

Wave hiện tại cần ghi lại effort thực tế, thời gian chờ, số vòng sửa dữ liệu, số lần kiểm thử, lỗi phát sinh, thời lượng đào tạo, thời gian cutover và nguồn lực hypercare. So sánh với kế hoạch ban đầu để hiệu chỉnh ước tính cho wave kế tiếp.

Các template cần dùng lại gồm:

- Checklist khảo sát và fit–gap.
- Bộ câu hỏi xác nhận localization.
- Mẫu thiết kế To-Be và variant register.
- Mẫu migration, mapping, làm sạch và đối soát.
- Kế hoạch SIT/UAT, regression và severity.
- Checklist cutover, rollback, hypercare và bàn giao.
- Mẫu quyết định, risk/issue log, sign-off và báo cáo KPI.

Nếu phương pháp của wave hiện tại phụ thuộc quá nhiều vào một chuyên gia hoặc một người địa phương, cần khắc phục năng lực và tài liệu trước khi tăng tốc rollout.

### 6.3. Năng lực hỗ trợ wave tiếp theo

Kiểm tra program team, đối tác, key user, kiến trúc sư, chuyên gia dữ liệu, test manager và cutover lead còn đủ năng lực cho lịch wave kế tiếp không. Cần xác nhận booking, người dự phòng, thời gian overlap hypercare và hỗ trợ các đơn vị đã go-live.

Không rút chuyên gia khỏi wave hiện tại chỉ vì đã có chữ ký local sign-off nếu điều kiện kết thúc hypercare chưa đạt. Chương trình phải tránh tình trạng wave mới được khởi động nhưng wave cũ thiếu người xử lý lỗi.

### 6.4. Rủi ro xuyên đơn vị và khả năng mở rộng

Đánh giá xem mẫu giải pháp có hoạt động khi quy mô giao dịch, số người dùng, pháp nhân, múi giờ, ngôn ngữ, tiền tệ, kho và số giao diện tăng lên hay không. Cần kiểm tra các giới hạn hiệu năng, license, dung lượng, kết nối mạng, lịch batch, phân quyền đa pháp nhân và khả năng hỗ trợ.

Nếu pilot chỉ dùng một kho và một đồng tiền, không thể suy ra đã chứng minh các kịch bản đa kho/đa tiền tệ. Những điều kiện chưa được thử cần được ghi thành rủi ro và kế hoạch kiểm chứng trong wave kế tiếp trước khi mở rộng phạm vi liên quan.

## 7. Ma trận điều kiện ký duyệt và bằng chứng

Bảng sau là bộ khung tham khảo để xây checklist theo từng chương trình. Mỗi wave cần điều chỉnh phạm vi, ngưỡng và người ký; cột “loại gate” thể hiện cách xử lý khi không đạt.

| Mã | Điều kiện | Bằng chứng tối thiểu | Loại gate |
|---|---|---|---|
| L01 | Phạm vi, quy trình To-Be và biến thể địa phương được xác nhận. | Biên bản design sign-off, sơ đồ, variant register. | Hard gate trước go-live. |
| L02 | Yêu cầu bản địa hóa và tuân thủ thuộc phạm vi đã được người có thẩm quyền xác nhận. | Ý kiến chuyên môn, checklist pháp lý/thuế/kế toán và quyết định cấu hình. | Hard gate với yêu cầu bắt buộc. |
| L03 | Dữ liệu chủ, mapping và tải dữ liệu hoàn tất theo phạm vi. | Báo cáo migration, log lỗi, biên bản chủ dữ liệu. | Hard gate cho dữ liệu trọng yếu. |
| L04 | Số dư, công nợ và tồn kho trọng yếu được đối soát. | Báo cáo reconciliation, giải thích chênh lệch và chữ ký tài chính. | Hard gate. |
| L05 | Tích hợp trọng yếu hoạt động và có cơ chế xử lý lỗi. | SIT, log đầu-cuối, retry, đối soát. | Hard gate cho luồng bắt buộc. |
| L06 | Vai trò, quyền và SoD được kiểm tra. | Ma trận quyền, kết quả thử vai trò, ngoại lệ được duyệt. | Hard gate cho kiểm soát trọng yếu. |
| L07 | UAT/SIT của kịch bản trọng yếu đạt; không còn lỗi chặn. | Test result, defect log, retest evidence và UAT sign-off. | Hard gate. |
| L08 | Người dùng và đội hỗ trợ sẵn sàng. | Kết quả đào tạo/thực hành, roster, tài liệu, lịch trực. | Hard gate cho vai trò trọng yếu. |
| L09 | Cutover và rollback/khôi phục đã diễn tập. | Kịch bản, thời gian thực tế, checklist và người quyết định. | Hard gate. |
| L10 | Dịch vụ ổn định qua cửa sổ quan sát và KPI đạt mục tiêu đã duyệt. | Dashboard, log sự cố, dữ liệu giao dịch và báo cáo vận hành. | Hard gate trước wave exit, theo kỳ đo. |
| L11 | Tồn đọng được phân loại, có chủ sở hữu và thời hạn. | Defect/issue register, risk acceptance, backlog. | Hard gate với tồn đọng trọng yếu; phần khác theo hạn đóng wave. |
| L12 | Tài liệu và trách nhiệm vận hành đã bàn giao. | Handover pack, runbook, biên bản nhận bàn giao. | Hard gate trước đóng wave. |
| L13 | Template, phương pháp, bài học và nguồn lực cho wave kế tiếp sẵn sàng. | Replication pack, lessons learned, kế hoạch nguồn lực. | Hard gate trước quyết định nhân rộng. |

### 7.1. Quy tắc trạng thái tiêu chí

Mỗi tiêu chí nên có một trong các trạng thái:

- **PASS:** Có đủ bằng chứng và người có trách nhiệm xác nhận.
- **FAIL:** Không đáp ứng điều kiện; ghi rõ ảnh hưởng, hành động và hạn xử lý.
- **CONDITIONAL:** Chỉ được chấp nhận khi ngoại lệ nằm trong phạm vi được phép, có biện pháp kiểm soát, người phê duyệt, hạn hiệu lực và điều kiện đóng.
- **NOT APPLICABLE:** Không áp dụng cho phạm vi này, kèm lý do và người xác nhận.
- **PENDING EVIDENCE:** Chưa có bằng chứng hoặc chưa đến kỳ đo; không được coi là PASS.

Không để trống trạng thái. “Đã hoàn thành” trong kế hoạch công việc không thay thế trạng thái nghiệm thu; cần bằng chứng đúng với tiêu chí.

## 8. Thẩm quyền ký duyệt và cơ chế ra quyết định

### 8.1. Vai trò xác nhận

| Vai trò | Nội dung ký/xác nhận |
|---|---|
| **Local process owner** | Quy trình, vai trò, biến thể, UAT và mức sẵn sàng của bộ phận nghiệp vụ. |
| **Local finance controller/kế toán trưởng** | Số dư, công nợ, thuế, kỳ kế toán, đối soát và báo cáo tài chính trong phạm vi. |
| **Local data owner** | Chất lượng, mapping, quyền sở hữu và kết quả di chuyển dữ liệu. |
| **Local IT/security lead** | Tích hợp, tài khoản, quyền, SoD, giám sát, backup/restore và hỗ trợ kỹ thuật. |
| **Phụ trách pháp lý/thuế/tuân thủ địa phương** | Các nghĩa vụ pháp lý và localization thuộc chuyên môn, nếu áp dụng. |
| **Local business sponsor/country manager** | Xác nhận đơn vị đã sẵn sàng về tổ chức, nguồn lực và chấp nhận trách nhiệm vận hành theo thẩm quyền. |
| **Program manager/PMO** | Xác nhận hồ sơ, điều kiện chương trình, phụ thuộc, nguồn lực và khuyến nghị chuyển wave. |
| **Steering committee/program sponsor** | Quyết định Go/No-Go, wave exit/replication và chấp thuận rủi ro hoặc thay đổi vượt thẩm quyền địa phương. |

Người ký phải có quyền tương ứng với nội dung xác nhận. Ví dụ PM đối tác có thể xác nhận đã hoàn tất cấu hình theo SOW, nhưng không thể thay kế toán trưởng địa phương xác nhận số dư đầu kỳ. Một người có thể giữ nhiều vai trò nếu được phân quyền chính thức và không tạo xung đột kiểm soát.

### 8.2. Trình tự họp sign-off

1. PM wave gửi bộ hồ sơ trước thời hạn đã thống nhất, gồm checklist tiêu chí, trạng thái, bằng chứng, issue log và đề xuất quyết định.
2. Các chủ thể chuyên môn rà soát phần thuộc trách nhiệm; yêu cầu làm rõ nếu bằng chứng thiếu hoặc không đúng phiên bản.
3. PMO tổng hợp hard gate, tồn đọng, rủi ro còn lại, năng lực hỗ trợ và ảnh hưởng đến wave tiếp theo.
4. Cuộc họp sign-off xác nhận từng điều kiện; ghi rõ ý kiến khác nhau và người chịu trách nhiệm giải quyết.
5. Người có thẩm quyền quyết định **Go/No-Go**, **Wave Exit** hoặc **Approve/Defer Replication**; biên bản ghi ngày, phạm vi, phiên bản và điều kiện.
6. Sau cuộc họp, PMO cập nhật baseline, lịch, risk register và danh sách hành động; phân phối quyết định cho các wave liên quan.

### 8.3. Các quyết định có thể đưa ra

| Quyết định | Khi sử dụng | Hành động tiếp theo |
|---|---|---|
| **APPROVE** | Các hard gate đạt, bằng chứng đầy đủ và rủi ro còn lại nằm trong giới hạn. | Cho phép bước tiếp theo trong đúng phạm vi được phê duyệt. |
| **APPROVE WITH CONDITIONS** | Chỉ còn tồn đọng không thuộc hard gate hoặc có ngoại lệ được phép và kiểm soát đầy đủ. | Ghi điều kiện, chủ sở hữu, hạn, người chấp thuận và tiêu chí đóng. |
| **DEFER** | Chưa đủ bằng chứng, chưa đến kỳ đo, nguồn lực hoặc phụ thuộc chưa sẵn sàng. | Đặt ngày xem xét lại và danh sách điều kiện cần hoàn tất. |
| **REJECT/NO-GO** | Có hard gate không đạt hoặc rủi ro không thể chấp nhận. | Khắc phục, kiểm thử lại và trình quyết định mới. |

Một ngoại lệ không được dùng để bỏ qua yêu cầu pháp lý, an toàn, bảo mật hoặc kiểm soát trọng yếu khi chưa có căn cứ và thẩm quyền cho phép. Nếu quy định không cho phép miễn trừ, quyết định phải là khắc phục hoặc không go-live/không nhân rộng.

## 9. Ví dụ: đơn vị pilot ký duyệt trước khi triển khai wave tiếp theo

### 9.1. Bối cảnh giả định

Một doanh nghiệp phân phối triển khai ERP cho ba pháp nhân. Wave 1 là đơn vị A, được chọn làm pilot; Wave 2 là đơn vị B; Wave 3 là đơn vị C. Template chung gồm mua hàng, bán hàng, kho, công nợ và sổ cái. Đơn vị A có một kho, dùng đồng tiền VND và kết nối hóa đơn điện tử nội địa. Đơn vị B có thêm kho thứ hai và một quy trình kiểm soát hàng theo lô. Đơn vị C có yêu cầu báo cáo và đồng tiền giao dịch khác.

Các con số sau đây là **dữ liệu minh họa cho cách ra quyết định**, không phải ngưỡng chuẩn áp dụng cho mọi ERP.

### 9.2. Kết quả trước go-live của Wave 1

| Mã | Điều kiện | Kết quả giả định | Trạng thái |
|---|---|---|---|
| L01 | Quy trình và biến thể địa phương được ký. | Chủ quy trình đã ký To-Be; phạm vi và biến thể được ghi nhận. | PASS |
| L02 | Localization bắt buộc được xác nhận. | Kế toán và người phụ trách hóa đơn xác nhận cấu hình, mẫu và kiểm tra liên quan. | PASS |
| L03 | Migration dữ liệu hoàn tất. | 100% đối tượng dữ liệu bắt buộc được tải hoặc có ngoại lệ được duyệt; lỗi còn lại đã xử lý. | PASS |
| L04 | Đối soát số dư trọng yếu. | Không còn chênh lệch chưa giải trình ở số dư đầu kỳ và công nợ trong phạm vi. | PASS |
| L05 | Tích hợp trọng yếu. | Các luồng hóa đơn và ngân hàng thử thành công, thất bại, gửi lại và đối soát. | PASS |
| L06 | Quyền và SoD. | Các vai trò trọng yếu đã được thử; không còn xung đột nghiêm trọng chưa xử lý. | PASS |
| L07 | UAT/SIT. | Tất cả kịch bản trọng yếu đạt; không còn P0/P1 mở theo severity của chương trình. | PASS |
| L08 | Người dùng/hỗ trợ. | 100% vai trò trọng yếu được xác nhận đào tạo và có roster hỗ trợ. | PASS |
| L09 | Cutover/rollback. | Diễn tập đạt thời lượng và có biên bản phê duyệt. | PASS |

Giả sử tất cả bằng chứng được kiểm tra đúng phiên bản và ký bởi đúng thẩm quyền, Wave 1 có thể được đề xuất **GO**. Chữ ký này cho phép chuyển đổi trong phạm vi A; nó chưa tự động cho phép đóng wave hoặc nhân rộng sang B.

### 9.3. Kết quả sau giai đoạn hypercare

Sau cửa sổ quan sát 30 ngày đã được dự án lựa chọn cho ví dụ:

| Chỉ số | Mục tiêu minh họa | Thực tế | Đánh giá |
|---|---:|---:|---|
| Sẵn sàng trong giờ nghiệp vụ | ≥ 99,5% | 99,7% | Đạt |
| Giao dịch thuộc phạm vi xử lý đúng trên ERP | ≥ 95% | 97% | Đạt |
| Chênh lệch số dư trọng yếu chưa giải trình | 0 | 0 | Đạt |
| Lỗi P0/P1 đang mở | 0 | 0 | Đạt |
| Thời gian đóng sổ kỳ đầu | ≤ 5 ngày làm việc (mục tiêu ví dụ) | 6 ngày | Chưa đạt |
| Tài liệu runbook và bàn giao | Hoàn tất trước wave exit | Đã bàn giao 100% tài liệu bắt buộc | Đạt |

Kết luận: đơn vị A vận hành ổn định theo các chỉ số dịch vụ, giao dịch và dữ liệu, nhưng thời gian đóng sổ kỳ đầu chưa đạt mục tiêu. PMO cần phân tích nguyên nhân: có thể do lần đầu xử lý dữ liệu, bước đối chiếu thủ công hoặc năng lực nhân sự. Cần xác định đây là hard gate theo mục tiêu hợp đồng hay KPI cải tiến sau go-live; không tự đổi ngưỡng chỉ để được ký.

### 9.4. Quyết định nhân rộng sang Wave 2

Trước khi nhân rộng, nhóm chương trình rà soát khác biệt của B: có kho thứ hai và hàng quản lý lô. Template A chưa chứng minh đầy đủ các điều kiện này. Do đó:

- **Có thể tái sử dụng:** luồng O2C/P2P/R2R lõi, vai trò chuẩn, mapping chung, cách kiểm thử và runbook.
- **Cần thiết kế/kiểm thử bổ sung:** cấu hình đa kho, quản lý lô, điều kiện xuất kho, dữ liệu master SKU, tích hợp kho và kịch bản UAT liên quan.
- **Cần theo dõi từ Wave 1:** hành động rút ngắn đóng sổ và các cải tiến báo cáo; nếu nguyên nhân thuộc template chung thì sửa trước khi cấu hình Wave 2.
- **Điều kiện nguồn lực:** kiến trúc sư, chuyên gia dữ liệu và key user B phải có booking; đội hypercare của A còn đủ người cho đến khi bàn giao hoàn tất.

Giả sử ban chỉ đạo xác nhận thời gian đóng sổ 6 ngày là **cải tiến có kế hoạch**, không phải hard gate hợp đồng hay kiểm soát bắt buộc; có chủ sở hữu, hạn xử lý và cách đo lại ở kỳ tiếp theo. Các điều kiện còn lại đạt, và phần kho/lô của B đã có kế hoạch khảo sát, thiết kế, test và nguồn lực riêng. Khi đó có thể ra quyết định **APPROVE WITH CONDITIONS** để khởi động các hoạt động chuẩn bị của B, đồng thời chỉ cho phép cấu hình và go-live của B sau khi các điều kiện địa phương của B được nghiệm thu.

Nếu thời gian đóng sổ chưa đạt do lỗi template chung làm sai bút toán, hoặc B cần dùng cùng phần cấu hình đang có lỗi, phải **DEFER** việc nhân rộng cho đến khi khắc phục và kiểm thử lại. Không dùng kết quả tốt của các KPI khác để bù cho lỗi tài chính trọng yếu.

## 10. Mẫu biên bản local sign-off và wave exit

Một biên bản tốt phải giúp người đọc biết **ai ký, ký cho phạm vi nào, dựa trên phiên bản nào, quyết định cho phép điều gì và những điều kiện nào còn mở**.

### 10.1. Thông tin chung

| Trường | Nội dung cần điền |
|---|---|
| Chương trình/wave | Tên chương trình, số wave, đơn vị/pháp nhân và địa điểm. |
| Phạm vi ERP | Phân hệ, quy trình, kho, giao diện, loại giao dịch và nhóm người dùng. |
| Phiên bản baseline | SOW, thiết kế To-Be, cấu hình, test pack và checklist áp dụng. |
| Loại ký duyệt | Design, UAT, Go-Live Readiness, Operational Acceptance, Wave Exit hay Replication. |
| Thời điểm | Ngày ký, cửa sổ dữ liệu/KPI được đánh giá và mốc hiệu lực. |
| Tài liệu bằng chứng | Danh mục file, báo cáo, log, biên bản và người lưu trữ. |

### 10.2. Bảng kết quả điều kiện

| Mã tiêu chí | Trạng thái | Bằng chứng/tham chiếu | Tồn đọng/rủi ro | Chủ sở hữu | Hạn xử lý |
|---|---|---|---|---|---|
| L01 – Quy trình To-Be | [PASS/FAIL/CONDITIONAL/PENDING] | [Tài liệu và phiên bản] | [Nếu có] | [Tên/vai trò] | [Ngày] |
| L02 – Localization | [Trạng thái] | [Ý kiến chuyên môn] | [Nếu có] | [Tên/vai trò] | [Ngày] |
| L03/L04 – Dữ liệu | [Trạng thái] | [Migration/reconciliation] | [Nếu có] | [Chủ dữ liệu/tài chính] | [Ngày] |
| L05 – Tích hợp | [Trạng thái] | [SIT/log/đối soát] | [Nếu có] | [IT/interface owner] | [Ngày] |
| L06 – Quyền/SoD | [Trạng thái] | [Ma trận quyền/test] | [Nếu có] | [Security/control owner] | [Ngày] |
| L07 – UAT/SIT | [Trạng thái] | [Test report/defect log] | [Nếu có] | [Test lead/process owner] | [Ngày] |
| L08/L09 – Người dùng/cutover | [Trạng thái] | [Training/diễn tập] | [Nếu có] | [Local lead/cutover lead] | [Ngày] |
| L10–L13 – Ổn định/nhân rộng | [Trạng thái] | [KPI/handover/replication pack] | [Nếu có] | [PMO/operations] | [Ngày] |

### 10.3. Quyết định và chữ ký

~~~~text
Quyết định: [GO / NO-GO / WAVE EXIT / APPROVE REPLICATION /
             APPROVE WITH CONDITIONS / DEFER]

Phạm vi được chấp thuận:
  [Pháp nhân, phân hệ, quy trình, địa điểm, phiên bản]

Điều kiện còn mở và biện pháp kiểm soát:
  [Mã tồn đọng, rủi ro, chủ sở hữu, hạn và điều kiện đóng]

Giới hạn của quyết định:
  [Những nội dung chưa được xác nhận hoặc chưa đến kỳ đo]

Local process owner:       [Tên / chức danh / ngày]
Local finance/data owner:  [Tên / chức danh / ngày]
Local IT/security lead:    [Tên / chức danh / ngày]
Legal/compliance (nếu áp dụng): [Tên / chức danh / ngày]
Local sponsor:             [Tên / chức danh / ngày]
Program sponsor/CCB:       [Tên / chức danh / ngày]
~~~~

Không để chữ ký chung chung “đại diện đơn vị” nếu không xác định người đó đại diện cho nội dung nào. Chữ ký điện tử, quy trình phê duyệt trên hệ thống hoặc biên bản họp phải tuân thủ quy chế lưu trữ và thẩm quyền của doanh nghiệp.

## 11. Các sai lầm thường gặp khi ký duyệt trước nhân rộng

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ dựa vào việc go-live thành công. | Không biết hệ thống có ổn định qua chu kỳ nghiệp vụ hay không. | Tách Go/No-Go, operational acceptance, wave exit và replication approval. |
| Ký duyệt bằng một email tổng quát. | Không rõ phạm vi, bằng chứng, phiên bản và người chịu trách nhiệm. | Dùng checklist và biên bản có mã tiêu chí, tham chiếu cụ thể. |
| Để đối tác tự xác nhận tất cả tiêu chí. | Thiếu xác nhận độc lập của chủ nghiệp vụ, tài chính và IT địa phương. | Phân quyền người thu thập, người kiểm tra và người ký theo nội dung. |
| Dùng KPI trung bình để che lỗi trọng yếu. | Có thể nhân rộng khi số dư, quyền hoặc kiểm soát vẫn sai. | Tách hard gate khỏi KPI cải tiến; không bù trừ bằng điểm tổng. |
| Chấp nhận ngoại lệ không có hạn. | Workaround trở thành quy trình chính thức không được kiểm soát. | Ghi chủ sở hữu, biện pháp tạm, ngày hết hạn và tiêu chí đóng. |
| Dùng cấu hình pilot nguyên trạng cho mọi pháp nhân. | Bỏ sót localization, dữ liệu, thuế, tiền tệ và biến thể địa phương. | Tái sử dụng lõi, khảo sát và xác nhận delta của từng đơn vị. |
| Rút đội hỗ trợ ngay sau go-live. | Đơn vị hiện tại mất năng lực xử lý lỗi khi wave mới bắt đầu. | Chỉ kết thúc hypercare khi tiêu chí ổn định và bàn giao đạt. |
| Chưa ghi bài học và cập nhật template. | Wave sau lặp lại lỗi và ước tính sai. | Bắt buộc có lessons learned, change log và replication pack. |
| Cho phép nhân rộng dù nguồn lực chưa được xác nhận. | Wave mới khởi động nhưng không có chuyên gia/key user đúng thời điểm. | Kiểm tra booking, backup, môi trường và năng lực hỗ trợ trước quyết định. |

## 12. Checklist trước khi ký và trước khi nhân rộng

### Trước local Go-Live Readiness Sign-off

- [ ] Phạm vi và phiên bản thiết kế đã được đơn vị xác nhận.
- [ ] Các yêu cầu localization và tuân thủ bắt buộc đã có xác nhận chuyên môn.
- [ ] Dữ liệu chủ, dữ liệu giao dịch mở và số dư trọng yếu đã được tải/đối soát.
- [ ] Tích hợp trọng yếu đã kiểm thử đầu-cuối, lỗi, retry và đối soát.
- [ ] Vai trò, SoD, quyền quản trị và nhật ký đã được xác minh.
- [ ] SIT/UAT trọng yếu đạt; lỗi chặn được xử lý và retest.
- [ ] Người dùng chủ chốt, đào tạo, tài liệu và kênh hỗ trợ đã sẵn sàng.
- [ ] Cutover, backup, rollback/restore và người quyết định đã được diễn tập/xác nhận.
- [ ] Đơn vị có đội vận hành, roster hỗ trợ và quy trình sự cố.
- [ ] Tất cả hard gate có bằng chứng và người ký đúng thẩm quyền.

### Trước Wave Exit và Replication Approval

- [ ] Dịch vụ ổn định qua cửa sổ quan sát và chu kỳ nghiệp vụ đại diện.
- [ ] Không còn lỗi nghiêm trọng hoặc rủi ro trọng yếu chưa được xử lý.
- [ ] KPI vận hành được đo đúng định nghĩa, có baseline và giải thích chênh lệch.
- [ ] Đơn vị đã tiếp nhận runbook, quyền, tài liệu, hỗ trợ và trách nhiệm vận hành.
- [ ] Tồn đọng được phân loại: chặn nhân rộng, chặn đóng wave, chuyển giao có kiểm soát hoặc cải tiến.
- [ ] Bài học pilot và lỗi template chung đã được đánh giá, cập nhật vào replication pack.
- [ ] Biến thể địa phương có căn cứ, phiên bản, điều kiện áp dụng và chủ sở hữu.
- [ ] Wave tiếp theo đã xác nhận delta localization, dữ liệu, tích hợp, quy trình và kế hoạch kiểm thử.
- [ ] Nguồn lực, booking, backup, môi trường và hypercare cho các wave liên quan đã sẵn sàng.
- [ ] Ban có thẩm quyền đã ký quyết định nhân rộng trong đúng phạm vi và điều kiện.

## 13. Bài tập áp dụng và tự đối chiếu

### Tình huống

Một doanh nghiệp triển khai ERP cho nhiều pháp nhân. Wave 1 đã go-live và chạy được 3 tuần. Dashboard cho thấy hệ thống đạt mục tiêu sẵn sàng; không còn lỗi P0/P1. Tuy nhiên:

- Kỳ đóng sổ đầu tiên chưa hoàn tất vì còn một khoản chênh lệch công nợ chưa giải trình.
- Một số người dùng tiếp tục tạo đơn trên bảng tính rồi nhập lại ERP.
- Đơn vị đã ký UAT nhưng chưa bàn giao đầy đủ runbook xử lý lỗi giao diện.
- Wave 2 dự kiến có thêm một kho và cần quản lý số lô; Wave 1 chưa vận hành chức năng này.
- Chuyên gia dữ liệu đang được đặt lịch cho cả việc xử lý công nợ Wave 1 và migration Wave 2 trong cùng tuần.

Hãy trả lời:

1. Có thể kết luận Wave 1 đã đủ điều kiện wave exit và nhân rộng ngay không? Vì sao?
2. Những nội dung nào là hard gate cần xử lý trước khi đóng wave hoặc nhân rộng? Nội dung nào có thể là hành động cải tiến?
3. Wave 2 có thể dùng lại những thành phần nào của Wave 1 và phải kiểm chứng thêm những gì?
4. Ai cần xác nhận chênh lệch công nợ, mức sử dụng ERP, runbook và nguồn lực?
5. Nếu chưa đủ dữ liệu để ký replication approval, cần ghi trạng thái và kế hoạch tiếp theo ra sao?

### Gợi ý tự đối chiếu

1. **Chưa đủ căn cứ để kết luận wave exit/replication.** Chênh lệch công nợ chưa giải trình là rủi ro dữ liệu/tài chính trọng yếu; việc xử lý ngoài ERP và thiếu runbook cũng cần đánh giá tác động đến kiểm soát và khả năng vận hành.
2. Chênh lệch công nợ phải được chủ dữ liệu/tài chính giải trình và xác nhận trước khi coi đối soát đạt. Cần điều tra việc dùng bảng tính để xác định giao dịch ngoài hệ thống có làm thiếu dữ liệu hay không. Runbook thuộc hồ sơ bàn giao bắt buộc nếu quy định chương trình yêu cầu; thiếu runbook có thể chặn operational acceptance. Một tối ưu báo cáo không ảnh hưởng kiểm soát có thể đưa vào backlog.
3. Có thể dùng lại quy trình lõi, vai trò chuẩn, template test và phương pháp migration; phải thiết kế/kiểm thử bổ sung kho thứ hai, quản lý lô, dữ liệu SKU, mapping, phân quyền và đối soát liên quan. Không tuyên bố tính năng lô đã được chứng minh chỉ vì pilot không có lỗi.
4. Kế toán trưởng/chủ dữ liệu xác nhận công nợ; chủ quy trình bán hàng xác nhận giao dịch và mức áp dụng ERP; IT vận hành xác nhận runbook; resource owner và PMO xác nhận năng lực/booking; program sponsor quyết định nhân rộng theo thẩm quyền.
5. Đặt trạng thái **PENDING EVIDENCE** hoặc **DEFER**, ghi rõ dữ liệu cần hoàn tất, người chịu trách nhiệm, hạn, tiêu chí kiểm tra lại và cuộc họp quyết định tiếp theo. Không đánh dấu PASS cho tiêu chí chưa đến kỳ đo hoặc chưa có bằng chứng.

**Điểm cần ghi nhớ:** Local sign-off có giá trị khi xác nhận đúng phạm vi, đúng người và đúng bằng chứng. Trước khi nhân rộng, chương trình phải chứng minh đơn vị hiện tại đã đáp ứng các điều kiện bắt buộc, vận hành ổn định, tiếp nhận được trách nhiệm và để lại một bộ template/bài học có thể dùng lại. Wave tiếp theo vẫn cần xác nhận phần khác biệt địa phương, dữ liệu, nguồn lực và kiểm thử của chính mình; chữ ký của wave trước là cơ sở để nhân rộng có kiểm soát, không phải miễn trừ các cổng nghiệm thu của wave sau.
