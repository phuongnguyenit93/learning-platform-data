# Tiêu chí thành công ở cấp dự án và cấp vận hành

## 1. Vì sao cần đánh giá thành công ở hai cấp?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, một ngày *go-live* thành công mới chứng minh hệ thống đã được đưa vào sử dụng tại một thời điểm; chưa đủ để chứng minh hoạt động kinh doanh đã ổn định hoặc khoản đầu tư ERP tạo ra kết quả mong đợi.

Cần phân biệt hai nhóm tiêu chí:

| Góc nhìn | Thành công **cấp dự án** | Thành công **cấp vận hành** |
|---|---|---|
| Câu hỏi chính | Có bàn giao được giải pháp đúng phạm vi, chất lượng và mức sẵn sàng đã cam kết không? | Khi đưa vào sử dụng, các bộ phận có vận hành được quy trình và đạt hiệu quả mong muốn không? |
| Kết quả cần chứng minh | Quy trình và chức năng hoạt động; dữ liệu được chuyển đổi và đối soát; tích hợp, kiểm soát, kiểm thử, đào tạo và kế hoạch chuyển đổi đạt yêu cầu. | Giao dịch hằng ngày thông suốt; số liệu đáng tin cậy; người dùng thực sự sử dụng ERP; dịch vụ ổn định; hiệu quả quy trình được cải thiện. |
| Thời điểm đo chủ yếu | Theo mốc thiết kế, cấu hình, kiểm thử, nghiệm thu và quyết định go-live. | Trong giai đoạn hỗ trợ tăng cường (*hypercare*) và các chu kỳ 30/60/90 ngày, tiếp tục theo dõi trong hoạt động thường kỳ. |
| Chủ thể xác nhận | Ban chỉ đạo dự án, quản lý dự án, chủ quy trình, nhóm nghiệp vụ, CNTT và các bên bàn giao. | Chủ quy trình, người quản lý vận hành, tài chính, CNTT hỗ trợ và chủ sở hữu lợi ích kinh doanh. |
| Rủi ro khi chỉ nhìn một cấp | Dự án có thể đúng hạn nhưng dữ liệu sai hoặc quy trình chưa được chấp nhận. | Hệ thống có thể chạy ổn định nhưng người dùng vẫn thao tác ngoài ERP, kết quả kinh doanh không cải thiện. |

Hai cấp liên quan chặt chẽ nhưng **không được đánh đồng**. Nghiệm thu dự án đánh giá các điều kiện bàn giao và trách nhiệm đã thống nhất. Đánh giá vận hành xác nhận kết quả trong thực tế sau khi người dùng đã xử lý đủ giao dịch và ít nhất một số chu kỳ nghiệp vụ. Một dự án có thể được nghiệm thu có điều kiện, đồng thời vẫn còn chỉ tiêu vận hành phải theo dõi và cải thiện; các điều kiện và trách nhiệm ấy phải được ghi rõ.

## 2. Thiết kế tiêu chí có thể đo và có thể nghiệm thu

Những câu như “ERP hoạt động tốt”, “nhân viên sử dụng thuận tiện”, “dữ liệu chính xác” không đủ để ra quyết định. Mỗi tiêu chí cần chỉ ra **điều gì được đo, đo trên tập dữ liệu nào, ngưỡng nào là đạt, đo khi nào, ai xác nhận và bằng chứng ở đâu**.

Một **phiếu định nghĩa tiêu chí** nên có các trường sau:

| Trường | Câu hỏi phải trả lời |
|---|---|
| Mã và mục tiêu | Tiêu chí gắn với mục tiêu hay rủi ro kinh doanh nào? |
| Phạm vi | Phân hệ, pháp nhân, kho, đơn vị, nhóm người dùng, luồng giao dịch nào được tính? |
| Định nghĩa chỉ số | Công thức, tử số, mẫu số, quy tắc tính giao dịch lỗi và ngoại lệ là gì? |
| Đường cơ sở (*baseline*) | Trước khi triển khai, chỉ số đạt bao nhiêu và lấy từ nguồn nào? |
| Ngưỡng chấp nhận | Bao nhiêu là đạt, sai số nào được cho phép, điều kiện nào bắt buộc đạt tuyệt đối? |
| Cửa sổ đo | Tại mốc UAT, trước go-live, 30 ngày đầu, kỳ đóng sổ thứ ba…? |
| Nguồn bằng chứng | Biên bản UAT, log tích hợp, báo cáo đối soát, số liệu ERP, hệ thống giám sát, phiếu hỗ trợ…? |
| Trách nhiệm | Ai thu thập, ai chịu trách nhiệm xử lý và ai có quyền xác nhận? |
| Xử lý khi không đạt | Chặn go-live, khắc phục rồi đo lại hay chấp nhận ngoại lệ có thời hạn? |

Tiêu chí nên tuân theo tinh thần **SMART**: cụ thể, đo được, khả thi, liên quan mục tiêu và có mốc thời gian. Đặc biệt, cần khóa phạm vi đo và baseline trước khi đánh giá để tránh thay đổi cách tính sau khi đã nhìn thấy kết quả.

**Ví dụ viết lại một tiêu chí mơ hồ:**

> Chưa đủ: “Di chuyển dữ liệu khách hàng chính xác.”
>
> Có thể nghiệm thu: “Trước quyết định go-live, 100% bản ghi khách hàng đang hoạt động thuộc phạm vi đã phê duyệt phải được tải hoặc có ngoại lệ được duyệt; không còn bản ghi trùng mã định danh chưa xử lý; các thuộc tính bắt buộc được kiểm tra theo báo cáo đối soát được chủ dữ liệu kinh doanh ký xác nhận.”

Các mức ngưỡng trong bài này chỉ là **ví dụ để học cách xây tiêu chí**. Dự án thực tế phải thỏa thuận ngưỡng dựa trên quy mô, rủi ro, năng lực vận hành, ràng buộc hợp đồng và quy định áp dụng; không sao chép những con số minh họa thành cam kết mặc định.

### 2.1. Phân biệt điều kiện chặn với chỉ số cải thiện

- **Điều kiện bắt buộc (*hard gate*):** Nếu không đạt thì không được đi qua cổng quyết định tương ứng. Ví dụ: chưa đối soát được số dư đầu kỳ trọng yếu, còn lỗi nghiêm trọng gây sai hạch toán hoặc chưa kiểm tra được khả năng phân quyền đối với giao dịch nhạy cảm.
- **Chỉ số định lượng có ngưỡng:** Có thể đo tỷ lệ kiểm thử đạt, mức sẵn sàng người dùng, thời gian xử lý giao dịch, tỷ lệ sử dụng ERP, thời gian đóng sổ. Cần quy định rõ số lượng mẫu và kỳ đo.
- **Chỉ số kết quả kinh doanh:** Phản ánh tác động sau triển khai như giảm thao tác nhập liệu lại, tăng độ chính xác tồn kho hoặc rút ngắn kỳ đóng sổ. Kết quả có thể chịu ảnh hưởng của cả chính sách, quy trình và điều kiện kinh doanh, nên phải xác định cách đối chiếu hợp lý.

Điểm tổng hợp KPI có thể giúp theo dõi tiến độ, nhưng **không được dùng điểm cao của chỉ số này để bù cho một điều kiện an toàn hoặc kế toán bắt buộc chưa đạt**.

## 3. Tiêu chí thành công cấp dự án: giao đúng và đủ điều kiện đưa vào sử dụng

### 3.1. Phạm vi nghiệp vụ và yêu cầu được kiểm soát

Tiêu chí trước tiên là giải pháp giải quyết được những quy trình đã nằm trong phạm vi phê duyệt. Bảng yêu cầu phải truy vết được từ mục tiêu kinh doanh đến thiết kế, cấu hình, kiểm thử và biên bản xác nhận. Kết quả khảo sát *fit–gap* phải phân loại rõ: dùng tính năng chuẩn, điều chỉnh quy trình, cấu hình, phát triển bổ sung hay hoãn sang giai đoạn sau.

Các điểm cần kiểm tra:

1. Có danh mục pháp nhân, đơn vị, phân hệ, quy trình, báo cáo và giao diện tích hợp trong phạm vi; nêu rõ các nội dung ngoài phạm vi.
2. Mỗi yêu cầu trọng yếu có chủ sở hữu nghiệp vụ, cách đáp ứng và ca kiểm thử liên quan.
3. Mọi chênh lệch ảnh hưởng đến quy trình trọng yếu đã được giải quyết hoặc có quyết định xử lý được cấp có thẩm quyền phê duyệt.
4. Yêu cầu thay đổi về phạm vi, lịch, chi phí hoặc rủi ro có lịch sử đánh giá tác động và phê duyệt.

Ví dụ: Nếu quy trình bán hàng đòi hỏi kiểm tra hạn mức công nợ trước khi giao hàng, ERP phải thực thi hoặc có cơ chế kiểm soát thay thế được phê duyệt. Chỉ trình diễn màn hình lập đơn hàng không chứng minh được toàn bộ yêu cầu.

### 3.2. Tiến độ, ngân sách và chất lượng bàn giao

Tiến độ nên được đánh giá theo **mốc có đầu ra được chấp nhận**, thay vì chỉ theo tỷ lệ công việc tự báo cáo. Các mốc điển hình gồm thống nhất thiết kế, hoàn tất cấu hình, kiểm thử tích hợp, UAT, diễn tập chuyển đổi và bàn giao. Ngân sách được so với **đường cơ sở đã phê duyệt và các thay đổi hợp lệ**, đồng thời nêu rõ các khoản còn phải chi sau go-live.

Một dự án hoàn thành sớm nhưng phải bỏ qua kiểm thử trọng yếu không thể được xem là thành công chỉ dựa trên tiến độ. Khi cần thay đổi lịch hoặc ngân sách để bảo vệ chất lượng, quyết định phải được ghi nhận cùng tác động và chủ thể phê duyệt.

### 3.3. Kiểm thử quy trình liên phòng ban và chất lượng giải pháp

Kiểm thử một màn hình đơn lẻ không đủ cho ERP. Cần kiểm tra luồng xuyên suốt, bao gồm giao dịch thông thường và ngoại lệ. Ví dụ:

```text
Mua hàng: Yêu cầu mua → Phê duyệt → Đơn mua → Nhận hàng
          → Hóa đơn nhà cung cấp → Công nợ phải trả → Thanh toán

Bán hàng: Đơn bán → Kiểm tra hạn mức → Xuất kho/Giao hàng
          → Hóa đơn → Công nợ phải thu → Thu tiền → Đối soát

Kho–Kế toán: Nhập/xuất/điều chuyển → Tồn kho → Giá vốn
             → Bút toán sổ cái → Báo cáo đối chiếu
```

Cần phân biệt:

- **SIT (*System Integration Testing*):** Xác minh hệ thống, các phân hệ và ứng dụng tích hợp trao đổi dữ liệu đúng về mặt kỹ thuật lẫn nghiệp vụ.
- **UAT (*User Acceptance Testing*):** Người đại diện nghiệp vụ xác nhận quy trình thực tế đáp ứng yêu cầu, gồm phân quyền, phê duyệt, ngoại lệ và đầu ra báo cáo.
- **Kiểm thử phi chức năng:** Hiệu năng ở tải dự kiến, khả năng phục hồi, sao lưu, bảo mật và tính liên tục của hoạt động khi thành phần liên quan gặp lỗi.

Kết quả phải có danh sách ca thử, dữ liệu thử, kết quả kỳ vọng, kết quả thực tế, bằng chứng, lỗi phát hiện và lần kiểm thử lại. Với ví dụ ngưỡng: **100% kịch bản nghiệp vụ trọng yếu phải đạt UAT** và không còn lỗi mức **P0/P1** đang mở trước quyết định go-live. P0/P1 cần được định nghĩa trước theo tác động; chẳng hạn P0 là gián đoạn toàn bộ hoạt động hoặc sai lệch nghiêm trọng không có phương án kiểm soát, P1 là ảnh hưởng lớn tới một luồng trọng yếu. Các lỗi mức thấp hơn chỉ được mang sang vận hành khi có người chịu trách nhiệm, thời hạn và giải pháp tạm được chấp thuận.

### 3.4. Tích hợp dữ liệu và tính toàn vẹn giao dịch

Một giao diện “kết nối thành công” vẫn có thể làm thất lạc hoặc nhân đôi giao dịch. Với từng tích hợp ERP–ngân hàng, hóa đơn điện tử, thương mại điện tử, vận chuyển, nhân sự hoặc ứng dụng khác, cần làm rõ:

| Nhóm kiểm tra | Bằng chứng cần có |
|---|---|
| Đúng nghiệp vụ | Ánh xạ trường, mã đơn vị, trạng thái, thuế, tiền tệ và quy tắc xác nhận đã được kiểm thử. |
| Đủ và không trùng | Có đối soát số lượng, giá trị và khóa giao dịch; yêu cầu gửi lại không tạo trùng khi thiết kế đòi hỏi xử lý lặp an toàn (*idempotency*). |
| Xử lý lỗi | Có hàng đợi hoặc cơ chế gửi lại, cảnh báo, nhật ký lỗi, quy trình sửa và phát lại giao dịch. |
| Độ trễ | Thời gian từ phát sinh đến khi giao dịch hợp lệ xuất hiện ở hệ thống đích đáp ứng nhu cầu nghiệp vụ. |
| Quyền sở hữu | Mỗi giao diện có đầu mối vận hành, phương thức theo dõi, thời gian xử lý và quy tắc đối soát. |

Ví dụ, một đơn hàng gửi lại vì mất kết nối phải được nhận đúng một lần về mặt kết quả nghiệp vụ. Nếu đơn hàng thất bại khi đồng bộ, bộ phận vận hành cần thấy được trạng thái và cơ chế xử lý, thay vì chỉ phát hiện khi khách hàng khiếu nại.

### 3.5. Di chuyển, làm sạch và đối soát dữ liệu

Di chuyển dữ liệu không kết thúc khi quá trình nhập tệp báo “thành công”. Cần định nghĩa riêng cho từng nhóm dữ liệu: danh mục khách hàng/nhà cung cấp/vật tư, số dư kế toán, tồn kho, công nợ, đơn hàng mở và dữ liệu lịch sử thuộc phạm vi. Các bước tối thiểu là xác nhận nguồn chuẩn, làm sạch, ánh xạ, tải thử, đối soát, xử lý sai khác rồi tải và kiểm tra tại thời điểm chuyển đổi thực tế.

Ba khía cạnh phải tách riêng:

1. **Đầy đủ:** Mọi bản ghi bắt buộc trong phạm vi được tải thành công hoặc có ngoại lệ được xác nhận; không âm thầm loại bỏ bản ghi thất bại.
2. **Chính xác:** Mã, đơn vị đo, chủ dữ liệu, liên kết và thuộc tính bắt buộc đúng; lấy mẫu kiểm tra theo rủi ro, không chỉ theo số lượng.
3. **Khớp số liệu:** Tổng giá trị, số dư, số lượng tồn kho và các nhóm công nợ được đối chiếu giữa nguồn và đích theo thời điểm chốt dữ liệu.

Với số dư trọng yếu, ngưỡng nghiệm thu nên là **không có chênh lệch chưa giải trình**; nếu có sai số do làm tròn, quy đổi hoặc giao dịch chờ, phải có quy tắc, báo cáo và chữ ký chấp thuận phù hợp. Không lấy tỷ lệ “99% bản ghi tải thành công” để bỏ qua sai lệch sổ cái.

Một mẫu báo cáo đối soát gồm: mã đối tượng, số lượng/giá trị nguồn, số lượng/giá trị đích, chênh lệch, nguyên nhân, cách xử lý, người kiểm tra và thời điểm xác nhận. Báo cáo phải dùng cùng mốc thời gian và cùng định nghĩa phạm vi để so sánh được.

### 3.6. Phân quyền, kiểm soát nội bộ và khả năng truy vết

Trước go-live cần kiểm tra vai trò theo công việc, nguyên tắc cấp quyền tối thiểu và **phân tách nhiệm vụ không tương thích** (*segregation of duties*, SoD). Chẳng hạn, một người không nên đồng thời tự tạo nhà cung cấp, sửa thông tin tài khoản thanh toán và tự phê duyệt chi trả mà không có kiểm soát bù trừ được chấp thuận.

Điều kiện nghiệm thu nên bao gồm ma trận vai trò được chủ quy trình duyệt, thử nghiệm tài khoản đại diện, nhật ký thao tác đối với giao dịch nhạy cảm, quy trình cấp/thu hồi quyền, tài khoản quản trị và cách xử lý ngoại lệ. Không nên đánh giá phân quyền chỉ bằng số vai trò đã cấu hình.

### 3.7. Sẵn sàng chuyển đổi và tiếp nhận vận hành

Kế hoạch *cutover* cần liệt kê thứ tự dừng hệ thống cũ, chốt giao dịch, sao lưu, tải dữ liệu, đối soát, kích hoạt tích hợp, xác nhận đầu ra và mở hệ thống cho người dùng. Phải chỉ rõ thời lượng, người thực hiện, điểm quyết định, điều kiện dừng và phương án quay lại hoặc khôi phục nếu chuyển đổi thất bại. Diễn tập trước go-live cần đo được thời gian thực tế và kiểm tra các điểm phụ thuộc.

Ngoài hệ thống, **con người và bộ máy hỗ trợ phải sẵn sàng**: danh sách người dùng theo vai trò, đào tạo đúng nhiệm vụ, tài liệu thao tác, người dùng chủ chốt (*key users*), kênh tiếp nhận sự cố, sơ đồ phân tuyến hỗ trợ, tài liệu cấu hình và tích hợp, kế hoạch bảo trì/sao lưu và quy trình bàn giao nhà cung cấp. Không thể dùng số buổi đào tạo để thay cho xác nhận người dùng thực hiện được giao dịch.

### 3.8. Scorecard dự án tham khảo

| Mã | Nhóm tiêu chí | Ví dụ điều kiện nghiệm thu | Bằng chứng và bên xác nhận |
|---|---|---|---|
| P01 | Phạm vi | 100% yêu cầu trọng yếu có truy vết đến giải pháp và ca kiểm thử; mọi gap trọng yếu đã có quyết định. | Ma trận yêu cầu, nhật ký fit–gap; chủ quy trình. |
| P02 | Mốc và chi phí | Các mốc nghiệm thu đạt; sai lệch lịch/ngân sách nằm trong phạm vi được ban chỉ đạo phê duyệt. | Kế hoạch cơ sở, báo cáo thay đổi; quản lý dự án và nhà tài trợ. |
| P03 | UAT/SIT | 100% luồng trọng yếu đạt; không còn lỗi P0/P1 đang mở. | Biên bản kiểm thử, sổ lỗi; chủ quy trình và kiểm thử. |
| P04 | Tích hợp | 100% giao diện trọng yếu qua các ca kiểm thử đầu cuối, khôi phục lỗi và đối soát đã thống nhất. | Log, kết quả SIT; CNTT và chủ hệ thống liên quan. |
| P05 | Dữ liệu | Đối soát các số dư trọng yếu không còn chênh lệch chưa giải trình; toàn bộ bản ghi bắt buộc được xử lý. | Báo cáo đối soát; tài chính và chủ dữ liệu. |
| P06 | Kiểm soát | Không còn xung đột phân quyền nghiêm trọng chưa có xử lý hoặc kiểm soát bù trừ được phê duyệt. | Ma trận quyền, biên bản thử vai trò; kiểm soát nội bộ và nghiệp vụ. |
| P07 | Cutover | Đã diễn tập, đáp ứng cửa sổ chuyển đổi và có phương án khôi phục được duyệt. | Kịch bản diễn tập, checklist; chỉ huy cutover. |
| P08 | Sẵn sàng người dùng | 100% vai trò trọng yếu được xác nhận khả năng thao tác; tổ chức hỗ trợ và tài liệu bàn giao hoàn tất. | Kết quả thực hành, biên bản bàn giao; nghiệp vụ và IT vận hành. |

Điều kiện P01–P08 được trình bày theo dạng mẫu. Hội đồng dự án phải chỉ rõ dòng nào là **điều kiện chặn**, dòng nào có thể nhận ngoại lệ và trường hợp nào phải đo lại. Các tiêu chí còn thiếu không mặc nhiên được xem là đạt.

## 4. Tiêu chí thành công cấp vận hành: dùng thật, chạy ổn và tạo giá trị

Sau go-live, trọng tâm chuyển sang giao dịch thực tế, chu kỳ vận hành và khả năng giải quyết sự cố. Cần thiết lập số liệu ban đầu theo giai đoạn, vì tỷ lệ lỗi trong vài ngày đầu thường khác giai đoạn đã ổn định. Các số liệu phải phân biệt **hệ thống có thể hoạt động**, **người dùng có sử dụng** và **doanh nghiệp có nhận được lợi ích**.

### 4.1. Tính sẵn sàng và hiệu năng của dịch vụ

Theo dõi thời gian ERP sẵn sàng trong giờ nghiệp vụ, thời gian đáp ứng của giao dịch trọng yếu, sự cố tích hợp, thời gian khôi phục và các đợt gián đoạn có kế hoạch. Công thức tham khảo:

\[
\text{Tỷ lệ sẵn sàng (\%)} = \frac{\text{Thời gian dịch vụ hoạt động trong kỳ đo}}{\text{Tổng thời gian dịch vụ phải sẵn sàng trong kỳ đo}} \times 100
\]

Phải quy định giờ dịch vụ, cách xử lý bảo trì có lịch, địa điểm đo, tiêu chí xác định một phút gián đoạn và cách xử lý khi chỉ một nhóm người dùng bị ảnh hưởng. Chẳng hạn, ngưỡng ví dụ là **≥ 99,5% trong giờ nghiệp vụ trong 30 ngày**; nó chỉ có ý nghĩa khi quy tắc tính được thống nhất trước.

### 4.2. Mức độ sử dụng và tuân thủ quy trình

**Đăng nhập không đồng nghĩa với sử dụng đúng.** Nên đo tỷ lệ giao dịch hợp lệ thuộc phạm vi thực sự được tạo, phê duyệt, xử lý và ghi nhận trong ERP, thay cho Excel hoặc hệ thống cũ; phân tách theo bộ phận và loại giao dịch.

\[
\text{Tỷ lệ giao dịch qua ERP} = \frac{\text{Giao dịch thuộc phạm vi được xử lý đúng quy trình trong ERP}}{\text{Tổng giao dịch thuộc phạm vi trong kỳ}} \times 100\%
\]

Ví dụ: 970 trong 1.000 đơn hàng thuộc phạm vi được xử lý đúng trên ERP cho tỷ lệ **97%**. Cần kiểm tra 30 giao dịch còn lại: giao dịch bị bỏ qua, xử lý ngoài hệ thống do lỗi, hay thuộc ngoại lệ được cho phép. Nếu chỉ đếm những đơn hàng đã hiện trong ERP ở cả tử và mẫu, chỉ số sẽ luôn gần 100% và che giấu việc làm ngoài hệ thống.

### 4.3. Chất lượng dữ liệu, đối soát và hiệu lực kiểm soát

Sau chuyển đổi, dữ liệu tiếp tục thay đổi qua nhập liệu, giao dịch và tích hợp. Cần theo dõi tỷ lệ dữ liệu thiếu/trùng/sai, độ khớp tồn kho, trạng thái đồng bộ giao dịch, các tài khoản treo và đối chiếu sổ phụ/sổ cái theo lịch. Những sai khác trọng yếu phải có người xử lý và hạn xử lý.

Ví dụ, nếu kiểm kê 1.000 dòng **SKU–vị trí kho** và 985 dòng có số lượng khớp theo chính sách sai số đã thống nhất thì độ chính xác theo số dòng là **98,5%**. Chỉ số này không tự phản ánh đúng độ lớn chênh lệch về giá trị; vẫn cần báo cáo riêng cho hàng giá trị cao hoặc chênh lệch vật chất.

Đánh giá kiểm soát vận hành cần xem tài khoản nghỉ việc có được thu hồi quyền đúng hạn không, có giao dịch bỏ qua luồng phê duyệt không, nhật ký truy vết có đủ cho kiểm toán không và ngoại lệ SoD có được giám sát không.

### 4.4. Chất lượng hỗ trợ và khả năng tự chủ

Trong *hypercare*, nên phân loại sự cố theo mức độ ảnh hưởng, đo thời gian phản hồi, thời gian khôi phục, số lỗi lặp lại và tỷ lệ yêu cầu được xử lý ở tuyến hỗ trợ nội bộ. Không gộp câu hỏi sử dụng thông thường với lỗi ngừng quy trình khi đánh giá chất lượng hệ thống.

Một hệ thống có nhiều yêu cầu hỗ trợ không nhất thiết kém ổn định nếu phần lớn là câu hỏi đào tạo trong tuần đầu. Ngược lại, số ticket ít có thể do người dùng quay lại thao tác thủ công mà không báo lỗi. Vì vậy cần đối chiếu ticket với log, phỏng vấn bộ phận và dữ liệu giao dịch.

Khả năng tự chủ bao gồm người trực hỗ trợ, hướng dẫn xử lý lỗi, lịch sao lưu/khôi phục, quy trình triển khai thay đổi, quyền truy cập công cụ giám sát và kênh chuyển sự cố cho nhà cung cấp khi cần. Việc đóng giai đoạn hỗ trợ tăng cường cần dựa trên điều kiện ổn định đã thỏa thuận, không chỉ vì đã hết số tuần dự kiến.

### 4.5. Hiệu quả quy trình và lợi ích kinh doanh

Chỉ số vận hành nên xuất phát từ **vấn đề ban đầu** mà ERP được chọn để giải quyết. Ví dụ:

| Quy trình | Vấn đề trước triển khai | Chỉ số kết quả có thể đo |
|---|---|---|
| Mua hàng đến thanh toán (*purchase-to-pay*) | Phê duyệt chậm, khó đối chiếu đơn mua–nhận hàng–hóa đơn. | Thời gian duyệt đơn mua, tỷ lệ hóa đơn khớp đủ chứng từ, số giao dịch nhập lại. |
| Bán hàng đến thu tiền (*order-to-cash*) | Đơn hàng chậm hoặc trạng thái giao hàng và công nợ không thống nhất. | Thời gian xử lý đơn, tỷ lệ đơn đúng hạn, số đơn bị chặn do dữ liệu sai, tỷ lệ thu hồi công nợ theo kỳ. |
| Kho và chuỗi cung ứng | Tồn kho sổ sách khác kiểm kê, khó truy nguồn chênh lệch. | Độ chính xác tồn kho theo số dòng và giá trị, thời gian đối soát, số lần điều chỉnh bất thường. |
| Tài chính–kế toán | Đối chiếu thủ công, đóng sổ kéo dài. | Số ngày làm việc để đóng sổ, số bút toán sửa sau đóng sổ, số sai khác chưa giải thích. |
| Quản trị và báo cáo | Báo cáo các phòng ban không nhất quán. | Thời gian phát hành báo cáo, tỷ lệ chỉ tiêu truy được về giao dịch nguồn, số lần sửa số liệu. |

Khi gán lợi ích cho ERP, cần kiểm tra thay đổi mùa vụ, sản lượng, nhân sự, chính sách và các cải tiến diễn ra đồng thời. Ví dụ thời gian đóng sổ giảm từ 8 xuống 5 ngày làm việc có thể là kết quả của cả hệ thống, quy trình đối soát mới và phân công trách nhiệm rõ ràng. Nên ghi nhận kết quả thực tế và những yếu tố ảnh hưởng thay vì khẳng định toàn bộ cải thiện do phần mềm.

### 4.6. Scorecard vận hành tham khảo

| Mã | Chỉ số và công thức/phạm vi | Ngưỡng minh họa | Tần suất và người sở hữu |
|---|---|---|---|
| O01 | Thời gian sẵn sàng của ERP trong giờ nghiệp vụ đã định nghĩa. | ≥ 99,5% theo kỳ 30 ngày. | Theo ngày và tổng hợp tháng; IT vận hành. |
| O02 | Tỷ lệ giao dịch thuộc phạm vi xử lý đúng quy trình trên ERP. | ≥ 95% sau 30 ngày. | Hằng tuần, đối chiếu nguồn nghiệp vụ; chủ quy trình. |
| O03 | Tỷ lệ dòng SKU–vị trí kho có số lượng khớp theo quy tắc kiểm kê. | ≥ 98% tại đợt kiểm đếm đã xác định. | Theo lịch kiểm kê; quản lý kho và tài chính. |
| O04 | Tình trạng đối soát các số dư và luồng giao dịch trọng yếu. | 100% chênh lệch trọng yếu được giải thích hoặc xử lý trong hạn đã duyệt. | Hằng ngày/kỳ đóng sổ; tài chính và chủ giao diện. |
| O05 | Thời gian khôi phục dịch vụ khi có sự cố mức P1. | ≤ 4 giờ cho mỗi sự cố trong phạm vi SLA minh họa. | Theo sự cố; IT vận hành và nhà cung cấp. |
| O06 | Tốc độ đóng sổ kế toán theo số ngày làm việc từ thời điểm chốt giao dịch. | Giảm từ baseline 8 ngày xuống ≤ 5 ngày vào kỳ đóng sổ thứ ba. | Mỗi kỳ đóng sổ; kế toán trưởng. |
| O07 | Tỷ lệ trường hợp phát sinh quyền không phù hợp hoặc bỏ qua phê duyệt trọng yếu chưa được xử lý. | 0 trường hợp nghiêm trọng còn tồn chưa có kiểm soát được duyệt. | Kiểm tra định kỳ; kiểm soát nội bộ và IT. |

Trong triển khai thực tế, các ngưỡng O01–O07 phải được đo trên **cửa sổ đủ đại diện**. Ví dụ O06 không thể kết luận khi hệ thống mới vận hành vài ngày và chưa kết thúc kỳ kế toán. Không nên tự động đánh dấu thất bại chỉ vì chưa đến kỳ đo; trạng thái thích hợp là **chưa đủ dữ liệu**.

## 5. Cổng quyết định từ dự án sang vận hành

ERP thường cần nhiều lần ra quyết định, mỗi lần dùng bằng chứng khác nhau. Một chuỗi kiểm soát dễ áp dụng:

```mermaid
flowchart LR
    A[Chốt phạm vi và baseline] --> B[Thiết kế, cấu hình, tích hợp]
    B --> C[Kiểm thử và đối soát]
    C --> D{Go / No-Go}
    D -- Chưa đạt --> E[Khắc phục và kiểm thử lại]
    E --> C
    D -- Đạt --> F[Cutover và go-live]
    F --> G[Hypercare và đo KPI thực tế]
    G --> H{Đủ điều kiện bàn giao vận hành?}
    H -- Chưa --> I[Gia hạn hỗ trợ, khắc phục, đo lại]
    I --> G
    H -- Đạt --> J[Vận hành thường kỳ và theo dõi lợi ích]
```

| Mốc quyết định | Câu hỏi phải được trả lời | Hồ sơ cần có |
|---|---|---|
| Nghiệm thu thiết kế/phạm vi | Đã thống nhất quy trình mục tiêu và giải pháp cho gap quan trọng? | Tài liệu thiết kế, ma trận yêu cầu, quyết định thay đổi. |
| Cho phép go-live (*Go/No-Go*) | Giao dịch trọng yếu, dữ liệu, tích hợp, phân quyền, người dùng và cutover có đủ an toàn? | UAT/SIT, đối soát, lỗi còn mở, kết quả diễn tập, đánh giá rủi ro, quyết định có chữ ký. |
| Kết thúc hypercare | Vận hành đã ổn định, sự cố có thể xử lý theo quy trình thông thường, người dùng có nơi tiếp nhận hỗ trợ? | Dashboard KPI, sổ sự cố, hướng dẫn khắc phục, biên bản chuyển giao trách nhiệm. |
| Đánh giá lợi ích sau triển khai | Chỉ số kinh doanh đã có dữ liệu thực, đạt mục tiêu hay cần hành động tiếp? | Báo cáo baseline–thực tế, giải thích chênh lệch, kế hoạch cải tiến có người sở hữu. |

Tại mỗi cổng nên có ba kết quả rõ ràng: **ĐẠT**, **CHƯA ĐẠT**, hoặc **ĐẠT CÓ ĐIỀU KIỆN** nếu quy chế cho phép. “Đạt có điều kiện” phải nêu ngoại lệ cụ thể, tác động, biện pháp giảm rủi ro, người chấp thuận, hạn xử lý và điều kiện kiểm tra lại. Với điều kiện chặn liên quan sai dữ liệu trọng yếu, an toàn hoặc quy trình không hoạt động, việc ký ngoại lệ không tự biến điều kiện chưa đạt thành đạt; phải tuân thủ cơ chế ra quyết định và giới hạn chấp nhận rủi ro đã thống nhất.

### Trách nhiệm xác nhận qua các giai đoạn

- **Nhà tài trợ/ban chỉ đạo:** Phê duyệt mục tiêu, phạm vi, ngân sách thay đổi và quyết định go/no-go ở mức thẩm quyền được giao.
- **Quản lý dự án:** Duy trì ma trận tiêu chí, hồ sơ rủi ro, bằng chứng và trạng thái đóng/mở các công việc.
- **Chủ quy trình nghiệp vụ:** Xác nhận thiết kế, kết quả UAT, khả năng thao tác và các chỉ số hiệu quả trong thực tế.
- **Tài chính/chủ dữ liệu:** Xác nhận chất lượng dữ liệu, số dư, công nợ, tồn kho và kết quả đóng sổ theo phạm vi trách nhiệm.
- **CNTT và nhà cung cấp:** Chứng minh cấu hình, tích hợp, hiệu năng, khả năng phục hồi; bàn giao tài liệu và quy trình hỗ trợ.
- **Bộ phận kiểm soát nội bộ/an toàn thông tin:** Đánh giá các rủi ro phân quyền, nhật ký giao dịch và kiểm soát liên quan.

Không nên giao cho duy nhất nhà cung cấp tự xác nhận tất cả KPI. Người chịu tác động nghiệp vụ cần được tham gia xác nhận bằng chứng, đặc biệt với UAT, đối soát và lợi ích vận hành.

## 6. Ví dụ xuyên suốt: triển khai ERP cho doanh nghiệp phân phối

Giả sử doanh nghiệp có **2 kho**, hoạt động mua hàng, bán hàng và kế toán, trước đây sử dụng nhiều bảng tính và phần mềm rời rạc. Phạm vi ERP mới gồm mua hàng, kho, bán hàng, công nợ, sổ cái và tích hợp với hệ thống hóa đơn điện tử. Doanh nghiệp đo thời gian đóng sổ trước dự án là **8 ngày làm việc**. Ban dự án đặt mục tiêu rút xuống **5 ngày làm việc** ở kỳ đóng sổ thứ ba sau go-live.

Doanh nghiệp thống nhất trước **hai bộ điều kiện độc lập**:

**Bộ A — trước go-live (dự án):** 25/25 luồng nghiệp vụ trọng yếu qua UAT; không còn lỗi P0/P1; số dư kế toán đầu kỳ và công nợ đối soát không còn chênh lệch chưa giải trình; mọi tích hợp trọng yếu được thử cả giao dịch thành công, lỗi và gửi lại; phương án cutover/khôi phục đã được diễn tập; chủ quy trình chấp nhận và ký biên bản.

**Bộ B — sau go-live (vận hành):** Tỷ lệ sẵn sàng trong giờ nghiệp vụ đạt ít nhất 99,5% theo 30 ngày; tỷ lệ giao dịch đúng quy trình qua ERP ít nhất 95% sau 30 ngày; tỷ lệ dòng SKU–vị trí kho khớp ít nhất 98% theo đợt kiểm kê; thời gian khôi phục mỗi sự cố P1 trong giới hạn đã thống nhất; thời gian đóng sổ không quá 5 ngày làm việc từ kỳ thứ ba.

Sau khi thực hiện, nhóm dự án có bằng chứng:

| Thời điểm | Kết quả quan sát | Đối chiếu tiêu chí |
|---|---|---|
| Trước go-live | 25/25 UAT trọng yếu đạt; lỗi P0/P1 mở bằng 0; số dư đầu kỳ khớp; diễn tập cutover đạt. | **ĐẠT** bộ điều kiện trước go-live, với giả định mọi nội dung khác của Bộ A cũng đạt và được ký xác nhận. |
| Ngày 1–30 | Tỷ lệ sẵn sàng trong giờ nghiệp vụ là 99,7%; 970/1.000 giao dịch thuộc phạm vi thực hiện đúng trên ERP (97%). | **ĐẠT** hai ngưỡng O01 và O02 minh họa. |
| Kiểm kê trong tháng đầu | 976/1.000 dòng SKU–vị trí kho khớp (97,6%). | **CHƯA ĐẠT** mục tiêu độ chính xác tồn kho 98%. |
| Kỳ đóng sổ thứ ba | Đóng sổ trong 6 ngày làm việc so với mục tiêu ≤ 5 ngày. | **CHƯA ĐẠT** chỉ số O06, dù đã cải thiện so với baseline 8 ngày. |

Kết luận phù hợp là: **dự án đã đáp ứng điều kiện go-live theo hồ sơ minh họa, nhưng chưa đạt đầy đủ mục tiêu vận hành**. Không thể lấy 99,7% khả dụng để bù cho tồn kho sai hoặc kỳ đóng sổ chưa đạt. Chủ kho và tài chính cần điều tra nguyên nhân chênh lệch (đơn vị đo, thời điểm ghi nhận, giao dịch tồn đọng, thao tác ngoài quy trình…), xác định hành động, thời hạn và đợt kiểm đếm lại. Nhóm kế toán cần phân tích bước đối soát nào còn thủ công hoặc chậm, sau đó đo lại ở kỳ đóng sổ tiếp theo. Chỉ tiêu nào chưa đến kỳ đo phải để trạng thái “chưa đủ dữ liệu”.

Ví dụ này cũng cho thấy **hai cách hiểu “hoàn thành” khác nhau**: đội dự án có thể kết thúc phần triển khai theo điều kiện hợp đồng đã thỏa thuận, trong khi trách nhiệm cải thiện vận hành vẫn còn mở và phải có chủ sở hữu tiếp nhận. Việc đóng dự án, kết thúc hỗ trợ tăng cường và xác nhận lợi ích là các quyết định có thể diễn ra ở những ngày khác nhau.

## 7. Tổ chức dashboard và hồ sơ nghiệm thu

Dashboard hữu ích khi có thể đi từ **mục tiêu → KPI → dữ liệu nguồn → hành động**. Với mỗi chỉ số, hiển thị baseline, mục tiêu, thực tế theo kỳ, màu trạng thái, người sở hữu và đường dẫn đến bằng chứng. Trạng thái tối thiểu nên gồm: **Đạt**, **Chưa đạt**, **Chưa đủ dữ liệu** và **Ngoại lệ đã duyệt**. Không gộp “chưa đủ dữ liệu” vào “đạt”.

Ví dụ một dòng theo dõi:

| Mã | Baseline | Mục tiêu | Thực tế | Kỳ đo | Trạng thái | Hành động và người sở hữu |
|---|---|---|---|---|---|---|
| O06 – Thời gian đóng sổ | 8 ngày làm việc | ≤ 5 ngày | 6 ngày | Kỳ thứ ba | Chưa đạt | Kế toán trưởng phân tích đối chiếu công nợ và bút toán chờ; đo lại kỳ sau. |

Một bộ hồ sơ đủ để bảo vệ quyết định thường có: biên bản chốt tiêu chí và baseline; ma trận yêu cầu–thiết kế–kiểm thử; biên bản UAT/SIT; báo cáo tải và đối soát dữ liệu; kết quả kiểm tra phân quyền; checklist và biên bản diễn tập cutover; danh sách lỗi/ngoại lệ; tài liệu và biên bản bàn giao; báo cáo KPI vận hành theo kỳ; quyết định nghiệm thu kèm người ký, thời gian và điều kiện.

Để tránh số liệu đẹp nhưng thiếu tin cậy, cần kiểm soát **mẫu số và thời điểm chốt dữ liệu**: đơn hàng bị xử lý ngoài ERP vẫn phải được tính khi đánh giá mức sử dụng; lỗi tích hợp được gửi lại không được xóa mất dấu vết; độ chính xác tồn kho phải kèm chính sách chọn mẫu; chỉ số đóng sổ phải dùng cùng cách xác định ngày bắt đầu/kết thúc giữa các kỳ.

## 8. Những sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Xem go-live là tiêu chí thành công duy nhất. | Hệ thống mở cho người dùng nhưng lỗi dữ liệu và quy trình còn tồn tại. | Đo riêng điều kiện go-live, ổn định vận hành và lợi ích sau triển khai. |
| Đặt mục tiêu “100% hoàn thành” nhưng không định nghĩa phạm vi. | Các bên hiểu khác nhau về tính năng, bản ghi, ca thử hoặc bộ phận được tính. | Chốt danh mục bắt buộc, ngoại lệ và quy tắc tính trước khi làm. |
| Chỉ báo cáo tỷ lệ trung bình. | Tỷ lệ cao che giấu một giao dịch tài chính trọng yếu bị sai. | Tách hard gate và mức nghiêm trọng; theo dõi chi tiết ngoại lệ. |
| Để nhà cung cấp tự đánh giá khả năng đáp ứng nghiệp vụ. | Có thể bỏ sót tình huống sử dụng thật và kiểm soát liên phòng ban. | Chủ quy trình thực hiện hoặc xác nhận UAT, dữ liệu và đầu ra. |
| Không có đường cơ sở trước triển khai. | Không chứng minh được mức cải thiện hoặc giải thích chênh lệch. | Thu thập baseline và thống nhất phương pháp đo từ giai đoạn khảo sát. |
| Chuyển hết lỗi và trách nhiệm cho đội hỗ trợ sau go-live. | Ticket tồn đọng, không ai chịu trách nhiệm cải tiến quy trình. | Ghi rõ người sở hữu, mức ưu tiên, hạn xử lý và ngưỡng kết thúc hypercare. |
| Dùng số đăng nhập để đánh giá mức độ áp dụng. | Người dùng có thể đăng nhập rồi tiếp tục vận hành bên ngoài ERP. | Đo giao dịch hoàn chỉnh, đúng quy trình và đối chiếu với nguồn độc lập. |

## 9. Cách áp dụng vào dự án thực tế

1. **Xuất phát từ vấn đề kinh doanh:** Xác định quy trình cần cải thiện và kết quả kỳ vọng, ví dụ giảm thời gian đóng sổ, giảm sai tồn kho hoặc hạn chế đơn hàng phải nhập lại.
2. **Lập bộ tiêu chí hai cấp:** Với từng mục tiêu, xác định bằng chứng nghiệm thu dự án và KPI kết quả vận hành; gắn mã, người sở hữu, thời điểm và nguồn dữ liệu.
3. **Khóa định nghĩa trước khi triển khai:** Phê duyệt baseline, mẫu số, ngưỡng, điều kiện chặn, cách xử lý ngoại lệ và thẩm quyền xác nhận.
4. **Đo tại các cổng quyết định:** Dùng UAT, đối soát, kiểm thử và cutover để quyết định go-live; dùng dữ liệu giao dịch và theo dõi dịch vụ để quyết định kết thúc hypercare.
5. **Đánh giá lợi ích theo kỳ:** So sánh thực tế với baseline, giải thích nguyên nhân và lập kế hoạch cải tiến khi chỉ tiêu chưa đạt; tiếp tục theo dõi các KPI vận hành sau khi dự án đã bàn giao.

**Điểm cần ghi nhớ:** Ở cấp dự án, thành công nghĩa là **giải pháp đúng phạm vi, được kiểm chứng và đủ điều kiện bàn giao an toàn**. Ở cấp vận hành, thành công nghĩa là **quy trình được sử dụng thực, dữ liệu đáng tin cậy, dịch vụ được duy trì và kết quả kinh doanh được đo lường**. Một hệ tiêu chí tốt phải giúp các bên đưa ra quyết định bằng chứng, chỉ rõ phần nào đã đạt, phần nào chưa đạt và ai sẽ xử lý tiếp.
