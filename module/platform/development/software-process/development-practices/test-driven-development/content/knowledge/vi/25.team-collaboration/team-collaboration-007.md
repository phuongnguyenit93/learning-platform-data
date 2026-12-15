# Đánh giá lợi ích qua tốc độ phản hồi, lỗi hồi quy và khả năng thay đổi

Test-Driven Development (TDD) và lập trình theo cặp thường được kỳ vọng giúp nhóm phát triển phần mềm an toàn hơn và phản hồi nhanh hơn. Tuy nhiên, chỉ áp dụng Red–Green–Refactor hoặc tăng số lượng kiểm thử chưa đủ để kết luận nhóm đã làm việc hiệu quả hơn. Cần quan sát kết quả trong công việc thực tế: nhóm mất bao lâu để nhận phản hồi, có bao nhiêu lỗi hồi quy lọt qua, và việc thay đổi hành vi hiện có trở nên dễ hay khó hơn.

Trong module **Thực hành Test-Driven Development theo chu trình Red–Green–Refactor**, đánh giá lợi ích giúp nhóm biết kỹ thuật đang hỗ trợ mục tiêu nào, phần nào còn tốn chi phí và cần điều chỉnh cách cộng tác ra sao. Bài viết này xây dựng cách đo ba nhóm kết quả: tốc độ phản hồi, lỗi hồi quy và khả năng thay đổi. Các chỉ số nên được xem cùng bối cảnh, chất lượng sản phẩm và phản hồi của thành viên; không dùng một con số riêng lẻ để xếp hạng cá nhân hoặc chứng minh TDD luôn tốt hơn mọi cách làm khác.

## Đánh giá kết quả thay vì chỉ đếm hoạt động

Những con số như số test mới, số dòng test, tỷ lệ coverage hoặc số phiên pair programming mô tả hoạt động và đầu ra của nhóm. Chúng có ích để hiểu cách thực hành đang được áp dụng, nhưng chưa trực tiếp cho biết khách hàng nhận được phần mềm tốt hơn hay nhóm thay đổi mã an toàn hơn.

Nên phân biệt ba lớp thông tin:

| Lớp | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Hoạt động | Số phiên Pair TDD, số vòng Red–Green–Refactor, thời lượng pairing | Nhóm đang thực hành điều gì và với mức độ nào? |
| Chất lượng của cơ chế | Thời gian chạy test, tỷ lệ test ổn định, assertion có phát hiện lỗi hay không | Vòng phản hồi có đáng tin và đủ nhanh không? |
| Kết quả | Lỗi hồi quy, thời gian đưa thay đổi an toàn đến người dùng, công sức sửa lại | Thực hành có cải thiện kết quả công việc không? |

Coverage cao không tự chứng minh assertion đủ mạnh; nhiều test cũng không bảo đảm chúng kiểm tra đúng hợp đồng. Ngược lại, một test suite nhỏ nhưng phát hiện sớm lỗi quan trọng có thể đem lại giá trị lớn. Hãy dùng số liệu hoạt động để giải thích kết quả, không dùng chúng thay cho kết quả.

## Ba nhóm kết quả cần theo dõi

### Tốc độ phản hồi

Tốc độ phản hồi cho biết từ lúc lập trình viên tạo ra một thay đổi hoặc phát hiện test thất bại đến khi nhận được thông tin đủ hữu ích để quyết định bước tiếp theo mất bao lâu.

Các mốc có thể đo:

- **Thời gian phản hồi unit test:** từ lúc khởi chạy tập test nhanh đến khi có kết quả cuối cùng.
- **Thời gian phản hồi của test liên quan:** thời gian chạy nhóm test tập trung vào module đang thay đổi.
- **Thời gian phản hồi CI:** từ lúc push commit hoặc mở pull request đến khi pipeline đưa ra kết quả kiểm thử.
- **Thời gian chẩn đoán:** từ khi test thất bại đến khi nhóm xác định được nguyên nhân có khả năng cao.
- **Thời gian vòng Red–Green:** từ lúc có test thất bại vì hành vi chưa được triển khai đến lúc test xanh với implementation tối thiểu.

Không phải mọi test đều cần chạy trong vài giây. Unit test nên đủ nhanh để được chạy thường xuyên; integration test và end-to-end test có thể tốn thời gian hơn nhưng cần có phạm vi và lịch chạy rõ. Hãy đo riêng từng tầng để biết sự chậm trễ đến từ đâu.

### Lỗi hồi quy

Lỗi hồi quy xuất hiện khi một thay đổi làm hỏng hành vi đã hoạt động trước đó. Cần phân biệt lỗi được test phát hiện trước khi phát hành với lỗi chỉ được phát hiện sau khi thay đổi đã đến môi trường sử dụng.

Những thông tin nên ghi nhận:

- Số lỗi hồi quy được phát hiện trong CI hoặc trước khi phát hành.
- Số lỗi hồi quy lọt đến staging, production hoặc người dùng.
- Mức độ nghiêm trọng và phạm vi ảnh hưởng của lỗi.
- Thời gian từ khi phát hiện đến khi khôi phục hoặc sửa xong.
- Lỗi có test tự động tái hiện hay phải phụ thuộc vào kiểm tra thủ công.
- Lỗi bắt nguồn từ thiếu test, assertion yếu, dữ liệu biên, tích hợp, cấu hình hay thay đổi yêu cầu.

Không nên gộp mọi lỗi thành một con số. Một lỗi hiển thị sai nhãn và một lỗi làm tính sai số tiền có mức rủi ro khác nhau. Hãy phân nhóm theo mức độ ảnh hưởng và loại nguyên nhân.

### Khả năng thay đổi

Khả năng thay đổi thể hiện mức độ dễ dàng và an toàn khi nhóm sửa quy tắc, thêm hành vi hoặc thay thế thành phần. TDD có thể giúp nhóm hiểu rõ hợp đồng và nhận ra lỗi sớm, nhưng cũng có thể tạo ra chi phí nếu test khóa vào chi tiết triển khai hoặc cần sửa hàng loạt khi refactor.

Các dấu hiệu có thể quan sát:

- Thời gian từ khi một yêu cầu thay đổi được chấp nhận đến khi thay đổi sẵn sàng phát hành.
- Thời gian thực tế từ lúc bắt đầu sửa mã đến khi test liên quan và CI xanh.
- Số lần phải sửa lại cùng một thay đổi do phát hiện thiếu trường hợp hoặc hiểu sai yêu cầu.
- Kích thước và độ phức tạp của diff cần thiết để thực hiện một thay đổi tương đương.
- Số test phải chỉnh sửa khi refactor cấu trúc nhưng giữ nguyên hành vi.
- Mức độ tự tin của nhóm khi thay đổi module ít được hiểu rõ hoặc có nhiều phụ thuộc.

Khả năng thay đổi không thể đo đầy đủ bằng một chỉ số. Nên kết hợp dữ liệu thời gian với review định tính: test có dễ đọc không, nhóm có hiểu lỗi khi test thất bại không, và refactor có thường yêu cầu cập nhật nhiều test không liên quan không.

## Định nghĩa chỉ số và cách tính

Định nghĩa rõ thời điểm bắt đầu, kết thúc và mẫu số trước khi thu thập dữ liệu. Nếu mỗi nhóm tự hiểu một cách, số liệu giữa các tuần hoặc giữa các đội sẽ không thể so sánh.

| Chỉ số | Cách tính gợi ý | Cách đọc |
| --- | --- | --- |
| Median thời gian unit test | Trung vị thời lượng chạy test suite nhanh trong một khoảng đo | Phản ánh trải nghiệm thường gặp, ít bị một lần chạy cực chậm chi phối |
| P95 thời gian CI | Phân vị 95 của thời gian từ push đến kết quả CI | Cho biết trải nghiệm ở các lần chạy chậm; hữu ích để phát hiện hàng đợi hoặc test bất ổn |
| Tỷ lệ lỗi hồi quy lọt ra ngoài | Số lỗi hồi quy được xác nhận sau phát hành / tổng số thay đổi phát hành trong cùng kỳ | So sánh xu hướng khi quy mô và cách phân loại thay đổi tương đối ổn định |
| Tỷ lệ thay đổi có lỗi hồi quy | Số thay đổi phát hành gây ít nhất một lỗi hồi quy / tổng thay đổi phát hành | Đo tần suất thay đổi gây hồi quy, không đo mức độ nghiêm trọng |
| Thời gian khôi phục lỗi hồi quy | Thời gian từ lúc phát hiện đến khi dịch vụ hoặc hành vi được khôi phục | Thấp hơn thường tốt hơn, nhưng cần xem độ nghiêm trọng và phạm vi lỗi |
| Lead time thay đổi | Thời gian từ khi yêu cầu được chấp nhận/sẵn sàng đến khi thay đổi được phát hành | Phản ánh cả quy trình, review, chờ đợi và triển khai, không chỉ tốc độ viết mã |
| Rework rate | Thời gian sửa lại do lỗi hoặc thiếu sót / tổng thời gian phát triển trong phạm vi đã định | Giúp nhận diện công sức bị tiêu tốn vì phải làm lại |

Ví dụ, nếu trong một tháng có 40 thay đổi được phát hành và 3 thay đổi gây lỗi hồi quy đã xác nhận, tỷ lệ thay đổi gây hồi quy là `3 / 40 = 7,5%`. Nếu có 5 lỗi hồi quy sau phát hành, có thể báo cáo thêm `5 lỗi / 40 thay đổi`; không nên gọi đây là cùng một tỷ lệ vì một thay đổi có thể gây nhiều lỗi.

Đối với thời gian phản hồi, nên báo cáo cả median và P95 thay vì chỉ trung bình. Một pipeline thường mất 4 phút nhưng thỉnh thoảng mất 40 phút có trải nghiệm rất khác pipeline luôn mất khoảng 7 phút, dù trung bình có thể tương tự. Ghi rõ có tính thời gian chờ runner, thời gian tải dependency và thời gian chạy test hay không.

## Thiết lập baseline trước khi thay đổi cách làm

Để biết Pair TDD hoặc TDD có liên quan tới kết quả cải thiện hay không, trước tiên cần có đường cơ sở (baseline). Không nên chỉ đo sau khi áp dụng rồi suy đoán tình hình trước đó.

Một baseline thực tế có thể gồm:

1. Chọn một hoặc vài module có luồng thay đổi tương đối đều và đủ dữ liệu.
2. Thu thập thời gian chạy test, CI, lỗi hồi quy, thời gian sửa lỗi và lead time trong một khoảng đại diện.
3. Ghi nhận quy mô thay đổi, loại công việc và tần suất phát hành để có bối cảnh.
4. Phân biệt lỗi mới với lỗi đã tồn tại hoặc yêu cầu thay đổi.
5. Ghi lại cách nhóm đang viết test, review và phối hợp trước khi thử nghiệm.

Thời gian baseline cần đủ dài để bao quát nhịp làm việc và số lần phát hành của nhóm. Với nhóm có ít thay đổi, một vài tuần có thể chưa đủ dữ liệu; hãy kéo dài giai đoạn quan sát hoặc chọn thêm module tương đồng. Không có một số tuần cố định phù hợp cho mọi dự án.

## Ví dụ bảng theo dõi trước và sau

Bảng dưới đây chỉ là dữ liệu giả định để minh họa cách đọc, không phải kết quả chuẩn mà mọi nhóm cần đạt.

| Chỉ số | Baseline | Sau thử nghiệm | Thay đổi quan sát |
| --- | ---: | ---: | --- |
| Median unit test suite | 42 giây | 18 giây | Phản hồi nhanh hơn |
| P95 CI | 19 phút | 13 phút | Các lần chạy chậm giảm |
| Thay đổi gây hồi quy sau phát hành | 6 / 50 (12%) | 3 / 52 (5,8%) | Tần suất giảm trong mẫu này |
| Median thời gian sửa lỗi hồi quy | 5,5 giờ | 3 giờ | Khôi phục nhanh hơn |
| Median lead time thay đổi nhỏ | 3,2 ngày | 2,6 ngày | Thay đổi nhỏ đến phát hành nhanh hơn |
| Tỷ lệ rework | 16% | 11% | Ít công sức sửa lại hơn |

Không nên kết luận rằng TDD là nguyên nhân duy nhất của mọi cải thiện. Trong cùng kỳ, nhóm có thể đã nâng cấp CI runner, giảm kích thước pull request, thay đổi cách review hoặc xử lý bớt nợ kỹ thuật. Hãy ghi nhận những thay đổi đồng thời và xem xét chúng khi diễn giải kết quả.

## Đo tốc độ phản hồi chi tiết hơn

Thời gian test tổng thể có thể che giấu điểm nghẽn. Hãy chia thành các đoạn:

| Giai đoạn | Dữ liệu cần thu | Câu hỏi cải thiện |
| --- | --- | --- |
| Chạy unit test cục bộ | Thời lượng suite nhanh và nhóm test theo module | Có test nào chậm bất thường hoặc dùng I/O không cần thiết? |
| Chạy integration test | Thời lượng khởi động database/container, migration và test | Có thể tái sử dụng môi trường an toàn hoặc chạy theo phạm vi không? |
| CI chờ runner | Thời gian từ push đến lúc job bắt đầu | Có thiếu runner hoặc hàng đợi bị nghẽn không? |
| CI thực thi | Thời lượng compile, test, lint và đóng gói | Bước nào chiếm nhiều thời gian nhất? |
| Chẩn đoán thất bại | Thời gian đến khi xác định nguyên nhân | Log và thông báo lỗi có đủ rõ không? |

TDD khuyến khích vòng lặp nhỏ. Nếu unit test mất nhiều phút, lập trình viên có thể ngại chạy sau mỗi thay đổi nhỏ. Hãy giữ một nhóm test nhanh cho vòng Red–Green, sau đó chạy đầy đủ integration và regression suite tại các mốc thích hợp. Tuy nhiên, không được bỏ qua test quan trọng chỉ để làm pipeline trông nhanh hơn.

Một cách hữu ích là đo P50/P95 cho từng nhóm test và theo dõi tỷ lệ test flaky. Flaky test tạo phản hồi không đáng tin: cùng một commit lúc xanh, lúc đỏ mà không có thay đổi mã. Khi test không ổn định, nhóm mất thời gian chạy lại và có thể bỏ qua cảnh báo thật.

## Đo lỗi hồi quy một cách nhất quán

Trước khi tính tỷ lệ, nhóm cần một định nghĩa chung về lỗi hồi quy. Một lỗi nên được coi là hồi quy khi thay đổi mới làm hỏng hành vi đã được xác nhận là hoạt động trước đó. Lỗi do yêu cầu mới chưa rõ, dữ liệu mới ngoài phạm vi hoặc sự cố hạ tầng có thể cần phân loại riêng.

Mỗi sự cố nên ghi nhận tối thiểu:

- Mã sự cố và ngày phát hiện.
- Phiên bản hoặc thay đổi gây lỗi nếu đã xác định.
- Module và hành vi bị ảnh hưởng.
- Nơi phát hiện: unit test, integration test, staging, production hay báo cáo người dùng.
- Mức độ nghiêm trọng và số người dùng bị ảnh hưởng nếu có dữ liệu phù hợp.
- Nguyên nhân gốc: thiếu test, assertion yếu, test double lệch hợp đồng, lỗi adapter, race condition, cấu hình hoặc nguyên nhân khác.
- Cách khắc phục và thời gian khôi phục.

Phân loại nguyên nhân giúp nhóm chọn hành động phù hợp. Nếu lỗi do thiếu trường hợp biên, thêm test đặc tả. Nếu lỗi do test double không phản ánh database thật, bổ sung contract/integration test. Nếu lỗi do timeout hoặc concurrency, kiểm tra cơ chế đồng bộ và test ở mức phù hợp. Không phải mọi lỗi hồi quy đều được giải quyết bằng cách thêm một unit test.

Nên theo dõi cả lỗi được phát hiện trước phát hành. Số lỗi nội bộ được test bắt có thể tăng trong giai đoạn đầu vì nhóm bắt đầu phát hiện nhiều vấn đề hơn. Đây có thể là tín hiệu tốt nếu số lỗi lọt đến người dùng giảm, nhưng cần xem cả mức nghiêm trọng và khối lượng thay đổi.

## Đánh giá khả năng thay đổi qua công việc thực tế

Một test suite có ích khi nó giúp nhóm thay đổi hành vi mà không phải đoán tác động. Có thể chọn một số thay đổi đại diện và theo dõi toàn bộ hành trình:

1. Ghi nhận yêu cầu, phạm vi và độ phức tạp ước tính trước khi bắt đầu.
2. Đo thời gian từ lúc bắt đầu thực hiện đến khi có test xác nhận hành vi mới.
3. Đo thời gian đến khi toàn bộ test liên quan và CI xanh.
4. Ghi nhận số lần test thất bại do lỗi thật, test flaky hoặc test cần sửa vì phụ thuộc chi tiết triển khai.
5. Theo dõi số lần phải sửa lại sau review hoặc sau khi phát hành.
6. Hỏi người thực hiện xem họ có tự tin refactor và hiểu tác động của thay đổi không.

Chọn các thay đổi có quy mô tương đương khi so sánh. Một thay đổi đổi nhãn hiển thị không thể so trực tiếp với thay đổi transaction hoặc thuật toán tính phí. Có thể phân nhóm theo độ phức tạp, module, loại thay đổi và số phụ thuộc.

Các dấu hiệu tích cực gồm test liên quan giúp xác định nhanh phạm vi ảnh hưởng, thay đổi nhỏ cần ít lần sửa lại, và refactor không buộc cập nhật nhiều test chỉ vì cấu trúc nội bộ thay đổi. Dấu hiệu tiêu cực gồm test phụ thuộc vào thứ tự gọi không quan trọng, mock quá chi tiết, fixture khó hiểu hoặc nhiều test cần sửa dù hành vi không đổi.

## Dùng phản hồi định tính bên cạnh số liệu

Một dashboard không thể giải thích hết trải nghiệm làm việc. Trong retrospective, hãy hỏi các thành viên:

- Khi test thất bại, bạn có hiểu nhanh nguyên nhân không?
- Bạn có thường chạy test trước khi commit hoặc refactor không? Nếu không, vì sao?
- Test hiện tại có giúp bạn thay đổi mã mà không sợ làm hỏng hành vi khác không?
- Có test nào chậm, chập chờn hoặc khó bảo trì khiến bạn tránh chạy không?
- Pair TDD có giúp làm rõ yêu cầu và chia sẻ kiến thức hay tạo thêm thời gian chờ?
- Khi sửa lỗi hồi quy, test mới có tái hiện lỗi và ngăn lỗi quay lại không?

Có thể dùng thang đánh giá nội bộ nhất quán, ví dụ từ 1 đến 5, nhưng nên giữ câu hỏi và cách khảo sát giống nhau qua các kỳ. Đừng dùng câu trả lời để chấm điểm cá nhân; mục đích là tìm vấn đề của quy trình, công cụ và thiết kế.

## Thiết kế thử nghiệm có so sánh

Nếu muốn đánh giá tác động của TDD hoặc Pair TDD, có thể tổ chức một thử nghiệm nhỏ:

1. **Chọn phạm vi:** một module hoặc nhóm tính năng có thay đổi thường xuyên và rủi ro phù hợp.
2. **Xác định giả thuyết:** ví dụ “unit test nhanh và viết trước sẽ giảm thời gian phát hiện lỗi logic trong module này”.
3. **Chọn chỉ số chính:** một hoặc hai kết quả như P95 phản hồi test và số lỗi hồi quy lọt ra ngoài.
4. **Ghi baseline:** đo cùng cách định nghĩa trước thử nghiệm.
5. **Thực hiện trong thời gian đủ đại diện:** áp dụng TDD hoặc Pair TDD theo thỏa thuận; ghi nhận mức độ áp dụng và thay đổi bối cảnh.
6. **So sánh và thảo luận:** xem cả xu hướng, quy mô thay đổi, mức độ nghiêm trọng và trải nghiệm của nhóm.
7. **Điều chỉnh:** giữ những thực hành đem lại giá trị, sửa điểm nghẽn và tiếp tục đo ở kỳ sau.

Nếu có hai module tương đồng, nhóm có thể so sánh xu hướng giữa chúng, nhưng cần lưu ý khác biệt về độ phức tạp, lịch sử mã và tần suất thay đổi. Không nên ép một nhóm làm theo phương pháp khác chỉ để tạo nhóm đối chứng nếu điều đó làm giảm chất lượng hoặc gây rủi ro cho sản phẩm.

## Tránh những cách đo dễ gây hiểu lầm

### Dùng coverage làm mục tiêu duy nhất

Nhóm có thể tăng coverage bằng các test không có assertion mạnh. Theo dõi coverage để tìm vùng chưa được thực thi, sau đó review assertion và hành vi được bảo vệ.

### Đếm số test thay cho chất lượng

Nhiều test trùng lặp có thể làm suite chậm mà không tăng khả năng phát hiện lỗi. Hãy xem test có phân biệt được các hành vi sai hợp lý và có giá trị trong lần thay đổi gần đây không.

### Đếm lỗi mà không tính mức độ nghiêm trọng

Ba lỗi nhỏ không nhất thiết tương đương một lỗi nghiêm trọng. Báo cáo số lượng cùng mức độ ảnh hưởng, phạm vi và thời gian khôi phục.

### So sánh module khác nhau như thể tương đương

Module có kiến trúc, độ phức tạp và mức nợ kỹ thuật khác nhau. Chuẩn hóa phạm vi hoặc so sánh cùng module qua thời gian, đồng thời ghi nhận thay đổi bối cảnh.

### Chỉ đo trung bình

Trung bình có thể bị ảnh hưởng bởi vài lần chạy rất chậm. Dùng median và P95 cho thời gian phản hồi, kèm phân phối khi có đủ dữ liệu.

### Quy kết mọi cải thiện cho TDD

Nâng cấp hạ tầng, giảm kích thước thay đổi, cải thiện review hoặc thay đổi nhân sự có thể ảnh hưởng kết quả. Ghi nhận các yếu tố đồng thời và dùng ngôn ngữ thận trọng khi diễn giải.

### Dùng số liệu để xếp hạng cá nhân

Thời gian test, số lỗi và lead time phụ thuộc vào độ khó của công việc, hệ thống và nhiều cộng tác viên. Dùng số liệu để cải thiện hệ thống làm việc, không dùng để so sánh năng suất cá nhân hoặc tạo áp lực che giấu lỗi.

## Một dashboard gọn cho nhóm

Dashboard không cần hàng chục chỉ số. Có thể bắt đầu với một bảng theo dõi theo tháng:

| Nhóm | Chỉ số cốt lõi | Phân đoạn nên xem |
| --- | --- | --- |
| Phản hồi | Median/P95 unit test; P95 CI; tỷ lệ flaky | Unit, integration, CI queue và CI execution |
| Hồi quy | Số lỗi trước phát hành; số lỗi sau phát hành; thời gian khôi phục | Mức độ nghiêm trọng, module và nguyên nhân |
| Khả năng thay đổi | Lead time thay đổi nhỏ; rework rate; số test sửa không liên quan | Loại thay đổi, độ phức tạp và module |
| Cộng tác | Mức độ luân phiên vai trò; phản hồi thành viên | Pair TDD, làm việc cá nhân có review và trở ngại |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu và nhịp xem xét. Ghi chú các thay đổi lớn trong kỳ như nâng cấp CI, migration hoặc thay đổi quy trình review để người đọc hiểu bối cảnh.

## Lộ trình triển khai đánh giá

| Giai đoạn | Hoạt động | Kết quả cần có |
| --- | --- | --- |
| 1. Xác định mục tiêu | Chọn kết quả cần cải thiện: phản hồi, hồi quy hay khả năng thay đổi | Giả thuyết rõ và phạm vi đánh giá cụ thể |
| 2. Chuẩn hóa định nghĩa | Thống nhất mốc thời gian, mẫu số và cách phân loại lỗi | Từ điển chỉ số mà cả nhóm hiểu giống nhau |
| 3. Thu thập baseline | Lấy dữ liệu CI, issue tracker, pull request và sự cố | Đường cơ sở đủ đại diện và có bối cảnh |
| 4. Thử nghiệm thực hành | Áp dụng TDD/Pair TDD trong phạm vi đã chọn | Ghi nhận mức độ áp dụng và trở ngại |
| 5. Đọc kết quả | So sánh median/P95, lỗi hồi quy, rework và phản hồi thành viên | Nhận diện cải thiện, suy giảm và yếu tố gây nhiễu |
| 6. Điều chỉnh | Cải thiện test nhanh, assertion, pipeline hoặc cách pairing | Một thay đổi quy trình có mục tiêu cho kỳ tiếp theo |
| 7. Đánh giá lại | Theo dõi xu hướng qua nhiều kỳ | Quyết định tiếp tục, mở rộng hoặc thay đổi cách thực hành |

## Checklist cho buổi retrospective

- Nhóm đã xác định rõ kết quả cần cải thiện thay vì chỉ đặt mục tiêu tăng coverage chưa?
- Thời gian phản hồi được đo riêng cho unit test, integration test và CI chưa?
- Có theo dõi cả median, P95 và test flaky không?
- Lỗi hồi quy được phân biệt theo nơi phát hiện, mức độ và nguyên nhân chưa?
- Lead time và rework được so sánh trên các thay đổi có quy mô tương đương chưa?
- Nhóm đã xem xét thay đổi hạ tầng, quy trình và phạm vi công việc trong kỳ chưa?
- Thành viên có thể nói thật về test chậm, test yếu hoặc pairing chưa hiệu quả không?
- Số liệu đang được dùng để cải thiện hệ thống thay vì xếp hạng cá nhân không?
- Có hành động nhỏ, người phụ trách và thời điểm xem lại cho kỳ tiếp theo không?

Đánh giá lợi ích của TDD cần kết hợp tốc độ phản hồi, lỗi hồi quy và khả năng thay đổi. Thời gian test ngắn giúp nhóm nhận thông tin sớm; test có assertion mạnh giúp phát hiện hành vi sai; và một bộ kiểm thử dễ bảo trì hỗ trợ refactor, mở rộng chức năng. Khi có baseline, định nghĩa chỉ số nhất quán và thảo luận cả dữ liệu định lượng lẫn trải nghiệm của thành viên, nhóm có thể biết thực hành nào đang đem lại giá trị và điều chỉnh dựa trên bằng chứng thay vì kỳ vọng.
