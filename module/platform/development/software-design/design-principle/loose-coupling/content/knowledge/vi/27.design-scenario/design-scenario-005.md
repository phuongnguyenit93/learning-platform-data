# Thêm thuật toán tính phí mà không tạo chuỗi điều kiện lan rộng

Một hệ thống thương mại điện tử có thể bắt đầu với một cách tính phí giao hàng đơn giản: phí cơ bản cộng với phí theo khối lượng. Khi sản phẩm phát triển, doanh nghiệp bổ sung giao nhanh, hàng cồng kềnh, khu vực xa, giao xuyên biên giới, khách hàng thành viên và chương trình miễn phí vận chuyển. Nếu mọi khác biệt được thêm bằng các nhánh if/else trong cùng một service, logic tính phí sẽ dần trở thành một chuỗi điều kiện khó hiểu. Một thay đổi cho giao nhanh có thể vô tình ảnh hưởng đến hàng cồng kềnh; một ngoại lệ theo khu vực có thể được sao chép sang nhiều luồng.

Tình huống này minh họa cách thêm thuật toán tính phí mà vẫn giữ hợp đồng cộng tác ổn định. Ta tách hai quyết định: **chọn chính sách tính phí nào** và **chính sách đó tính ra số tiền bao nhiêu**. Mỗi thuật toán được đóng gói sau một hợp đồng chung; một registry hoặc resolver có trách nhiệm chọn implementation; composition root ghép các implementation vào ứng dụng.

Mục tiêu không phải loại bỏ mọi câu lệnh điều kiện. Các điều kiện nghiệp vụ vẫn cần tồn tại, nhưng phải nằm tại nơi sở hữu quyết định đó và có thể được kiểm thử riêng. Khi các thuật toán thực sự khác nhau, Strategy giúp mở rộng hành vi mà không làm phình một service trung tâm.

## 1. Bối cảnh nghiệp vụ

Giả sử ứng dụng đang hỗ trợ ba loại dịch vụ giao hàng:

- **Tiêu chuẩn:** phí cơ bản, cộng theo khối lượng tính cước và khoảng cách.
- **Giao nhanh:** phí cơ bản cao hơn và đơn giá theo khối lượng/khoảng cách khác.
- **Hàng cồng kềnh:** tính khối lượng tính cước bằng giá trị lớn hơn giữa khối lượng thực và khối lượng quy đổi theo thể tích.

Sau đó, sản phẩm cần thêm thuật toán cho giao hàng cuối tuần và một chính sách riêng cho khu vực đảo. Nếu code tập trung trong một service, mỗi lần thêm loại phí sẽ làm thay đổi cùng một đoạn điều phối.

Một phiên bản ban đầu có thể trông như sau:

~~~java
public final class ShippingFeeService {
    public Money calculate(ShippingRequest request) {
        Money fee;

        if (request.deliveryType() == DeliveryType.STANDARD) {
            fee = standardBaseFee()
                    .add(weightFee(request.weight()))
                    .add(distanceFee(request.distance()));
        } else if (request.deliveryType() == DeliveryType.EXPRESS) {
            fee = expressBaseFee()
                    .add(expressWeightFee(request.weight()))
                    .add(expressDistanceFee(request.distance()));
        } else if (request.deliveryType() == DeliveryType.BULKY) {
            BigDecimal chargeableWeight = request.weight()
                    .max(request.volumetricWeight());
            fee = bulkyBaseFee().add(bulkyWeightFee(chargeableWeight));
        } else {
            throw new UnsupportedDeliveryTypeException(
                    request.deliveryType()
            );
        }

        if (request.isRemoteArea()) {
            fee = fee.add(remoteAreaSurcharge());
        }

        if (request.isMember()) {
            fee = applyMemberDiscount(fee);
        }

        return fee;
    }
}
~~~

Đoạn code có thể hoạt động khi chỉ có vài lựa chọn, nhưng nhiều loại thay đổi đang bị trộn:

- Chọn thuật toán theo delivery type.
- Tính phần phí cơ bản và phí biến đổi.
- Cộng phụ phí khu vực.
- Áp dụng chính sách thành viên.
- Xử lý loại giao hàng không được hỗ trợ.

Khi thêm một thuật toán, developer phải sửa service đang chứa tất cả các quyết định này. Nếu nhiều service khác cũng có chuỗi điều kiện tương tự, cùng một quy tắc có thể bị triển khai không nhất quán.

## 2. Nhận diện trục biến đổi trước khi chọn pattern

Không nên dùng Strategy chỉ vì thấy một câu lệnh if. Trước tiên hãy xác định điều gì thực sự biến đổi và điều gì vẫn giữ nguyên.

Trong ví dụ:

| Phần | Có biến đổi theo loại giao hàng? | Cách xử lý |
| --- | --- | --- |
| Hợp đồng yêu cầu tính phí | Ít thay đổi | Giữ interface ổn định |
| Công thức phí tiêu chuẩn/giao nhanh/cồng kềnh | Có | Tách thành các strategy |
| Chọn loại dịch vụ khách đã đặt | Có quy tắc riêng | Tách thành bước xác định plan |
| Phụ phí khu vực | Có thể áp dụng cho nhiều loại | Mô hình hóa như surcharge/policy riêng nếu cần |
| Giảm giá thành viên | Có thể áp dụng độc lập | Để pricing/discount policy sở hữu |
| Làm tròn tiền và đơn vị tiền tệ | Cần nhất quán | Dùng Money và quy tắc tiền tệ chung |
| Đăng ký implementation | Thay đổi khi thêm strategy | Đặt tại composition root/registry |

Một dấu hiệu phù hợp với Strategy là nhiều thuật toán có cùng mục tiêu nhưng khác cách thực hiện, có thể được thay thế qua một hợp đồng. Một dấu hiệu khác là mỗi thuật toán có thể được kiểm thử độc lập mà không cần chạy toàn bộ service.

Nếu chỉ có hai trường hợp đơn giản, ổn định và không có xu hướng mở rộng, một điều kiện ngắn có thể dễ hiểu hơn. Pattern có giá trị khi nó làm rõ trục biến đổi và giới hạn phạm vi thay đổi, không phải khi chỉ tăng số class.

## 3. Tách việc chọn chính sách khỏi việc tính phí

Đây là quyết định quan trọng nhất của thiết kế. Hãy phân biệt:

1. **Plan selection:** dựa vào lựa chọn dịch vụ, loại hàng, khu vực hoặc hợp đồng khách hàng để xác định chính sách được áp dụng.
2. **Fee calculation:** thực hiện công thức của chính sách đã chọn.

Nếu trộn hai việc, một class vừa phải hiểu toàn bộ điều kiện nghiệp vụ vừa phải biết chi tiết từng công thức. Tách chúng giúp thay một thuật toán mà không cần thay logic điều phối.

Luồng tổng thể:

~~~mermaid
flowchart LR
    R[Shipping request]
    P[Delivery plan resolver]
    C[Fee calculator]
    G[Fee policy registry]
    S1[Standard policy]
    S2[Express policy]
    S3[Bulky policy]
    Q[Fee quote]
    R --> P
    P --> C
    C --> G
    G --> S1
    G --> S2
    G --> S3
    S1 --> Q
    S2 --> Q
    S3 --> Q
~~~

Delivery plan resolver quyết định loại chính sách theo yêu cầu nghiệp vụ. Fee calculator chỉ điều phối tới strategy tương ứng và trả kết quả. Mỗi strategy chịu trách nhiệm về công thức của nó.

Nếu khách hàng trực tiếp chọn loại giao hàng, plan có thể được xác định từ lựa chọn đã được xác thực. Nếu hệ thống tự chọn dựa trên trọng lượng, khu vực và thời gian cam kết, resolver cần một quy tắc nghiệp vụ có thứ tự hoặc một bảng quyết định riêng. Không để các thuật toán tự chọn mình bằng các điều kiện rải rác trong nhiều service.

## 4. Xác định hợp đồng chung cho các thuật toán

Hợp đồng nên mô tả dữ liệu đầu vào mà mọi thuật toán cần và kết quả có ngữ nghĩa chung. Không đưa các field riêng của một thuật toán vào request chung nếu các strategy khác không cần chúng.

Ví dụ:

~~~java
public enum FeeAlgorithm {
    STANDARD,
    EXPRESS,
    BULKY
}

public record FeeInput(
        Money baseFee,
        BigDecimal actualWeightKg,
        BigDecimal distanceKm,
        BigDecimal volumetricWeightKg
) {}

public record FeeQuote(Money amount) {}

public interface ShippingFeePolicy {
    FeeAlgorithm algorithm();

    FeeQuote calculate(FeeInput input);
}
~~~

Hợp đồng này giữ một số nguyên tắc:

- Mọi policy nhận cùng một kiểu input đã được xác thực.
- Mọi policy trả về FeeQuote với đơn vị tiền tệ rõ ràng.
- Mỗi policy tự công bố key mà nó triển khai.
- Consumer không cần biết class cụ thể của policy.
- Hợp đồng không để lộ HTTP, database hoặc framework.

FeeInput chứa các phép đo lô hàng được dùng trong ví dụ: khối lượng thực, khối lượng quy đổi theo thể tích và khoảng cách. Chính sách tiêu chuẩn/giao nhanh dùng khối lượng thực; chính sách hàng cồng kềnh chọn giá trị lớn hơn giữa hai phép đo. Nếu một field chỉ có ý nghĩa với một capability trong sản phẩm thực tế, hãy cân nhắc tách input chuyên biệt hoặc value object riêng. Đừng thêm hàng chục field tùy chọn chỉ để mọi strategy dùng chung một DTO.

Một Money value object tối thiểu có thể bảo vệ đơn vị tiền tệ và phép tính:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new CurrencyMismatchException(currency, other.currency);
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(BigDecimal factor) {
        return new Money(amount.multiply(factor), currency);
    }

    public static Money of(String amount, Currency currency) {
        return new Money(new BigDecimal(amount), currency);
    }
}
~~~

Ví dụ Money chưa áp đặt quy tắc làm tròn. Ứng dụng phải chọn scale và rounding mode theo chính sách tiền tệ, rồi áp dụng nhất quán tại ranh giới phù hợp. Không dùng double hoặc float để tính tiền.

## 5. Tạo từng Strategy riêng

Mỗi policy triển khai cùng interface nhưng giữ công thức và hằng số riêng. Nhờ đó, thay đổi giá giao nhanh không làm thay đổi công thức hàng cồng kềnh.

### Chính sách tiêu chuẩn

~~~java
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.STANDARD;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("2500", currency)
                .multiply(input.actualWeightKg());
        Money distanceCharge = Money.of("800", currency)
                .multiply(input.distanceKm());

        Money total = input.baseFee()
                .add(weightCharge)
                .add(distanceCharge);
        return new FeeQuote(total);
    }
}
~~~

### Chính sách giao nhanh

~~~java
public final class ExpressShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.EXPRESS;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("4000", currency)
                .multiply(input.actualWeightKg());
        Money distanceCharge = Money.of("1200", currency)
                .multiply(input.distanceKm());
        Money expressBase = input.baseFee().multiply(
                new BigDecimal("1.5")
        );

        return new FeeQuote(
                expressBase.add(weightCharge).add(distanceCharge)
        );
    }
}
~~~

### Chính sách hàng cồng kềnh

~~~java
public final class BulkyShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public FeeAlgorithm algorithm() {
        return FeeAlgorithm.BULKY;
    }

    @Override
    public FeeQuote calculate(FeeInput input) {
        BigDecimal chargeableWeight = input.actualWeightKg()
                .max(input.volumetricWeightKg());
        Currency currency = input.baseFee().currency();
        Money weightCharge = Money.of("5000", currency)
                .multiply(chargeableWeight);
        Money distanceCharge = Money.of("1000", currency)
                .multiply(input.distanceKm());

        return new FeeQuote(
                input.baseFee().add(weightCharge).add(distanceCharge)
        );
    }
}
~~~

Các con số trên chỉ minh họa. Rate card thực tế thường cần được cấu hình theo khu vực, thời gian hiệu lực, loại hợp đồng và đơn vị vận chuyển. Không nên nhúng mọi mức giá thay đổi thường xuyên vào code; thuật toán là code, còn dữ liệu giá có thể là configuration hoặc rate card có version.

## 6. Đăng ký Strategy bằng Registry

Một registry ánh xạ key của thuật toán tới implementation. Fee calculator không cần biết có bao nhiêu strategy hoặc class nào triển khai chúng.

~~~java
public final class FeePolicyRegistry {
    private final Map<FeeAlgorithm, ShippingFeePolicy> policies;

    public FeePolicyRegistry(List<ShippingFeePolicy> candidates) {
        Map<FeeAlgorithm, ShippingFeePolicy> registered =
                new EnumMap<>(FeeAlgorithm.class);

        for (ShippingFeePolicy candidate : candidates) {
            ShippingFeePolicy previous = registered.putIfAbsent(
                    candidate.algorithm(),
                    candidate
            );
            if (previous != null) {
                throw new DuplicateFeePolicyException(
                        candidate.algorithm()
                );
            }
        }

        this.policies = Map.copyOf(registered);
    }

    public ShippingFeePolicy require(FeeAlgorithm algorithm) {
        ShippingFeePolicy policy = policies.get(algorithm);
        if (policy == null) {
            throw new UnsupportedFeeAlgorithmException(algorithm);
        }
        return policy;
    }
}
~~~

Registry kiểm tra trùng key ngay khi khởi tạo. Nếu một thuật toán chưa được đăng ký, lỗi được phát hiện tại ranh giới tra cứu với loại lỗi cụ thể, thay vì trả về null và gây lỗi khó hiểu ở nơi khác.

Fee calculator trở nên ổn định:

~~~java
public final class ShippingFeeCalculator {
    private final FeePolicyRegistry registry;

    public ShippingFeeCalculator(FeePolicyRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public FeeQuote calculate(
            DeliveryPlan plan,
            FeeInput input
    ) {
        ShippingFeePolicy policy = registry.require(
                plan.feeAlgorithm()
        );
        return policy.calculate(input);
    }
}
~~~

Không có chuỗi if/else hoặc switch để chọn công thức. Calculator chỉ điều phối theo key đã được plan xác định. Khi thêm một strategy mới, phần điều phối này không cần sửa.

## 7. Chọn thuật toán ở đâu?

Một lỗi thiết kế phổ biến là loại bỏ chuỗi điều kiện khỏi calculator nhưng chuyển nguyên chuỗi đó vào một factory lớn khác. Việc tách chỉ có ý nghĩa khi selection logic được đặt tại nơi sở hữu quyết định nghiệp vụ và có hợp đồng rõ.

Có hai trường hợp thường gặp.

### Trường hợp A: consumer đã chọn loại dịch vụ

Nếu người mua chọn STANDARD, EXPRESS hoặc BULKY, API adapter xác thực lựa chọn rồi tạo DeliveryPlan. Calculator không cần suy đoán lại.

~~~java
public record DeliveryPlan(FeeAlgorithm feeAlgorithm) {}
~~~

Mapping từ lựa chọn công khai sang thuật toán nội bộ có thể nằm trong một resolver nhỏ. Nếu mapping là một-một và ổn định, bảng ánh xạ là đủ. Không cần một framework rule phức tạp.

### Trường hợp B: hệ thống tự chọn theo điều kiện

Nếu hệ thống phải tự chọn dựa trên vùng, khối lượng, thời gian cam kết hoặc loại hợp đồng, hãy đặt quyết định trong DeliveryPlanResolver. Có thể dùng tập các rule có priority:

~~~java
public interface FeePlanRule {
    int priority();

    boolean matches(ShippingContext context);

    FeeAlgorithm algorithm();
}
~~~

Resolver có thể đánh giá rule phù hợp và yêu cầu chỉ có một rule thắng ở mức ưu tiên cao nhất:

~~~java
public final class DeliveryPlanResolver {
    private final List<FeePlanRule> rules;
    private final FeeAlgorithm defaultAlgorithm;

    public DeliveryPlanResolver(
            List<FeePlanRule> rules,
            FeeAlgorithm defaultAlgorithm
    ) {
        this.rules = rules.stream()
                .sorted(Comparator.comparingInt(FeePlanRule::priority).reversed())
                .toList();
        this.defaultAlgorithm = defaultAlgorithm;
    }

    public DeliveryPlan resolve(ShippingContext context) {
        List<FeePlanRule> matches = rules.stream()
                .filter(rule -> rule.matches(context))
                .toList();

        if (matches.isEmpty()) {
            return new DeliveryPlan(defaultAlgorithm);
        }

        int highestPriority = matches.get(0).priority();
        List<FeePlanRule> winners = matches.stream()
                .filter(rule -> rule.priority() == highestPriority)
                .toList();

        if (winners.size() != 1) {
            throw new AmbiguousFeePlanException(context, highestPriority);
        }

        return new DeliveryPlan(winners.get(0).algorithm());
    }
}
~~~

Ví dụ này dùng rule để lựa chọn plan; các rule không tính tiền. Cần kiểm tra rằng danh sách đã được sắp xếp và mọi rule cùng priority có thể được đánh giá nhất quán. Nếu có nhiều rule cùng khớp ở mức ưu tiên cao nhất, hệ thống báo ambiguity thay vì âm thầm chọn phần tử đầu tiên.

Không dùng priority để che giấu quy tắc mâu thuẫn. Nếu hai điều kiện không nên cùng đúng, hãy kiểm tra invariant đó trong cấu hình hoặc test. Nếu business muốn một rule thắng rule khác, ghi rõ lý do và test thứ tự ưu tiên.

## 8. Composition Root ghép thuật toán

Trong ứng dụng Spring, có thể đăng ký từng policy như bean và inject danh sách vào registry:

~~~java
@Component
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation như ví dụ phía trên
}

@Component
public final class ExpressShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation như ví dụ phía trên
}

@Component
public final class BulkyShippingFeePolicy
        implements ShippingFeePolicy {
    // Implementation như ví dụ phía trên
}

@Configuration
class ShippingFeeConfiguration {
    @Bean
    FeePolicyRegistry feePolicyRegistry(
            List<ShippingFeePolicy> policies
    ) {
        return new FeePolicyRegistry(policies);
    }
}
~~~

Spring chỉ được biết ở lớp cấu hình/adapter. ShippingFeeCalculator phụ thuộc vào FeePolicyRegistry, không phụ thuộc ApplicationContext và không tự gọi getBean theo tên. Trong ứng dụng không dùng Spring, composition root có thể tạo list các strategy rồi truyền vào registry.

Điểm ghép nối là nơi thêm implementation mới. Nó tập trung cấu hình nhưng không biến calculator thành nơi phải biết từng thuật toán.

## 9. Khi phụ phí cần được cộng thay vì chọn một thuật toán

Không phải mọi khác biệt về giá đều là một thuật toán thay thế. Có những khoản phí áp dụng chồng lên công thức cơ bản:

- Phụ phí vùng xa.
- Phụ phí cuối tuần.
- Phí xử lý hàng dễ vỡ.
- Chiết khấu thành viên.
- Miễn phí vận chuyển theo chương trình.

Nếu mỗi khoản là một modifier độc lập, không nên tạo một FeeAlgorithm mới cho mọi tổ hợp như STANDARD_REMOTE_MEMBER_WEEKEND. Số tổ hợp tăng theo cấp số nhân và registry sẽ phình to.

Có thể tách base strategy khỏi các surcharge/discount:

~~~java
public interface FeeAdjustment {
    AdjustmentResult apply(
            FeeInput input,
            FeeQuote currentQuote
    );
}
~~~

~~~java
public record AdjustmentResult(FeeQuote quote) {}
~~~

Calculator có thể áp dụng danh sách adjustment theo một thứ tự được xác định rõ:

~~~java
public final class ShippingPriceService {
    private final ShippingFeeCalculator calculator;
    private final List<FeeAdjustment> adjustments;

    public ShippingPriceService(
            ShippingFeeCalculator calculator,
            List<FeeAdjustment> adjustments
    ) {
        this.calculator = calculator;
        this.adjustments = List.copyOf(adjustments);
    }

    public FeeQuote quote(DeliveryPlan plan, FeeInput input) {
        FeeQuote quote = calculator.calculate(plan, input);
        for (FeeAdjustment adjustment : adjustments) {
            quote = adjustment.apply(input, quote).quote();
        }
        return quote;
    }
}
~~~

Đoạn code minh họa một pipeline adjustment. Trong triển khai thật, cần quy định thứ tự áp dụng, điều kiện cộng dồn, cách làm tròn và cách giải thích breakdown. Nếu discount được tính trước phụ phí hoặc phụ phí được tính trên giá sau discount, thứ tự là một phần của hợp đồng nghiệp vụ và cần test.

Có thể dùng Chain of Responsibility hoặc Decorator khi mỗi bước thực sự biến đổi kết quả và có thứ tự. Nếu các phụ phí độc lập, cộng giao hoán và không có điều kiện tương tác, một danh sách các thành phần thuần có thể đơn giản hơn.

## 10. Phân biệt Strategy, Rule và Chain of Responsibility

Các pattern có thể cùng xuất hiện nhưng giải quyết vấn đề khác nhau:

| Pattern | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| Strategy | Dùng thuật toán nào cho một nhiệm vụ? | Tính phí tiêu chuẩn hay giao nhanh |
| Rule/Policy | Điều kiện nghiệp vụ nào quyết định lựa chọn? | Vùng xa phải dùng plan đặc biệt |
| Registry/Factory | Lấy implementation nào theo key? | Tra FeeAlgorithm sang policy |
| Chain of Responsibility | Yêu cầu cần đi qua những handler nào? | Kiểm tra eligibility rồi áp dụng phụ phí |
| Decorator | Bọc hành vi để bổ sung một trách nhiệm? | Thêm logging, cache hoặc metric cho calculator |

Không nên dùng Chain of Responsibility cho các thuật toán loại trừ lẫn nhau nếu một registry key là đủ. Ngược lại, không nên dùng Strategy riêng cho mọi tổ hợp phụ phí nếu chúng có thể được áp dụng độc lập.

## 11. Thêm thuật toán mới mà không sửa calculator

Giả sử sản phẩm cần thêm thuật toán giao cuối tuần. Quy trình có thể là:

1. Xác định semantics: ngày nào được coi là cuối tuần, có áp dụng cho ngày lễ không, và phí cộng thêm hay thay thế công thức cơ bản?
2. Quyết định đây là base algorithm hay adjustment.
3. Nếu là base algorithm, thêm WEEKEND vào enum nội bộ hoặc định danh policy phù hợp.
4. Tạo WeekendShippingFeePolicy triển khai ShippingFeePolicy.
5. Đăng ký implementation tại composition root.
6. Bổ sung rule chọn plan nếu hệ thống tự động chọn chính sách cuối tuần.
7. Viết unit test cho công thức và biên ngày/giờ.
8. Chạy contract test chung trên policy mới.
9. Chạy test của resolver để xác minh điều kiện lựa chọn.
10. Kiểm tra consumer hiện tại không bị thay đổi semantics.

Calculator vẫn giữ nguyên:

~~~java
public FeeQuote calculate(DeliveryPlan plan, FeeInput input) {
    return registry.require(plan.feeAlgorithm()).calculate(input);
}
~~~

Đây là lợi ích của việc cô lập trục biến đổi. Một thuật toán mới được thêm bằng implementation và wiring; phần điều phối ổn định không cần biết chi tiết công thức.

Tuy nhiên, nếu loại thuật toán mới cần một input khác hẳn hoặc có semantics không phù hợp với FeeInput, hãy xem xét capability contract riêng. Không ép mọi thuật toán vào một interface chỉ để tránh sửa code.

## 12. Kiểm thử từng thuật toán độc lập

Mỗi policy cần test các trường hợp đặc trưng:

- Giá trị cơ bản và một đầu vào thông thường.
- Khối lượng hoặc khoảng cách bằng 0 nếu được phép.
- Giá trị biên, mức tối thiểu và tối đa.
- Đơn vị tiền tệ không khớp.
- Giá trị âm hoặc dữ liệu không hợp lệ.
- Quy tắc làm tròn.
- Tính xác định: cùng input và cùng rate card cho cùng kết quả.

Ví dụ:

~~~java
class BulkyShippingFeePolicyTest {
    private final BulkyShippingFeePolicy policy =
            new BulkyShippingFeePolicy();

    @Test
    void usesVolumetricWeightWhenItExceedsActualWeight() {
        Currency vnd = Currency.getInstance("VND");
        FeeInput input = new FeeInput(
                Money.of("10000", vnd),
                new BigDecimal("2"),
                new BigDecimal("5"),
                new BigDecimal("8")
        );

        FeeQuote quote = policy.calculate(input);

        Money expected = Money.of("10000", vnd)
                .add(Money.of("5000", vnd)
                        .multiply(new BigDecimal("8")))
                .add(Money.of("1000", vnd)
                        .multiply(new BigDecimal("5")));
        assertEquals(expected, quote.amount());
    }
}
~~~

Test này kiểm tra đúng đặc điểm của hàng cồng kềnh: dùng khối lượng quy đổi khi nó lớn hơn khối lượng thực. Nó không cần khởi động Spring hoặc tạo registry.

## 13. Kiểm thử Registry và lựa chọn chính sách

Registry cần test:

- Mỗi key được ánh xạ đúng implementation.
- Không cho phép hai implementation đăng ký cùng key.
- Key chưa được đăng ký tạo lỗi rõ ràng.
- Danh sách rỗng hoặc thiếu default được xử lý theo chính sách ứng dụng.

Resolver cần test:

- Không có rule nào khớp thì dùng default nếu hợp đồng cho phép.
- Một rule khớp thì chọn đúng thuật toán.
- Nhiều rule khớp thì chọn theo priority đã công bố.
- Hai rule cùng priority cùng khớp thì báo ambiguity.
- Thay đổi dữ liệu vùng hoặc loại hàng làm plan đổi đúng theo yêu cầu.

Ví dụ test ambiguity:

~~~java
@Test
void rejectsTwoMatchingRulesAtSamePriority() {
    FeePlanRule first = rule(10, context -> true, FeeAlgorithm.EXPRESS);
    FeePlanRule second = rule(10, context -> true, FeeAlgorithm.BULKY);
    DeliveryPlanResolver resolver = new DeliveryPlanResolver(
            List.of(first, second),
            FeeAlgorithm.STANDARD
    );

    assertThrows(
            AmbiguousFeePlanException.class,
            () -> resolver.resolve(aShippingContext())
    );
}
~~~

Trong test minh họa, hàm rule(...) là factory fixture tạo một FeePlanRule từ priority, predicate và algorithm; aShippingContext() tạo dữ liệu kiểm thử hợp lệ. Các fixture này thuộc test source, không phải dependency của resolver trong production.

Không nên để thứ tự đăng ký bean quyết định thuật toán một cách ngẫu nhiên. Nếu thứ tự có ý nghĩa, phải mô tả priority và kiểm thử. Nếu không có priority, yêu cầu một lựa chọn duy nhất.

## 14. Contract test dùng chung cho các Strategy

Các policy cùng triển khai ShippingFeePolicy có thể tuân thủ một bộ contract test:

~~~java
abstract class ShippingFeePolicyContract {
    protected abstract ShippingFeePolicy policy();
    protected abstract FeeInput validInput();

    @Test
    void returnsAmountInTheSameCurrencyAsInput() {
        FeeInput input = validInput();

        FeeQuote quote = policy().calculate(input);

        assertEquals(
                input.baseFee().currency(),
                quote.amount().currency()
        );
    }

    @Test
    void neverReturnsNegativeFeeForValidInput() {
        FeeQuote quote = policy().calculate(validInput());

        assertTrue(quote.amount().amount().signum() >= 0);
    }
}
~~~

Mỗi policy cụ thể có thể chạy contract suite bằng test subclass hoặc factory. Contract test không thay thế unit test cho công thức riêng; nó xác nhận các implementation tuân thủ những cam kết chung.

## 15. Kiểm thử tích hợp và ranh giới cấu hình

Unit test chứng minh công thức đúng nhưng không chứng minh ứng dụng đã đăng ký policy. Cần một test wiring hoặc integration test để xác nhận:

- Tất cả policy cần thiết được phát hiện/đăng ký.
- Registry có đủ key mà resolver có thể tạo.
- Không có duplicate key.
- Cấu hình rate card được bind đúng.
- Một request thật đi qua API, resolver, calculator và strategy đúng.
- Feature flag hoặc rollout configuration không chọn nhầm thuật toán.

Nếu giá được lưu trong database hoặc cấu hình ngoài, test adapter cần kiểm tra version, thời gian hiệu lực và currency. Không dùng mock để thay toàn bộ registry trong integration test nếu mục tiêu là kiểm tra wiring thực.

## 16. Dữ liệu giá thay đổi thường xuyên nên nằm ở đâu?

Thuật toán và dữ liệu giá có tốc độ thay đổi khác nhau:

- Thuật toán mô tả cách tính: công thức, điều kiện áp dụng, cách kết hợp.
- Rate card mô tả tham số: mức phí cơ bản, đơn giá theo kg/km, hệ số vùng và thời gian hiệu lực.

Nếu giá được cập nhật hàng tuần nhưng công thức ít thay đổi, lưu rate card trong configuration hoặc storage có version thay vì tạo class mới cho mỗi đợt điều chỉnh.

Ví dụ:

~~~java
public record ShippingRateCard(
        FeeAlgorithm algorithm,
        Money baseFee,
        BigDecimal perKgRate,
        BigDecimal perKmRate,
        Instant validFrom,
        Instant validUntil
) {}
~~~

Policy nhận rate card qua một port hoặc constructor dependency phù hợp. Cần quy định cách chọn version tại thời điểm tạo báo giá. Nếu báo giá phải giữ nguyên khi đơn hàng được xác nhận, lưu snapshot hoặc version của rate card để việc tính lại không làm thay đổi số tiền đã cam kết.

Không biến rate card thành một map tùy ý không có schema. Cần validation cho khoảng hiệu lực chồng lấn, đơn vị, currency và giá trị âm.

## 17. Tránh các cách mở rộng tạo coupling mới

Một số cách refactor có vẻ loại bỏ if/else nhưng vẫn để lại coupling:

### Một Factory khổng lồ chứa toàn bộ điều kiện

Nếu factory có hàng trăm nhánh theo vùng, loại hàng, customer và promotion, chuỗi điều kiện chỉ chuyển vị trí. Tách việc chọn plan thành rule có owner, test và priority rõ; giữ calculation strategy độc lập.

### Một Strategy biết mọi loại Strategy khác

Nếu mỗi policy tự gọi policy khác hoặc kiểm tra class cụ thể, các implementation lại phụ thuộc lẫn nhau. Hãy để calculator, pipeline hoặc resolver điều phối qua interface.

### Một interface với nhiều method không liên quan

Nếu mọi policy phải triển khai calculateStandard, calculateExpress, calculateBulky, phần mở rộng đã không đạt mục tiêu. Một policy nên đại diện một thuật toán hoặc capability rõ.

### Dùng chuỗi tên tùy ý làm key

Key như "fast", "FAST_SHIPPING", "express-v2" có thể không nhất quán và lỗi chỉ xuất hiện lúc runtime. Dùng enum/value object nội bộ hoặc identifier có validation và version.

### Mặc định âm thầm khi thiếu policy

Nếu EXPRESS không được đăng ký nhưng hệ thống âm thầm dùng STANDARD, khách hàng có thể bị tính sai phí hoặc nhận sai cam kết. Thiếu policy cần lỗi rõ, trừ khi fallback đã được nghiệp vụ định nghĩa.

### Dùng Strategy cho mọi phụ phí

Nếu phụ phí có thể cộng độc lập, tạo một base strategy cho công thức chính và một pipeline adjustment. Không tạo một thuật toán cho từng tổ hợp.

## 18. Khi nào giữ if/else đơn giản?

Strategy không phải lựa chọn bắt buộc. Có thể giữ điều kiện cục bộ khi:

- Chỉ có hai trường hợp và không có dấu hiệu tăng thêm.
- Khác biệt rất nhỏ, không có thuật toán riêng.
- Các nhánh luôn thay đổi cùng nhau vì cùng một quy tắc.
- Tách class sẽ làm luồng đọc bị phân mảnh mà không tạo ranh giới có ý nghĩa.

Nên cân nhắc tách Strategy khi:

- Mỗi nhánh có công thức hoặc dữ liệu riêng đáng kể.
- Nhiều consumer cần cùng một thuật toán.
- Các thuật toán có owner, tốc độ thay đổi hoặc dependency khác nhau.
- Thêm nhánh mới thường làm sửa nhiều đoạn hiện có.
- Cần test từng thuật toán mà không khởi tạo toàn bộ service.

Quyết định nên dựa trên chi phí thay đổi và khả năng kiểm thử, không dựa vào quy tắc “mọi if đều phải thành pattern”.

## 19. Quy trình thêm một thuật toán tính phí

Khi nhận yêu cầu mới, thực hiện theo trình tự:

1. **Mô tả nghiệp vụ.** Viết rõ thuật toán áp dụng cho ai, khi nào và kết quả có ý nghĩa gì.
2. **Tách selection và calculation.** Xác định ai quyết định plan và ai thực hiện công thức.
3. **Xác nhận hợp đồng.** Kiểm tra input/output chung có đủ ngữ nghĩa không; không thêm field tùy chọn không cần thiết.
4. **Tạo Strategy.** Đặt công thức và dữ liệu riêng trong implementation mới.
5. **Đăng ký key.** Thêm mapping tại registry/composition root và kiểm tra duplicate.
6. **Cập nhật resolver nếu cần.** Chỉ thay đổi nơi sở hữu quyết định chọn plan.
7. **Tách adjustment nếu phù hợp.** Phụ phí/discount độc lập nên là bước riêng thay vì tổ hợp thuật toán.
8. **Viết unit và contract test.** Bao phủ công thức, biên, currency, rounding và hợp đồng chung.
9. **Kiểm tra wiring.** Xác nhận strategy mới được đăng ký và có thể được chọn.
10. **Chạy consumer regression.** Kiểm tra các luồng sử dụng quote và đảm bảo thuật toán cũ không đổi.

Checklist review:

- Trục biến đổi đã được xác định rõ chưa?
- Việc chọn plan có tách khỏi công thức tính không?
- Mỗi strategy có một trách nhiệm và một key duy nhất không?
- Hợp đồng chung có đủ ngữ nghĩa mà không chứa field tùy chọn thừa không?
- Registry có phát hiện key trùng và key thiếu không?
- Resolver có xử lý rõ default, priority và ambiguity không?
- Các phụ phí cộng dồn có được tách khỏi thuật toán loại trừ nhau không?
- Rate card có version và thời gian hiệu lực không?
- Test có bao phủ công thức, biên và contract không?
- Wiring/CI có phát hiện strategy chưa đăng ký không?
- Thay đổi có giữ nguyên hành vi của các thuật toán hiện tại không?

## 20. Kết luận

Khi thêm thuật toán tính phí, hãy xác định phần nào là quyết định chọn chính sách và phần nào là công thức thực hiện. Strategy đóng gói từng thuật toán sau một hợp đồng chung; registry ánh xạ key sang implementation; resolver sở hữu quy tắc chọn plan; composition root ghép các implementation. Các phụ phí độc lập có thể được xử lý bằng adjustment pipeline thay vì tạo mọi tổ hợp thành thuật toán riêng.

Thiết kế này cho phép thêm một loại phí bằng cách bổ sung implementation và đăng ký nó, trong khi calculator và các consumer tiếp tục dùng hợp đồng ổn định. Điều kiện nghiệp vụ vẫn tồn tại nhưng được đặt tại nơi sở hữu quyết định, có test cho priority và trường hợp mơ hồ. Khi đó, thay đổi một thuật toán ít làm lan sang các thuật toán khác và hệ thống giữ được khả năng mở rộng mà không tạo một chuỗi điều kiện trung tâm.
