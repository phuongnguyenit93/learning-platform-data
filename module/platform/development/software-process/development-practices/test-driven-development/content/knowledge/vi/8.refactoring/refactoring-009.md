# Dừng tái cấu trúc khi mã đã đủ rõ cho hành vi tiếp theo

Trong Test-Driven Development (TDD), Refactor là bước cải thiện cấu trúc mã sau khi các kiểm thử đang xanh. Mục tiêu là làm cho mã dễ hiểu, dễ thay đổi và dễ kiểm tra hơn trong khi vẫn giữ nguyên hành vi đã được xác nhận. Refactor không phải cuộc thi làm mã ngắn nhất, trừu tượng nhất hoặc loại bỏ mọi dấu hiệu lặp lại.

Một câu hỏi hữu ích ở cuối mỗi lần refactor là: **mã hiện tại đã đủ rõ để người phát triển tiếp tục thêm hành vi tiếp theo một cách an toàn chưa?** Nếu câu trả lời là có, hãy dừng. Tiếp tục chỉnh sửa khi không còn vấn đề cụ thể có thể làm tăng chi phí, tạo thêm lớp trừu tượng hoặc làm thiết kế khó hiểu hơn. TDD cho phép quay lại refactor khi một kiểm thử hoặc yêu cầu mới cho thấy cấu trúc hiện tại thực sự cản trở thay đổi.

## 1. Refactor hướng đến độ rõ ràng cần thiết

Mã đủ rõ không có nghĩa là mã hoàn hảo hoặc không còn bất kỳ điểm nào có thể cải thiện. Mã đủ rõ là mã mà người đọc có thể hiểu ý định, nhận ra quy tắc nghiệp vụ, tìm đúng nơi cần thay đổi và dự đoán tác động của thay đổi đó.

Ở mức thực hành, sau một vòng Red–Green–Refactor, hãy tự kiểm tra:

- Tên lớp, phương thức và biến có diễn đạt đúng ý nghĩa không?
- Luồng xử lý chính có thể đọc theo thứ tự tự nhiên không?
- Mỗi thành phần có trách nhiệm đủ tập trung không?
- Quy tắc nghiệp vụ có được thể hiện rõ ở nơi phù hợp không?
- Có đoạn mã lặp thực sự làm việc sửa đổi trở nên khó hoặc dễ gây sai lệch không?
- Các kiểm thử có thể xác nhận hành vi mà không phụ thuộc quá chặt vào chi tiết nội bộ không?
- Hành vi tiếp theo có thể được thêm vào mà không phải giải quyết một trở ngại thiết kế đã biết không?

Nếu những câu hỏi quan trọng đều có câu trả lời tốt và không có vấn đề cụ thể nào cần xử lý, cấu trúc hiện tại đã đủ rõ cho bước tiếp theo.

## 2. Tiêu chí thực tế để dừng refactor

Không có một con số chung như số dòng tối đa, số lớp tối thiểu hay tỷ lệ trùng lặp bằng 0 để quyết định thời điểm dừng. Hãy dựa trên các tiêu chí có thể quan sát.

### Ý định được thể hiện rõ

Người đọc có thể hiểu phương thức làm gì qua tên gọi và nội dung của nó. Tên như `calculateFinalPrice` thể hiện mục đích rõ hơn `processData`. Nếu phải đọc nhiều lớp gọi hoặc suy luận từ tên biến chung chung để hiểu một quy tắc, một lần đổi tên hoặc tách phương thức có thể hữu ích.

Khi tên đã rõ và luồng xử lý dễ theo dõi, việc tiếp tục đổi tên đồng nghĩa theo sở thích cá nhân thường không đem lại lợi ích tương xứng.

### Trách nhiệm và ranh giới phù hợp

Một phương thức nên thực hiện một ý định có thể mô tả ngắn gọn. Một lớp không nên gom những trách nhiệm thay đổi vì các lý do hoàn toàn khác nhau. Tuy nhiên, không cần tạo lớp mới cho mỗi câu lệnh hoặc mỗi phép tính.

Hãy tách thành phần khi ranh giới giúp diễn đạt một khái niệm có ý nghĩa, cô lập một phụ thuộc hoặc làm cho thay đổi độc lập hơn. Nếu việc tách chỉ chuyển vài dòng mã sang một lớp mới mà không làm rõ trách nhiệm, cấu trúc cũ có thể dễ hiểu hơn.

### Không còn trở ngại cụ thể cho hành vi kế tiếp

Hãy xem test list hoặc yêu cầu sắp làm. Nếu thay đổi tiếp theo có thể được thực hiện trong một vị trí dễ tìm, với một phạm vi tác động dễ kiểm tra, không cần chuẩn bị thêm cấu trúc chỉ vì có thể sẽ cần trong tương lai.

Ví dụ, nếu hệ thống hiện chỉ có một cách tính phí vận chuyển và yêu cầu tiếp theo chỉ bổ sung một điều kiện nhỏ trong cùng quy tắc, chưa chắc cần xây dựng một framework chiến lược có thể cắm nhiều thuật toán.

### Kiểm thử vẫn xanh và có ý nghĩa

Sau mỗi thay đổi cấu trúc, chạy lại các kiểm thử liên quan. Bộ kiểm thử cần bảo vệ hành vi quan sát được, bao gồm trường hợp thành công, biên và lỗi quan trọng. Nếu kiểm thử đang quá phụ thuộc vào cấu trúc nội bộ, hãy xem xét cải thiện test trước khi tiếp tục tái cấu trúc sâu.

Test xanh là bằng chứng hỗ trợ rằng hành vi được kiểm tra vẫn giữ nguyên; nó không chứng minh mọi hành vi đều đúng. Cần kết hợp với việc đọc mã và hiểu phạm vi thay đổi.

## 3. Ví dụ: dừng sau khi làm rõ quy tắc giảm giá

Giả sử yêu cầu là áp dụng phần trăm giảm giá cho số tiền không âm, với tỷ lệ nằm trong khoảng từ 0 đến 100.

Một triển khai ban đầu có thể viết như sau:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid input");
        }
        return amount - amount * percent / 100;
    }
}
```

Sau khi có kiểm thử cho trường hợp thông thường và giá trị biên, lập trình viên nhận thấy điều kiện xác thực làm dòng tính toán khó đọc. Có thể tách quy tắc xác thực thành một phương thức có tên rõ:

```java
class DiscountCalculator {
    int apply(int amount, int percent) {
        validate(amount, percent);
        return amount - amount * percent / 100;
    }

    private void validate(int amount, int percent) {
        if (amount < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid input");
        }
    }
}
```

Sau thay đổi, phương thức `apply` thể hiện được hai bước: xác thực đầu vào và tính số tiền sau giảm giá. Nếu các kiểm thử vẫn xanh, tên gọi rõ và không có quy tắc nào khác cần tách, đây có thể là điểm dừng hợp lý.

Có thể tiếp tục tạo `DiscountValidationService`, `DiscountPolicyFactory`, `DiscountRuleRegistry` và một hệ thống plugin để hỗ trợ nhiều chiến lược trong tương lai. Nhưng nếu hiện tại chỉ có một quy tắc đơn giản và chưa có yêu cầu mở rộng, các lớp đó làm tăng số khái niệm mà người đọc phải theo dõi. Khi yêu cầu thật sự xuất hiện, test mới sẽ cho biết ranh giới nào cần thiết.

Ví dụ dùng số nguyên để minh họa cấu trúc. Hệ thống tiền tệ thực tế cần xác định đơn vị, kiểu số và quy tắc làm tròn.

## 4. Phân biệt cải thiện có ích với chỉnh sửa vì sở thích

Trước khi thực hiện thêm một thay đổi, hãy nói rõ vấn đề hiện tại và lợi ích dự kiến. Nếu không thể chỉ ra vấn đề, có thể chưa cần thay đổi.

| Dấu hiệu trong mã | Cải thiện có thể có ích | Khi nên dừng |
|---|---|---|
| Tên biến không nói lên ý nghĩa | Đổi tên theo khái niệm nghiệp vụ | Tên đã rõ, đổi tiếp chỉ theo phong cách cá nhân |
| Một khối điều kiện dài che khuất quy tắc | Tách điều kiện thành phương thức có tên thể hiện ý định | Tách ra khiến người đọc phải nhảy qua nhiều nơi mà không tăng độ rõ |
| Logic giống nhau ở nhiều nơi và cùng thay đổi | Đưa phần quy tắc chung vào một vị trí | Đoạn giống nhau chỉ tình cờ giống cú pháp nhưng có ý nghĩa khác |
| Một lớp có nhiều lý do thay đổi độc lập | Tách trách nhiệm có ranh giới thực tế | Tạo lớp mới chỉ để giảm số dòng hoặc số phương thức |
| Phụ thuộc bên ngoài khó kiểm tra | Đưa phụ thuộc qua constructor hoặc giao diện | Thêm abstraction chỉ để thay thế một đối tượng thuần túy, không có rủi ro |
| Cấu trúc hiện tại đáp ứng rõ yêu cầu | Giữ nguyên và tiếp tục hành vi kế tiếp | Không cần tiếp tục tìm cách trừu tượng hóa |

Một quy tắc hữu ích là ưu tiên thay đổi giúp giảm chi phí hiểu hoặc chi phí sửa đổi có khả năng xảy ra. Không cần tối ưu mã cho một kịch bản chưa có bằng chứng rằng nó sẽ xuất hiện.

## 5. Nhận biết khi nào đang refactor quá mức

Refactor quá mức thường xuất hiện khi cấu trúc mới có nhiều khái niệm hơn vấn đề cần giải quyết. Một số dấu hiệu:

- Một thay đổi nhỏ đòi hỏi chỉnh sửa nhiều interface, factory và lớp trung gian.
- Người đọc phải mở nhiều tệp để hiểu một quy tắc đơn giản.
- Có abstraction chỉ có một implementation và chưa có lý do rõ ràng để thay thế.
- Tham số cấu hình hoặc extension point được thêm cho tình huống chưa được yêu cầu.
- Phương thức được tách thành nhiều phần rất nhỏ nhưng tên của chúng không tạo thêm ý nghĩa.
- Việc tái cấu trúc kéo dài trong khi test list không có hành vi mới cần hỗ trợ.
- Người phát triển không còn xác định được thay đổi cấu trúc nào đang mang lại lợi ích cụ thể.

Khi nhận thấy những dấu hiệu này, hãy dừng và xem xét liệu có thể quay về cấu trúc đơn giản hơn mà vẫn đáp ứng yêu cầu hiện tại. Nguyên tắc YAGNI (You Aren't Gonna Need It) nhắc nhóm không xây dựng khả năng chưa cần thiết. Điều này không có nghĩa bỏ qua kiến trúc hoặc chất lượng; nó có nghĩa thiết kế nên phát triển dựa trên nhu cầu và bằng chứng thực tế.

## 6. Dùng chi phí và rủi ro để quyết định

Mỗi lần refactor đều có chi phí: thay đổi mã, đọc lại, chạy kiểm thử và xử lý rủi ro phát sinh. Lợi ích thường là giảm độ khó hiểu, giảm lặp có ý nghĩa hoặc làm cho thay đổi tiếp theo an toàn hơn.

Có thể tự hỏi:

1. Vấn đề hiện tại gây khó khăn cụ thể nào?
2. Có khả năng vấn đề đó ảnh hưởng đến hành vi tiếp theo không?
3. Thay đổi dự kiến có làm ranh giới và ý định rõ hơn không?
4. Kiểm thử hiện có đủ bảo vệ hành vi liên quan không?
5. Chi phí và rủi ro của lần chỉnh sửa có nhỏ hơn lợi ích dự kiến không?

Nếu lợi ích chưa rõ hoặc thay đổi chỉ phục vụ một giả định xa, hãy ghi nhận ý tưởng nếu cần và tiếp tục công việc. Có thể quay lại khi yêu cầu mới làm vấn đề trở nên cụ thể.

Không phải mọi khoản nợ kỹ thuật đều cần xử lý ngay. Ưu tiên vấn đề đang làm chậm công việc, tạo lỗi lặp lại, tăng rủi ro hoặc khiến thay đổi kế tiếp khó kiểm soát. Những cải thiện nhỏ, có tác động rõ thường an toàn và dễ đánh giá hơn một đợt thiết kế lại lớn.

## 7. Giữ Refactor là thay đổi bảo toàn hành vi

Trong TDD, Refactor diễn ra khi các kiểm thử liên quan đang xanh. Một chu trình an toàn thường là:

1. Chạy bộ kiểm thử liên quan và xác nhận trạng thái ban đầu xanh.
2. Chọn một vấn đề cấu trúc cụ thể, chẳng hạn tên khó hiểu hoặc đoạn logic lặp.
3. Thực hiện một thay đổi nhỏ.
4. Chạy lại kiểm thử liên quan.
5. Nếu test thất bại, xác định thay đổi nào làm lệch hành vi và sửa hoặc hoàn tác bước vừa thực hiện.
6. Đọc lại mã để xác nhận cấu trúc mới thực sự rõ hơn.
7. Lặp lại khi còn một cải thiện có lợi ích cụ thể; dừng khi mã đủ rõ cho hành vi tiếp theo.

Tránh kết hợp thay đổi hành vi và thay đổi cấu trúc trong cùng một bước nếu không cần thiết. Nếu vừa đổi công thức vừa đổi cấu trúc, khi test thất bại sẽ khó xác định nguyên nhân hơn. Hãy giữ từng bước nhỏ để dễ đánh giá.

Khi cần thay đổi API công khai, kiểm thử hợp đồng hoặc caller cũng cần được xem xét. Một refactor nội bộ không nên vô tình thay đổi cách client gọi hoặc cách lỗi được biểu diễn.

## 8. Khi nào nên tiếp tục refactor?

Dừng khi mã đã đủ rõ cho hành vi kế tiếp, nhưng cũng cần nhận ra những trường hợp việc tiếp tục cải thiện là hợp lý. Hãy cân nhắc refactor thêm khi:

- Một quy tắc nghiệp vụ vẫn bị che khuất trong điều kiện hoặc biểu thức khó đọc.
- Cùng một logic thay đổi ở nhiều nơi và đã gây sai lệch hoặc có nguy cơ cao gây sai lệch.
- Một lớp đang sở hữu trách nhiệm không liên quan khiến thay đổi nhỏ ảnh hưởng nhiều phần.
- Phụ thuộc được tạo trực tiếp trong mã khiến kiểm thử khó cô lập hoặc cấu hình khó thay đổi.
- Một test cần nhiều setup không liên quan vì API hoặc ranh giới thành phần chưa phù hợp.
- Hành vi tiếp theo đã rõ và cấu trúc hiện tại tạo trở ngại cụ thể cho việc triển khai.

Trong những trường hợp này, hãy chọn cải thiện nhỏ nhất giải quyết được trở ngại. Không cần dự đoán mọi biến thể tương lai. Nếu việc tách một phương thức hoặc đưa một phụ thuộc qua constructor đủ giải quyết vấn đề, hãy dừng ở đó và đánh giá lại sau.

## 9. Chuyển từ Refactor sang hành vi tiếp theo

Kết thúc refactor không có nghĩa là kết thúc TDD. Hãy quay lại test list và chọn biến thể tiếp theo có giá trị. Trước khi bắt đầu vòng Red mới, kiểm tra:

- Mục tiếp theo có điều kiện và kết quả mong đợi rõ chưa?
- Cấu trúc hiện tại có vị trí hợp lý để bổ sung hành vi không?
- Có vấn đề nào đang làm test mới khó viết hoặc khó cô lập không?
- Các kiểm thử hiện tại có còn xanh sau lần refactor cuối không?

Nếu chưa có trở ngại thiết kế cụ thể, bắt đầu viết test cho hành vi tiếp theo. Test mới có thể làm lộ ra một abstraction cần thiết hoặc một ranh giới chưa phù hợp; khi đó nhóm có thể refactor tiếp trong vòng lặp sau.

Ví dụ, sau khi hoàn tất cách tính giảm giá mặc định, yêu cầu mới có thể thêm giảm giá theo hạng thành viên. Lúc này test cho các hạng khác nhau sẽ cho thấy có cần tách `DiscountPolicy` hay không. Quyết định đó dựa trên hành vi thực tế vừa được yêu cầu, không cần tạo sẵn một hệ thống chính sách khi chỉ có một công thức.

## 10. Checklist quyết định dừng

| Câu hỏi | Dấu hiệu có thể dừng |
|---|---|
| Ý định của mã có rõ không? | Tên và luồng xử lý diễn đạt đúng nghiệp vụ |
| Trách nhiệm có tập trung không? | Mỗi thành phần có vai trò dễ mô tả |
| Có trở ngại cụ thể cho hành vi tiếp theo không? | Không còn vấn đề đã biết đang cản trở thay đổi kế tiếp |
| Abstraction có lý do thực tế không? | Mỗi ranh giới giúp tách trách nhiệm hoặc cô lập phụ thuộc |
| Test liên quan có xanh không? | Hành vi được kiểm tra vẫn được bảo toàn |
| Lần refactor tiếp theo có lợi ích rõ không? | Nếu không chỉ ra được lợi ích, dừng tại đây |
| Thiết kế có đang dự đoán quá xa không? | Không thêm khả năng chưa có yêu cầu hoặc bằng chứng |

Một điểm dừng tốt là khi mã đã dễ hiểu, các kiểm thử liên quan vẫn xanh và người phát triển có thể bắt đầu hành vi kế tiếp mà không phải giải quyết một vấn đề cấu trúc đã biết. Giữ refactor nhỏ, có mục đích và được kiểm thử giúp TDD duy trì nhịp độ ổn định: mỗi vòng lặp cải thiện cả hành vi lẫn khả năng hiểu và thay đổi phần mềm.
